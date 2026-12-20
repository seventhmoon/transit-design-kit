"""Network and geographic transit route map layout engines:
4. octilinear_network (JR West, JR East, JR Central, Tokyo Metro + Toei Subway, Osaka Metro)
5. frequency_network  (London Frequency Map tph-scaled variable-width bundled schematic)
6. geographic_overlay (Lat/Lon equirectangular regional & tourist rail maps, e.g. JR Hokkaido/Kyushu/Shikoku)
"""

from __future__ import annotations
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .presets import tph_to_stroke
from .svg_primitives import (
    Point,
    SvgCanvas,
    catmull_rom_path,
    contrast_text_color,
    dedupe_consecutive,
    draw_br_double_arrow,
    draw_facility_icon,
    draw_line_symbol_badge,
    draw_station_badge,
    draw_track_path,
    esc,
    estimate_text_width,
    fillet_polyline_path,
    fmt,
    offset_polyline,
    offset_variable_polyline,
)

Rect = Tuple[float, float, float, float]  # (x1, y1, x2, y2)


def _rects_overlap(a: Rect, b: Rect, pad: float = 2.0) -> float:
    ox = min(a[2] + pad, b[2] + pad) - max(a[0] - pad, b[0] - pad)
    oy = min(a[3] + pad, b[3] + pad) - max(a[1] - pad, b[1] - pad)
    if ox <= 0 or oy <= 0:
        return 0.0
    return ox * oy


def _point_to_seg_dist(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 < 1e-6:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _rect_to_seg_penalty(r: Rect, seg: Tuple[Point, Point, float]) -> float:
    (ax, ay), (bx, by), half_w = seg
    # Quick bbox reject
    pad = half_w + 3.0
    if max(ax, bx) + pad < r[0] or min(ax, bx) - pad > r[2] or max(ay, by) + pad < r[1] or min(ay, by) - pad > r[3]:
        return 0.0
    # Sample 5 points on rectangle (center + 4 corners/midpoints)
    cx, cy = 0.5 * (r[0] + r[2]), 0.5 * (r[1] + r[3])
    samples = [
        (cx, cy),
        (r[0], r[1]),
        (r[2], r[1]),
        (r[0], r[3]),
        (r[2], r[3]),
        (0.5 * (r[0] + r[2]), r[1]),
        (0.5 * (r[0] + r[2]), r[3]),
    ]
    pen = 0.0
    for sx, sy in samples:
        d = _point_to_seg_dist(sx, sy, ax, ay, bx, by)
        if d < pad + 4.0:
            pen += (pad + 4.0 - d) * 35.0
    return pen


def _is_octilinear(p1: Point, p2: Point, tol: float = 1.5) -> bool:
    dx = abs(p2[0] - p1[0])
    dy = abs(p2[1] - p1[1])
    return dx <= tol or dy <= tol or abs(dx - dy) <= tol


def _canonical_octilinear_knee(p1: Point, p2: Point, mode: str = "hv45") -> List[Point]:
    """Route p1 -> p2 using at most one 135-deg octilinear knee (horizontal/vertical + 45-deg diagonal)."""
    if _is_octilinear(p1, p2):
        return [p1, p2]
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    adx, ady = abs(dx), abs(dy)
    sx = 1.0 if dx >= 0 else -1.0
    sy = 1.0 if dy >= 0 else -1.0

    if adx > ady:
        straight = adx - ady
        if mode == "45hv":
            knee = (p1[0] + sx * ady, p1[1] + sy * ady)
        else:
            knee = (p1[0] + sx * straight, p1[1])
    else:
        straight = ady - adx
        if mode == "45hv":
            knee = (p1[0] + sx * adx, p1[1] + sy * adx)
        else:
            knee = (p1[0], p1[1] + sy * straight)
    return [p1, knee, p2]


def _resolve_line_stop_map(
    ln: Dict[str, Any],
    seg: Dict[str, Any],
    station_seq: Sequence[str],
) -> Tuple[Dict[str, str], bool]:
    """Resolve per-station stopping behavior ('stop' | 'conditional' | 'pass') along a network line/segment."""
    raw_stops = seg.get("stops", ln.get("stops"))
    raw_cond = seg.get("conditional_stops", ln.get("conditional_stops")) or []
    raw_pass = seg.get("pass_stations", ln.get("pass_stations")) or []

    has_filter = (raw_stops is not None) or bool(raw_cond) or bool(raw_pass)
    if not has_filter:
        return ({str(s): "stop" for s in station_seq}, False)

    smap: Dict[str, str] = {}
    if isinstance(raw_stops, dict):
        for s in station_seq:
            val = raw_stops.get(s)
            if val in (True, "stop", "solid", "all", 1):
                smap[str(s)] = "stop"
            elif val in ("conditional", "partial", "peak", "hollow", "limited"):
                smap[str(s)] = "conditional"
            else:
                smap[str(s)] = "pass"
    elif isinstance(raw_stops, list):
        stop_set = {str(x) for x in raw_stops}
        for s in station_seq:
            smap[str(s)] = "stop" if str(s) in stop_set else "pass"
    else:
        for s in station_seq:
            smap[str(s)] = "stop"

    for p in raw_pass:
        smap[str(p)] = "pass"
    for c in raw_cond:
        smap[str(c)] = "conditional"
    return (smap, True)


def render_network_map(spec: Dict[str, Any], style: Dict[str, Any]) -> SvgCanvas:
    layout_type = style.get("layout_type", "octilinear_network")
    is_freq = layout_type == "frequency_network"
    is_geo = layout_type == "geographic_overlay"

    meta = spec.get("meta") or {}
    title = meta.get("title", "Transit Route Map")
    subtitle = meta.get("subtitle", "")

    stations: List[Dict[str, Any]] = spec.get("stations") or []
    lines: List[Dict[str, Any]] = spec.get("lines") or []
    context_lines: List[Dict[str, Any]] = list(spec.get("context_lines") or [])

    # Split lines flagged with `context: true` into context_lines
    primary_lines: List[Dict[str, Any]] = []
    for ln in lines:
        if ln.get("context"):
            context_lines.append(ln)
        else:
            primary_lines.append(ln)

    # 1. Resolve Layout Margins (Left Sidebar / Top Header / Bottom Legend)
    legend_pos = style.get("legend_position", "bottom_frequency" if is_freq else "bottom")
    if legend_pos == "left":
        max_ln_w = max(
            (
                max(
                    estimate_text_width(ln.get("name", ""), 10.6, bold=True),
                    estimate_text_width(ln.get("name_secondary", ""), 8.8, bold=False),
                )
                for ln in primary_lines
            ),
            default=180.0,
        )
        title_w = estimate_text_width(title, 18.0, bold=True)
        left_sidebar_w = max(295.0, max_ln_w + 84.0, title_w + 68.0)
        right_sidebar_w = 0.0
    elif legend_pos == "right":
        left_sidebar_w = 0.0
        right_sidebar_w = float(style.get("right_sidebar_width", 360.0))
    else:
        left_sidebar_w = 0.0
        right_sidebar_w = 0.0
    top_header_h = 108.0 if legend_pos == "top" else (18.0 if legend_pos in ("none", "right") else 72.0)
    if legend_pos == "bottom_frequency":
        n_ops = max(1, len(primary_lines))
        op_rows = math.ceil(n_ops / 3.0)
        bottom_legend_h = 84.0 + op_rows * 21.0
    elif legend_pos == "bottom":
        n_ops = max(1, len(primary_lines))
        op_rows = math.ceil(n_ops / 4.0)
        bottom_legend_h = 56.0 + op_rows * 24.0
    else:
        bottom_legend_h = 36.0

    pad_map = 128.0 if is_geo else 84.0
    extra_left_pad = 0.0
    if not is_geo and stations:
        xs_raw = [float(s["x"]) for s in stations if "x" in s]
        if xs_raw:
            min_x_raw = min(xs_raw)
            if any(
                "x" in s and abs(float(s["x"]) - min_x_raw) < 0.6 and str(s.get("label_pos", "")).upper() in ("W", "NW", "SW")
                for s in stations
            ):
                extra_left_pad = 92.0

    # 2. Coordinate Projection / Grid Scaling -> Map Pixel Coordinates
    st_xy, proj_fn = _compute_station_coordinates(
        stations=stations,
        spec=spec,
        style=style,
        is_geo=is_geo,
        offset_x=left_sidebar_w + pad_map + extra_left_pad,
        offset_y=top_header_h + pad_map * 0.75,
    )

    all_xs = [pt[0] for pt in st_xy.values()] or [400.0]
    all_ys = [pt[1] for pt in st_xy.values()] or [300.0]
    map_max_x = max(all_xs) + pad_map + 65.0
    map_max_y = max(all_ys) + pad_map * 0.85

    min_w = 980.0 if legend_pos in ("bottom_frequency", "left") else 820.0
    left_min_h = 0.0
    if legend_pos == "left":
        any_stops_mode = any(
            ("stops" in ln or "pass_stations" in ln or "conditional_stops" in ln)
            or any(("stops" in sg or "pass_stations" in sg) for sg in (ln.get("segments") or []))
            for ln in primary_lines
        )
        rows_px = sum(32.0 if ln.get("name_secondary") else 24.0 for ln in primary_lines)
        left_min_h = 112.0 + rows_px + (136.0 if any_stops_mode else 24.0)
    canvas_w = max(min_w, float(style.get("width") or 0), map_max_x + right_sidebar_w)
    if legend_pos == "bottom_frequency" and canvas_w < 1080.0:
        bottom_legend_h += 58.0
    right_min_h = 0.0
    if legend_pos == "right":
        right_min_h = 180.0 + sum(32.0 + len(ln.get("notes") or []) * 16.0 for ln in primary_lines)
    canvas_h = max(560.0, float(style.get("height") or 0), map_max_y + bottom_legend_h, left_min_h, right_min_h)

    canvas = SvgCanvas(canvas_w, canvas_h, style, title=title)
    station_by_id = {s["id"]: s for s in stations}

    # 3. Draw Landmasses, Water Bodies (Rivers / Bays / Lakes), and Fare/IC Zones
    _draw_geographic_and_zone_backdrops(canvas, spec, style, proj_fn)

    # 4. Draw Background Context Lines (Osaka Metro muted JR/private rail context style)
    ctx_color = style.get("context_track_color", "#CBD5E1")
    ctx_w = float(style.get("context_track_width", 2.4))
    corner_r = float(style.get("corner_radius", 16.0))
    for cln in context_lines:
        c_pts = _resolve_poly_points(cln, st_xy, proj_fn, is_geo=True)
        if len(c_pts) >= 2:
            closed = bool(cln.get("loop", False))
            pd = fillet_polyline_path(c_pts, base_radius=corner_r * 0.8, closed=closed)
            canvas.add(
                "context",
                f'<path d="{pd}" fill="none" stroke="{esc(cln.get("color", ctx_color))}" '
                f'stroke-width="{fmt(float(cln.get("width", ctx_w)))}" stroke-linecap="round" '
                f'stroke-linejoin="round" opacity="0.72"/>',
            )
            cname = cln.get("name", "")
            if cname:
                mid = c_pts[len(c_pts) // 2]
                canvas.add(
                    "context",
                    f'<text class="halo" x="{fmt(mid[0] + 6)}" y="{fmt(mid[1] - 5)}" '
                    f'font-size="8.2" font-weight="600" fill="#94A3B8">{esc(cname)}</text>',
                )

    # 5. Build Primary Line Sub-Segments & Compute Variable-Width Parallel Bundling Offsets
    default_tw = float(style.get("track_width", 6.0))
    track_gap = float(style.get("track_gap", max(1.6, float(style.get("track_spacing", default_tw + 2.0)) - default_tw)))

    # Expand each line into atomic station-to-station directed edges so shared corridors bundle cleanly
    expanded_runs: List[Dict[str, Any]] = []
    for li, ln in enumerate(primary_lines):
        lid = ln.get("id", f"line_{li}")
        lcolor = ln.get("color", style.get("accent_color", "#0072BC"))
        lstyle = ln.get("track_style", "solid")
        sub_segs = ln.get("segments")
        if not sub_segs:
            st_seq = list(ln.get("stations") or [])
            if ln.get("loop") and len(st_seq) >= 3 and st_seq[0] != st_seq[-1]:
                st_seq.append(st_seq[0])
            sub_segs = [
                {
                    "stations": st_seq,
                    "tph": ln.get("tph"),
                    "frequency_tier": ln.get("frequency_tier"),
                    "track_style": lstyle,
                    "one_way": ln.get("one_way", False),
                    "offset": ln.get("offset"),
                    "waypoints": ln.get("waypoints") or {},
                    "bend": ln.get("bend", "straight" if is_geo else "hv45"),
                }
            ]
        for s_idx, seg in enumerate(sub_segs):
            s_stations = seg.get("stations") or []
            if len(s_stations) < 2:
                continue
            if is_freq:
                sw, sdash = tph_to_stroke(
                    seg.get("tph", ln.get("tph")),
                    seg.get("frequency_tier", ln.get("frequency_tier")),
                    default_tw,
                )
            else:
                sw = float(seg.get("width", ln.get("width", default_tw)))
                sdash = seg.get("dasharray", ln.get("dasharray", ""))
            s_str_list = [str(x) for x in s_stations]
            stop_map, has_stop_filter = _resolve_line_stop_map(ln, seg, s_str_list)
            expanded_runs.append(
                {
                    "line_index": li,
                    "line_id": lid,
                    "line": ln,
                    "run_index": len(expanded_runs),
                    "stations": s_str_list,
                    "stop_map": stop_map,
                    "has_stop_filter": has_stop_filter,
                    "color": seg.get("color", lcolor),
                    "width": sw,
                    "dasharray": sdash,
                    "track_style": "one_way" if seg.get("one_way") else seg.get("track_style", lstyle),
                    "one_way": bool(seg.get("one_way", False)),
                    "explicit_offset": seg.get("offset", ln.get("offset")),
                    "waypoints": seg.get("waypoints") or ln.get("waypoints") or {},
                    "bend": seg.get("bend", ln.get("bend", "straight" if is_geo else "hv45")),
                    "loop": bool(ln.get("loop", False)) and len(sub_segs) == 1,
                    "is_primary_segment": (s_idx == 0),
                    "badge_at": seg.get("badge_at", ln.get("badge_at") if s_idx == 0 else None),
                }
            )

    network_has_stopping_patterns = any(r["has_stop_filter"] for r in expanded_runs)

    # Map canonical undirected edge (min_u, max_v) -> list of (run_idx, hop_idx, u_start, width, line_index, explicit_offset)
    edge_users: Dict[Tuple[str, str], List[Tuple[int, int, str, float, int, Optional[float]]]] = {}
    for r_idx, run in enumerate(expanded_runs):
        s_list = run["stations"]
        for hi in range(len(s_list) - 1):
            u, v = s_list[hi], s_list[hi + 1]
            if u not in st_xy or v not in st_xy or u == v:
                continue
            canon = (u, v) if u < v else (v, u)
            edge_users.setdefault(canon, []).append(
                (r_idx, hi, u, run["width"], run["line_index"], run["explicit_offset"])
            )

    # Compute lateral offset (in px relative to the primary route's travel direction ref_u -> ref_v)
    # so co-directional parallel lines keep a constant lateral lane across every station and bend!
    hop_offset_px: Dict[Tuple[int, int], float] = {}
    for canon, users in edge_users.items():
        users_sorted = sorted(
            users,
            key=lambda item: (
                float(item[5]) if item[5] is not None else float(item[4]),
                item[0],
            ),
        )
        if len(users_sorted) == 1 and users_sorted[0][5] is None:
            r_idx, hi, _u0, _, _, _ = users_sorted[0]
            hop_offset_px[(r_idx, hi)] = 0.0
            continue

        ref_u = users_sorted[0][2]
        widths = [u_item[3] for u_item in users_sorted]
        total_span = sum(widths) + track_gap * (len(widths) - 1)
        cursor = -0.5 * total_span
        for (r_idx, hi, u_start, w_u, _, exp_off) in users_sorted:
            if exp_off is not None and len(users_sorted) == 1:
                ref_off = float(exp_off) * (w_u + track_gap)
            else:
                ref_off = cursor + 0.5 * w_u
            cursor += w_u + track_gap
            # Flip lateral sign only when a route traverses the shared edge opposite to ref_u!
            hop_offset_px[(r_idx, hi)] = ref_off if (u_start == ref_u) else -ref_off

    # Track station visit positions (exact offset coordinates!) for capsules, hubs, and ticks
    station_visits: Dict[str, List[Dict[str, Any]]] = {s["id"]: [] for s in stations}
    segment_obstacles: List[Tuple[Point, Point, float]] = []
    placed_bboxes: List[Rect] = []
    loop_centroids: Dict[str, Point] = {}

    # 6. Render Tracks (assembling the full continuous unshifted polyline per run FIRST so corner miter
    #    intersections keep every straight segment 100% axis-true across turns and bundle lane changes!)
    for r_idx, run in enumerate(expanded_runs):
        s_list = run["stations"]
        full_base_pts: List[Point] = []
        full_seg_offs: List[float] = []
        hop_meta: List[Tuple[float, int, int, str, str]] = []  # (off_px, start_v_idx, end_v_idx, u, v)

        for hi in range(len(s_list) - 1):
            u, v = s_list[hi], s_list[hi + 1]
            if u not in st_xy or v not in st_xy:
                continue
            off_px = hop_offset_px.get((r_idx, hi), 0.0)
            base_pts = dedupe_consecutive(
                _build_canonical_hop_points(
                    u, v, st_xy[u], st_xy[v], run["waypoints"], proj_fn, is_geo, run["bend"]
                )
            )
            if len(base_pts) < 2:
                continue
            if not full_base_pts:
                v_start = 0
                full_base_pts.extend(base_pts)
                full_seg_offs.extend([off_px] * (len(base_pts) - 1))
                v_end = len(full_base_pts) - 1
            else:
                v_start = len(full_base_pts) - 1
                # Skip duplicate junction vertex if contiguous; otherwise start new chain
                for bp in base_pts[1:]:
                    if math.hypot(bp[0] - full_base_pts[-1][0], bp[1] - full_base_pts[-1][1]) > 0.25:
                        full_base_pts.append(bp)
                        full_seg_offs.append(off_px)
                v_end = len(full_base_pts) - 1
            if v_end > v_start:
                hop_meta.append((off_px, v_start, v_end, u, v))

        if len(full_base_pts) < 2:
            continue

        shifted_path_pts, vertex_anchors, path_v_offs = offset_variable_polyline(full_base_pts, full_seg_offs)

        hop_geoms: List[Tuple[float, List[Point], str, str]] = []
        for off_px, v_start, v_end, u, v in hop_meta:
            shifted_hop = vertex_anchors[v_start : v_end + 1]
            hop_geoms.append((off_px, shifted_hop, u, v))
            if len(shifted_hop) >= 2:
                ang_u = math.degrees(
                    math.atan2(shifted_hop[1][1] - shifted_hop[0][1], shifted_hop[1][0] - shifted_hop[0][0])
                )
                ang_v = math.degrees(
                    math.atan2(shifted_hop[-1][1] - shifted_hop[-2][1], shifted_hop[-1][0] - shifted_hop[-2][0])
                )
                station_visits.setdefault(u, []).append(
                    {
                        "pt": shifted_hop[0],
                        "angle": ang_u,
                        "color": run["color"],
                        "width": run["width"],
                        "line_id": run["line_id"],
                        "run_index": r_idx,
                        "stop_type": run["stop_map"].get(u, "stop"),
                    }
                )
                station_visits.setdefault(v, []).append(
                    {
                        "pt": shifted_hop[-1],
                        "angle": ang_v,
                        "color": run["color"],
                        "width": run["width"],
                        "line_id": run["line_id"],
                        "run_index": r_idx,
                        "stop_type": run["stop_map"].get(v, "stop"),
                    }
                )
                for pi in range(len(shifted_hop) - 1):
                    segment_obstacles.append((shifted_hop[pi], shifted_hop[pi + 1], run["width"] * 0.5))

        is_closed_single = bool(run["loop"])
        c_pts = list(shifted_path_pts)
        c_offs = list(path_v_offs)
        if is_closed_single and len(c_pts) >= 4 and math.hypot(c_pts[0][0] - c_pts[-1][0], c_pts[0][1] - c_pts[-1][1]) < 2.0:
            c_pts = c_pts[:-1]
            c_offs = c_offs[:-1]
        use_smooth = bool(run["line"].get("smooth_curve", style.get("smooth_curve", False))) and not is_closed_single
        if use_smooth:
            path_d = catmull_rom_path(c_pts, tension=0.45)
        else:
            path_d = fillet_polyline_path(
                c_pts,
                base_radius=corner_r,
                closed=is_closed_single,
                concentric_offsets=c_offs,
            )
        draw_track_path(
            canvas=canvas,
            path_d=path_d,
            color=run["color"],
            width=run["width"],
            track_style=run["track_style"],
            dasharray=run["dasharray"],
            line_id=run["line_id"],
            layer="tracks",
            points_for_markers=c_pts if run["one_way"] else None,
        )

        # First-class circular loop helpers: outward radial centroid + optional directional loop badges
        if is_closed_single and len(c_pts) >= 3:
            lx_c = sum(p[0] for p in c_pts) / len(c_pts)
            ly_c = sum(p[1] for p in c_pts) / len(c_pts)
            for s_loop_id in run["stations"]:
                loop_centroids.setdefault(s_loop_id, (lx_c, ly_c))
            ln_obj = run["line"]
            loop_dir = str(ln_obj.get("loop_direction", "")).lower().strip()
            inner_lbl = ln_obj.get("inner_label", "")
            outer_lbl = ln_obj.get("outer_label", "")
            if loop_dir in ("cw", "ccw", "both") or inner_lbl or outer_lbl:
                _draw_loop_direction_markers(
                    canvas=canvas,
                    c_pts=c_pts,
                    cx_l=lx_c,
                    cy_l=ly_c,
                    color=run["color"],
                    loop_dir=loop_dir or "both",
                    inner_label=str(inner_lbl),
                    outer_label=str(outer_lbl),
                    placed_bboxes=placed_bboxes,
                )

        # Optional inline line-symbol badges placed along tracks (JR West / JR Central style)
        if style.get("inline_line_badges", style.get("preset") in ("jr_west",)) and run["line"].get("symbol") and hop_geoms:
            explicit_bat = run.get("badge_at")
            if explicit_bat:
                mx, my = proj_fn(explicit_bat)
                draw_line_symbol_badge(
                    canvas, mx, my, run["line"]["symbol"], run["color"],
                    style.get("line_badge_style", "jr_square"), scale=0.92, layer="stations",
                )
                placed_bboxes.append((mx - 11.0, my - 11.0, mx + 11.0, my + 11.0))
            elif run["is_primary_segment"] and not run["line"].get("badge_at"):
                best_hop = max(
                    hop_geoms,
                    key=lambda hg: sum(
                        math.hypot(hg[1][k + 1][0] - hg[1][k][0], hg[1][k + 1][1] - hg[1][k][1])
                        for k in range(len(hg[1]) - 1)
                    ),
                )[1]
                best_seg_i = max(
                    range(len(best_hop) - 1),
                    key=lambda k: math.hypot(best_hop[k + 1][0] - best_hop[k][0], best_hop[k + 1][1] - best_hop[k][1]),
                )
                seg_len = math.hypot(
                    best_hop[best_seg_i + 1][0] - best_hop[best_seg_i][0],
                    best_hop[best_seg_i + 1][1] - best_hop[best_seg_i][1],
                )
                if seg_len >= 56.0:
                    mx = 0.5 * (best_hop[best_seg_i][0] + best_hop[best_seg_i + 1][0])
                    my = 0.5 * (best_hop[best_seg_i][1] + best_hop[best_seg_i + 1][1])
                    draw_line_symbol_badge(
                        canvas, mx, my, run["line"]["symbol"], run["color"],
                        style.get("line_badge_style", "jr_square"), scale=0.92, layer="stations",
                    )
                    placed_bboxes.append((mx - 11.0, my - 11.0, mx + 11.0, my + 11.0))

    # Deduplicate station_visits per (sid, run_index) so interior nodes along a run get one averaged position
    for sid_k, raw_vlist in list(station_visits.items()):
        by_run: Dict[int, List[Dict[str, Any]]] = {}
        for rv in raw_vlist:
            by_run.setdefault(rv["run_index"], []).append(rv)
        merged_v: List[Dict[str, Any]] = []
        for r_i, group in by_run.items():
            avg_x = sum(g["pt"][0] for g in group) / len(group)
            avg_y = sum(g["pt"][1] for g in group) / len(group)
            base_g = dict(group[0])
            base_g["pt"] = (avg_x, avg_y)
            merged_v.append(base_g)
        station_visits[sid_k] = merged_v

    # 7. Draw Multi-Station Transfer Clusters (e.g., Umeda / Nishi-Umeda / Higashi-Umeda, Otemachi / Tokyo)
    clustered_sids: set[str] = set()
    for cl in spec.get("transfer_clusters") or []:
        member_ids = [str(m) for m in (cl.get("stations") or []) if str(m) in st_xy]
        if len(member_ids) < 2:
            continue
        clustered_sids.update(member_ids)
        pts_cluster: List[Point] = []
        for mid in member_ids:
            visits = station_visits.get(mid) or []
            if visits:
                pts_cluster.extend(v["pt"] for v in visits)
            else:
                pts_cluster.append(st_xy[mid])
        pad_c = 13.0
        x1 = min(p[0] for p in pts_cluster) - pad_c
        y1 = min(p[1] for p in pts_cluster) - pad_c
        x2 = max(p[0] for p in pts_cluster) + pad_c
        y2 = max(p[1] for p in pts_cluster) + pad_c
        dash = ' stroke-dasharray="5,3.5"' if cl.get("out_of_gate") else ""
        canvas.add(
            "interchanges",
            f'<rect x="{fmt(x1)}" y="{fmt(y1)}" width="{fmt(x2 - x1)}" height="{fmt(y2 - y1)}" '
            f'rx="12" fill="#FFFFFF" fill-opacity="0.94" stroke="#1E293B" stroke-width="2.2"{dash} filter="url(#shadow-soft)"/>',
        )
        placed_bboxes.append((x1, y1, x2, y2))

    # 8. Draw Station Markers, Interchange Capsules & Major Dark Hub Boxes
    hub_style = style.get("hub_style", "white_capsule")
    badge_style = style.get("badge_style", "dot")
    stations_with_internal_label: set[str] = set()
    station_anchor_centers: Dict[str, Tuple[float, float, float, float]] = {}  # sid -> (cx, cy, half_w, half_h)

    for st in stations:
        sid = st["id"]
        if sid not in st_xy:
            continue
        visits = station_visits.get(sid) or []
        stopping_visits = [v for v in visits if v.get("stop_type", "stop") != "pass"]
        passing_visits = [v for v in visits if v.get("stop_type", "stop") == "pass"]
        distinct_lines = {v["line_id"] for v in visits}
        distinct_stopping_lines = {v["line_id"] for v in stopping_visits}

        is_hub = (
            bool(st.get("hub"))
            or (bool(st.get("three_letter_code")) and not passing_visits)
            or (hub_style == "dark_capsule" and len(distinct_stopping_lines) >= 3 and not passing_visits and not network_has_stopping_patterns)
        )
        if passing_visits and not st.get("force_hub_box"):
            # Never hide a non-stop passing service under an opaque hub box!
            is_hub = False
        is_interchange = bool(st.get("interchange")) or len(distinct_stopping_lines) >= 2

        if visits:
            vx = [v["pt"][0] for v in visits]
            vy = [v["pt"][1] for v in visits]
            cx, cy = 0.5 * (min(vx) + max(vx)), 0.5 * (min(vy) + max(vy))
            span_x = max(vx) - min(vx)
            span_y = max(vy) - min(vy)
            primary_v = stopping_visits[0] if stopping_visits else visits[0]
        else:
            cx, cy = st_xy[sid]
            span_x = span_y = 0.0
            primary_v = {"pt": (cx, cy), "angle": 0.0, "color": style.get("accent_color", "#0072BC"), "width": default_tw, "stop_type": "stop"}

        if is_hub and hub_style == "dark_capsule":
            # JR West / JR East / JR Central dark rounded hub pill containing bilingual name + optional 3-letter code
            primary = st.get("name", sid)
            secondary = st.get("name_secondary") or ""
            tlc = st.get("three_letter_code", "")
            w_text = max(
                estimate_text_width(primary, 11.5, bold=True),
                estimate_text_width(secondary, 8.6, bold=False),
            )
            tlc_extra = 28.0 if tlc else 0.0
            box_w = max(span_x + 18.0, w_text + tlc_extra + 18.0, 54.0)
            box_h = max(span_y + 14.0, 28.0 if secondary else 21.0)
            bx1, by1 = cx - box_w * 0.5, cy - box_h * 0.5
            hfill = style.get("hub_fill", "#1E293B")
            htext = style.get("hub_text", "#FFFFFF")
            canvas.add(
                "interchanges",
                f'<g class="station-node" data-station-id="{esc(sid)}">'
                f'<rect x="{fmt(bx1)}" y="{fmt(by1)}" width="{fmt(box_w)}" height="{fmt(box_h)}" '
                f'rx="6" fill="{esc(hfill)}" stroke="#FFFFFF" stroke-width="1.6" filter="url(#shadow-soft)"/>',
            )
            text_cx = cx + (11.0 if tlc else 0.0)
            if tlc:
                canvas.add(
                    "interchanges",
                    f'<rect x="{fmt(bx1 + 4.5)}" y="{fmt(cy - 7.5)}" width="23" height="15" rx="3" '
                    f'fill="#FFFFFF"/>'
                    f'<text x="{fmt(bx1 + 16.0)}" y="{fmt(cy + 3.2)}" text-anchor="middle" '
                    f'font-size="8.0" font-weight="900" fill="{esc(hfill)}">{esc(tlc)}</text>',
                )
            if secondary:
                canvas.add(
                    "interchanges",
                    f'<text x="{fmt(text_cx)}" y="{fmt(cy - 1.5)}" text-anchor="middle" '
                    f'font-size="11.2" font-weight="800" fill="{esc(htext)}">{esc(primary)}</text>'
                    f'<text x="{fmt(text_cx)}" y="{fmt(cy + 9.2)}" text-anchor="middle" '
                    f'font-size="8.2" font-weight="600" fill="#CBD5E1">{esc(secondary)}</text></g>',
                )
            else:
                canvas.add(
                    "interchanges",
                    f'<text x="{fmt(text_cx)}" y="{fmt(cy + 4.0)}" text-anchor="middle" '
                    f'font-size="11.2" font-weight="800" fill="{esc(htext)}">{esc(primary)}</text></g>',
                )
            placed_bboxes.append((bx1, by1, bx1 + box_w, by1 + box_h))
            station_anchor_centers[sid] = (cx, cy, box_w * 0.5, box_h * 0.5)
            if not st.get("external_label"):
                stations_with_internal_label.add(sid)
                hub_facs: List[str] = []
                if st.get("step_free") or str(st.get("accessibility", "")).lower() in ("step_free", "wheelchair", "accessible", "ada"):
                    hub_facs.append("step_free")
                for f_item in st.get("facilities") or []:
                    f_str = str(f_item).strip().lower()
                    if f_str and f_str not in hub_facs:
                        hub_facs.append(f_str)
                if hub_facs:
                    # Place cleanly above the top-right shoulder of the hub pill (clear of horizontal & vertical center tracks)
                    ix_h = bx1 + box_w - 4.0
                    iy_h = by1 - 6.5
                    for f_kind in reversed(hub_facs):
                        w_ic = draw_facility_icon(canvas, ix_h, iy_h, f_kind, size=11.0, layer="labels")
                        ix_h -= w_ic
                    placed_bboxes.append((ix_h, iy_h - 6.5, bx1 + box_w + 2.0, iy_h + 6.5))

        elif network_has_stopping_patterns:
            # 2D Stopping-Pattern Mode: draw individual ● (stop) and ◎ (conditional/peak) markers ONLY on stopping tracks,
            # leaving passing/express tracks completely unbroken!
            for sv_v in stopping_visits:
                px_v, py_v = sv_v["pt"]
                r_dot = max(3.0, min(4.2, sv_v["width"] * 0.58))
                v_lid = sv_v["line_id"]
                if sv_v.get("stop_type") == "conditional":
                    canvas.add(
                        "stations",
                        f'<g class="station-node" data-station-id="{esc(sid)}" data-line-id="{esc(v_lid)}">'
                        f'<circle cx="{fmt(px_v)}" cy="{fmt(py_v)}" r="{fmt(r_dot + 0.5)}" '
                        f'fill="#FFFFFF" stroke="#0F172A" stroke-width="1.4"/>'
                        f'<circle cx="{fmt(px_v)}" cy="{fmt(py_v)}" r="{fmt(max(1.4, r_dot * 0.44))}" '
                        f'fill="{esc(sv_v["color"])}"/>'
                        f"</g>",
                    )
                else:
                    canvas.add(
                        "stations",
                        f'<circle class="station-node" data-station-id="{esc(sid)}" data-line-id="{esc(v_lid)}" '
                        f'cx="{fmt(px_v)}" cy="{fmt(py_v)}" r="{fmt(r_dot)}" '
                        f'fill="#FFFFFF" stroke="#0F172A" stroke-width="1.55"/>',
                    )
            hw = 0.5 * span_x + 5.0
            hh = 0.5 * span_y + 5.0
            placed_bboxes.append((cx - hw, cy - hh, cx + hw, cy + hh))
            station_anchor_centers[sid] = (cx, cy, hw, hh)

        elif is_interchange:
            # White capsule / transfer frame (London, Tokyo Subway, Osaka Metro, JR Regional)
            codes_list = st.get("codes") or ([] if not st.get("code") else [{"code": st["code"], "color": primary_v["color"]}])
            if codes_list and badge_style in ("filled_pill", "circle_ring", "jr_square"):
                # Lay out per-line station badges cleanly side-by-side inside a crisp rounded transfer frame
                n_codes = len(codes_list)
                badge_step = 24.5 if badge_style == "filled_pill" else 22.5
                half_badges_w = 0.5 * (n_codes - 1) * badge_step + 14.5
                half_badges_h = 11.5 if badge_style == "filled_pill" else 13.0
                fx1 = min(cx - half_badges_w, (min(v["pt"][0] for v in visits) - 11.0) if visits else cx - half_badges_w)
                fx2 = max(cx + half_badges_w, (max(v["pt"][0] for v in visits) + 11.0) if visits else cx + half_badges_w)
                fy1 = min(cy - half_badges_h, (min(v["pt"][1] for v in visits) - 10.0) if visits else cy - half_badges_h)
                fy2 = max(cy + half_badges_h, (max(v["pt"][1] for v in visits) + 10.0) if visits else cy + half_badges_h)
                if sid not in clustered_sids:
                    dash = ' stroke-dasharray="4.5,3"' if st.get("out_of_gate") else ""
                    canvas.add(
                        "interchanges",
                        f'<rect class="station-node" data-station-id="{esc(sid)}" '
                        f'x="{fmt(fx1)}" y="{fmt(fy1)}" width="{fmt(fx2 - fx1)}" height="{fmt(fy2 - fy1)}" '
                        f'rx="{fmt(min(12.0, 0.5 * (fy2 - fy1)))}" fill="#FFFFFF" stroke="#1E293B" stroke-width="2.1"{dash}/>',
                    )
                for ci, c_entry in enumerate(codes_list):
                    c_str = c_entry["code"] if isinstance(c_entry, dict) else str(c_entry)
                    c_col = (
                        c_entry.get("color")
                        if isinstance(c_entry, dict) and c_entry.get("color")
                        else (visits[min(ci, len(visits) - 1)]["color"] if visits else primary_v["color"])
                    )
                    bx_c = cx + (ci - 0.5 * (n_codes - 1)) * badge_step
                    draw_station_badge(canvas, bx_c, cy, c_str, c_col, badge_style, scale=0.86, station_id=sid)
                placed_bboxes.append((fx1, fy1, fx2, fy2))
                station_anchor_centers[sid] = (cx, cy, 0.5 * (fx2 - fx1), 0.5 * (fy2 - fy1))
            else:
                # Classic Beck / London white stadium capsule spanning all tracks
                max_w = max((v["width"] for v in visits), default=default_tw)
                r_cap = max(5.2, max_w * 0.58 + 2.0)
                if len(visits) >= 2 and (span_x > 1.5 or span_y > 1.5):
                    # Oriented capsule between extreme visit points
                    p_min = min(visits, key=lambda v: (v["pt"][0], v["pt"][1]))["pt"]
                    p_max = max(visits, key=lambda v: (v["pt"][0], v["pt"][1]))["pt"]
                    seg_d = math.hypot(p_max[0] - p_min[0], p_max[1] - p_min[1])
                    ang = math.degrees(math.atan2(p_max[1] - p_min[1], p_max[0] - p_min[0]))
                    cap_w = seg_d + r_cap * 2.0
                    cap_h = r_cap * 2.0
                    mx_c, my_c = 0.5 * (p_min[0] + p_max[0]), 0.5 * (p_min[1] + p_max[1])
                    dash = ' stroke-dasharray="4,3"' if st.get("out_of_gate") else ""
                    canvas.add(
                        "interchanges",
                        f'<rect class="station-node" data-station-id="{esc(sid)}" '
                        f'x="{fmt(-cap_w * 0.5)}" y="{fmt(-cap_h * 0.5)}" width="{fmt(cap_w)}" height="{fmt(cap_h)}" '
                        f'rx="{fmt(r_cap)}" transform="translate({fmt(mx_c)},{fmt(my_c)}) rotate({fmt(ang)})" '
                        f'fill="#FFFFFF" stroke="#111827" stroke-width="2.2"{dash}/>',
                    )
                    hw = 0.5 * span_x + r_cap + 2.0
                    hh = 0.5 * span_y + r_cap + 2.0
                    placed_bboxes.append((mx_c - hw, my_c - hh, mx_c + hw, my_c + hh))
                    station_anchor_centers[sid] = (mx_c, my_c, hw, hh)
                else:
                    canvas.add(
                        "interchanges",
                        f'<circle class="station-node" data-station-id="{esc(sid)}" '
                        f'cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(r_cap)}" '
                        f'fill="#FFFFFF" stroke="#111827" stroke-width="2.2"/>',
                    )
                    placed_bboxes.append((cx - r_cap, cy - r_cap, cx + r_cap, cy + r_cap))
                    station_anchor_centers[sid] = (cx, cy, r_cap, r_cap)
        else:
            # Single-line regular station
            px, py = primary_v["pt"]
            code = st.get("code", "")
            b_col = st.get("badge_color", primary_v["color"])
            hw, hh = draw_station_badge(
                canvas=canvas,
                cx=px,
                cy=py,
                code=code,
                color=b_col,
                badge_style=badge_style if (code or badge_style in ("tick", "dot")) else "dot",
                scale=0.88,
                station_id=sid,
                tick_angle_deg=primary_v["angle"],
                track_width=primary_v["width"],
            )
            placed_bboxes.append((px - hw, py - hh, px + hw, py + hh))
            station_anchor_centers[sid] = (px, py, hw, hh)

        # Major Terminus double-bar marker (`terminus: true`) or Frequency Change bar
        if st.get("terminus") and visits:
            ang = primary_v["angle"]
            rad = math.radians(ang + 90.0)
            bar_len = max(8.0, primary_v["width"] * 0.85 + 4.5)
            dx_b, dy_b = math.cos(rad) * bar_len, math.sin(rad) * bar_len
            tx_off = math.cos(math.radians(ang)) * 3.0
            ty_off = math.sin(math.radians(ang)) * 3.0
            canvas.add(
                "stations",
                f'<line x1="{fmt(cx - dx_b + tx_off)}" y1="{fmt(cy - dy_b + ty_off)}" '
                f'x2="{fmt(cx + dx_b + tx_off)}" y2="{fmt(cy + dy_b + ty_off)}" '
                f'stroke="#111827" stroke-width="2.6" stroke-linecap="round"/>',
            )

    # 9. Callout Annotations & Regional Limited Express Service Cards (registered in placed_bboxes first!)
    _draw_annotations_and_service_cards(canvas, spec, st_xy, proj_fn, style, placed_bboxes)

    # 10. Collision-Avoiding Station Label Placement
    for st in stations:
        sid = st["id"]
        if sid not in station_anchor_centers or sid in stations_with_internal_label:
            continue
        if st.get("hide_label"):
            continue
        cx, cy, hw, hh = station_anchor_centers[sid]
        visits = station_visits.get(sid) or []
        distinct_lines = {v["line_id"] for v in visits}
        is_major = bool(st.get("hub") or st.get("interchange") or st.get("terminus") or len(distinct_lines) >= 2)

        primary = st.get("name", sid)
        if st.get("three_letter_code") and sid not in stations_with_internal_label:
            primary = f"[{st['three_letter_code']}] {primary}"
        if st.get("terminus") and is_freq and not primary.startswith("="):
            primary = f"= {primary}"
        secondary = st.get("name_secondary") or ""
        ext_transfers = (st.get("transfers") or []) if style.get("show_transfer_notes", True) else []
        t_names = ", ".join(t["name"] if isinstance(t, dict) else str(t) for t in ext_transfers[:2])
        fac_icons: List[str] = []
        if st.get("step_free") or str(st.get("accessibility", "")).lower() in ("step_free", "wheelchair", "accessible", "ada"):
            fac_icons.append("step_free")
        for f_item in st.get("facilities") or []:
            f_str = str(f_item).strip().lower()
            if f_str and f_str not in fac_icons:
                fac_icons.append(f_str)
        icon_strip_w = len(fac_icons) * 13.0 + (3.0 if fac_icons else 0.0)
        fs_p = 10.8 if is_major else 9.4
        fs_s = 8.0
        w_primary_txt = estimate_text_width(primary, fs_p, bold=is_major)
        w_lbl = max(
            w_primary_txt + icon_strip_w,
            estimate_text_width(secondary, fs_s, bold=False),
            estimate_text_width(f"⇄ {t_names}", 7.4, bold=False) if t_names else 0.0,
        )
        h_lbl = fs_p + (fs_s + 2.5 if secondary else 1.0) + (10.0 if t_names else 0.0)

        pref = str(st.get("label_pos", "auto")).upper().strip()
        if pref in ("ANGLE_NE", "-45", "NE45"):
            _draw_angled_station_label(canvas, sid, cx + hw + 4.0, cy - hh - 2.0, -45.0, primary, secondary, fs_p, fs_s, is_major, style)
            continue
        if pref in ("ANGLE_SE", "+45", "45", "SE45"):
            _draw_angled_station_label(canvas, sid, cx + hw + 4.0, cy + hh + 3.0, 45.0, primary, secondary, fs_p, fs_s, is_major, style)
            continue

        outward_dir: Optional[Point] = None
        if sid in loop_centroids:
            lcx, lcy = loop_centroids[sid]
            odx, ody = cx - lcx, cy - lcy
            olen = math.hypot(odx, ody)
            if olen > 1e-3:
                outward_dir = (odx / olen, ody / olen)

        best_slot = _choose_best_label_slot(
            cx=cx,
            cy=cy,
            hw=hw,
            hh=hh,
            w_lbl=w_lbl,
            h_lbl=h_lbl,
            preferred=pref,
            placed_bboxes=placed_bboxes,
            segment_obstacles=segment_obstacles,
            canvas_w=canvas_w - right_sidebar_w,
            canvas_h=canvas_h - bottom_legend_h,
            min_x=left_sidebar_w + 8.0,
            min_y=top_header_h + 4.0,
            outward_dir=outward_dir,
        )
        tx, ty, anchor, bbox, leader_pt, overlap_score = best_slot
        placed_bboxes.append(bbox)
        if overlap_score >= 120.0:
            canvas.diagnostics.append(
                f"Label overlap/crowding on station '{sid}' ({primary}) at ({tx:.0f}, {ty:.0f}); score={overlap_score:.0f}"
            )
        if leader_pt is not None:
            canvas.add(
                "callouts",
                f'<line x1="{fmt(cx)}" y1="{fmt(cy)}" x2="{fmt(leader_pt[0])}" y2="{fmt(leader_pt[1])}" '
                f'stroke="#94A3B8" stroke-width="1.0" stroke-dasharray="2.5,2.5"/>',
            )

        fw = "800" if is_major else "600"
        p_col = style.get("text_primary", "#111827")
        s_col = style.get("text_secondary", "#4B5563")
        if secondary:
            canvas.add(
                "labels",
                f'<g class="station-node" data-station-id="{esc(sid)}">'
                f'<text class="halo" x="{fmt(tx)}" y="{fmt(ty)}" text-anchor="{anchor}" '
                f'font-size="{fmt(fs_p)}" font-weight="{fw}" fill="{esc(p_col)}">{esc(primary)}</text>'
                f'<text class="halo" x="{fmt(tx)}" y="{fmt(ty + fs_s + 1.8)}" text-anchor="{anchor}" '
                f'font-size="{fmt(fs_s)}" font-weight="600" fill="{esc(s_col)}">{esc(secondary)}</text>'
                f"</g>",
            )
        else:
            canvas.add(
                "labels",
                f'<text class="station-node halo" data-station-id="{esc(sid)}" '
                f'x="{fmt(tx)}" y="{fmt(ty)}" text-anchor="{anchor}" '
                f'font-size="{fmt(fs_p)}" font-weight="{fw}" fill="{esc(p_col)}">{esc(primary)}</text>',
            )

        if fac_icons:
            icon_y = ty - fs_p * 0.32
            if anchor == "start":
                ix_cur = tx + w_primary_txt + 8.5
                for f_kind in fac_icons:
                    ix_cur += draw_facility_icon(canvas, ix_cur, icon_y, f_kind, size=10.5, layer="labels")
            elif anchor == "end":
                ix_cur = tx - w_primary_txt - 8.5
                for f_kind in reversed(fac_icons):
                    ix_cur -= draw_facility_icon(canvas, ix_cur, icon_y, f_kind, size=10.5, layer="labels")
            else:
                ix_cur = tx + 0.5 * w_primary_txt + 8.5
                for f_kind in fac_icons:
                    ix_cur += draw_facility_icon(canvas, ix_cur, icon_y, f_kind, size=10.5, layer="labels")

        if t_names:
            ty_tr = ty + (fs_s + 11.0 if secondary else 10.0)
            canvas.add(
                "callouts",
                f'<text class="halo" x="{fmt(tx)}" y="{fmt(ty_tr)}" text-anchor="{anchor}" '
                f'font-size="7.4" font-weight="600" fill="#64748B">⇄ {esc(t_names)}</text>',
            )

    # 11. Draw Title Header & Operator / Frequency Legend
    _draw_network_header_and_legend(
        canvas=canvas,
        meta=meta,
        lines=primary_lines,
        style=style,
        legend_pos=legend_pos,
        left_sidebar_w=left_sidebar_w,
        right_sidebar_w=right_sidebar_w,
        top_header_h=top_header_h,
        bottom_legend_h=bottom_legend_h,
        has_stopping_patterns=network_has_stopping_patterns,
        inset_locator=spec.get("inset_locator"),
    )

    return canvas


def _compute_station_coordinates(
    stations: List[Dict[str, Any]],
    spec: Dict[str, Any],
    style: Dict[str, Any],
    is_geo: bool,
    offset_x: float,
    offset_y: float,
) -> Tuple[Dict[str, Point], Any]:
    has_latlon = any("lat" in s and "lon" in s and "x" not in s for s in stations)
    if (is_geo or has_latlon) and any("lat" in s and "lon" in s for s in stations):
        lats = [float(s["lat"]) for s in stations if "lat" in s]
        lons = [float(s["lon"]) for s in stations if "lon" in s]
        for wb in (spec.get("water_bodies") or []) + (spec.get("landmasses") or []):
            for pt in wb.get("points") or []:
                if isinstance(pt, dict) and "lat" in pt:
                    lats.append(float(pt["lat"]))
                    lons.append(float(pt["lon"]))
        min_lat, max_lat = min(lats), max(lats)
        min_lon, max_lon = min(lons), max(lons)
        mean_lat = 0.5 * (min_lat + max_lat)
        cos_lat = max(0.25, math.cos(math.radians(mean_lat)))
        span_lon = max(0.02, (max_lon - min_lon) * cos_lat)
        span_lat = max(0.02, max_lat - min_lat)
        target_w = float(style.get("map_width", 880.0))
        target_h = float(style.get("map_height", 600.0))
        scale = min(target_w / span_lon, target_h / span_lat)

        def proj(pt_or_lon: Any, maybe_lat: Optional[float] = None) -> Point:
            if maybe_lat is not None:
                lon_v, lat_v = float(pt_or_lon), float(maybe_lat)
            elif isinstance(pt_or_lon, dict):
                if "lat" in pt_or_lon and "lon" in pt_or_lon:
                    lon_v, lat_v = float(pt_or_lon["lon"]), float(pt_or_lon["lat"])
                else:
                    return (float(pt_or_lon["x"]), float(pt_or_lon["y"]))
            else:
                # [lat, lon] convention for geo arrays
                lat_v, lon_v = float(pt_or_lon[0]), float(pt_or_lon[1])
            px = offset_x + (lon_v - min_lon) * cos_lat * scale
            py = offset_y + (max_lat - lat_v) * scale
            return (px, py)

        st_xy = {
            s["id"]: proj(s["lon"], s["lat"]) if ("lat" in s and "lon" in s) else (float(s.get("x", 0)), float(s.get("y", 0)))
            for s in stations
        }
        return st_xy, proj

    # Schematic (x, y) grid coordinates
    xs = [float(s.get("x", i)) for i, s in enumerate(stations)] or [0.0]
    ys = [float(s.get("y", 0)) for s in stations] or [0.0]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    raw_span = max(max_x - min_x, max_y - min_y)
    # Auto-detect whether user gave grid units (e.g. 0..18) vs direct pixel units (e.g. 0..1200)
    if "grid_size" in (spec.get("layout") or {}) or "grid_size" in (spec.get("style") or {}):
        grid_sz = float(style.get("grid_size", 58.0))
    else:
        grid_sz = 1.0 if raw_span > 180.0 else float(style.get("grid_size", 58.0))

    def proj_grid(pt_or_x: Any, maybe_y: Optional[float] = None) -> Point:
        if maybe_y is not None:
            gx, gy = float(pt_or_x), float(maybe_y)
        elif isinstance(pt_or_x, dict):
            gx, gy = float(pt_or_x["x"]), float(pt_or_x["y"])
        else:
            gx, gy = float(pt_or_x[0]), float(pt_or_x[1])
        return (offset_x + (gx - min_x) * grid_sz, offset_y + (gy - min_y) * grid_sz)

    st_xy = {s["id"]: proj_grid(s.get("x", idx), s.get("y", 0)) for idx, s in enumerate(stations)}
    return st_xy, proj_grid


def _resolve_poly_points(
    item: Dict[str, Any],
    st_xy: Dict[str, Point],
    proj_fn: Any,
    is_geo: bool,
) -> List[Point]:
    pts: List[Point] = []
    if item.get("points"):
        for p in item["points"]:
            pts.append(proj_fn(p))
    elif item.get("stations"):
        for sid in item["stations"]:
            if str(sid) in st_xy:
                pts.append(st_xy[str(sid)])
    return dedupe_consecutive(pts)


def _build_canonical_hop_points(
    u: str,
    v: str,
    pu: Point,
    pv: Point,
    waypoints: Dict[str, Any],
    proj_fn: Any,
    is_geo: bool,
    bend_mode: str,
) -> List[Point]:
    key_fwd = f"{u}->{v}"
    key_rev = f"{v}->{u}"
    if key_fwd in waypoints:
        mids = [proj_fn(p) for p in waypoints[key_fwd]]
        return [pu, *mids, pv]
    if key_rev in waypoints:
        mids = [proj_fn(p) for p in reversed(waypoints[key_rev])]
        return [pu, *mids, pv]
    if is_geo or bend_mode == "straight":
        return [pu, pv]

    # Canonicalize undirected edge so shared corridors route through the exact same octilinear knee
    if u <= v:
        return _canonical_octilinear_knee(pu, pv, bend_mode)
    else:
        rev_pts = _canonical_octilinear_knee(pv, pu, bend_mode)
        return list(reversed(rev_pts))


def _draw_geographic_and_zone_backdrops(
    canvas: SvgCanvas,
    spec: Dict[str, Any],
    style: Dict[str, Any],
    proj_fn: Any,
) -> None:
    # Landmasses (for geographic maps like JR Hokkaido / islands)
    land_c = style.get("land_color", "#FEFCE8")
    for lm in spec.get("landmasses") or []:
        pts = [proj_fn(p) for p in (lm.get("points") or [])]
        if len(pts) >= 3:
            pd = fillet_polyline_path(pts, base_radius=float(lm.get("radius", 10.0)), closed=True)
            canvas.add(
                "backdrop",
                f'<path d="{pd}" fill="{esc(lm.get("fill", land_c))}" '
                f'stroke="{esc(lm.get("stroke", "#E2E8F0"))}" stroke-width="1.2"/>',
            )

    # Water bodies (polygons for bays/lakes/coasts, or thick ribbon paths for rivers like Thames/Yodo/Sumida)
    water_c = style.get("water_color", "#BAE6FD")
    for wb in spec.get("water_bodies") or []:
        pts = [proj_fn(p) for p in (wb.get("points") or [])]
        if len(pts) < 2:
            continue
        wtype = wb.get("type", "river" if len(pts) < 3 or not wb.get("closed", False) else "polygon")
        col = wb.get("color", water_c)
        if wtype == "polygon" or wb.get("closed"):
            pd = fillet_polyline_path(pts, base_radius=float(wb.get("radius", 18.0)), closed=True)
            canvas.add("backdrop", f'<path d="{pd}" fill="{esc(col)}" opacity="{fmt(float(wb.get("opacity", 0.65)))}"/>')
        else:
            pd = fillet_polyline_path(pts, base_radius=float(wb.get("radius", 26.0)), closed=False)
            rw = float(wb.get("width", 16.0))
            canvas.add(
                "backdrop",
                f'<path d="{pd}" fill="none" stroke="{esc(col)}" stroke-width="{fmt(rw)}" '
                f'stroke-linecap="round" stroke-linejoin="round" opacity="{fmt(float(wb.get("opacity", 0.72)))}"/>',
            )
        wname = wb.get("name", "")
        if wname:
            lp = proj_fn(wb["label_at"]) if wb.get("label_at") else pts[len(pts) // 2]
            canvas.add(
                "backdrop",
                f'<text x="{fmt(lp[0])}" y="{fmt(lp[1])}" text-anchor="middle" '
                f'font-size="10" font-style="italic" font-weight="700" fill="#0369A1" opacity="0.78">{esc(wname)}</text>',
            )

    # Fare / IC Card / City Zones (e.g. JR West ICOCA area, London Zone 1-6, JR Central TOICA)
    z_fill = style.get("zone_fill", "#F1F5F9")
    z_stroke = style.get("zone_stroke", "#CBD5E1")
    for zn in spec.get("zones") or []:
        if zn.get("rect"):
            x1, y1 = proj_fn(zn["rect"][0], zn["rect"][1])
            x2, y2 = proj_fn(zn["rect"][2], zn["rect"][3])
            rx_x, rx_y = min(x1, x2), min(y1, y2)
            rw, rh = abs(x2 - x1), abs(y2 - y1)
            canvas.add(
                "zones",
                f'<rect x="{fmt(rx_x)}" y="{fmt(rx_y)}" width="{fmt(rw)}" height="{fmt(rh)}" '
                f'rx="{fmt(float(zn.get("radius", 18.0)))}" fill="{esc(zn.get("fill", z_fill))}" fill-opacity="0.46" '
                f'stroke="{esc(zn.get("stroke", z_stroke))}" stroke-width="1.4" stroke-dasharray="6,4"/>',
            )
            lx, ly = rx_x + 14.0, rx_y + 20.0
        elif zn.get("points"):
            pts = [proj_fn(p) for p in zn["points"]]
            if len(pts) < 3:
                continue
            pd = fillet_polyline_path(pts, base_radius=float(zn.get("radius", 22.0)), closed=True)
            canvas.add(
                "zones",
                f'<path d="{pd}" fill="{esc(zn.get("fill", z_fill))}" fill-opacity="0.46" '
                f'stroke="{esc(zn.get("stroke", z_stroke))}" stroke-width="1.4" stroke-dasharray="6,4"/>',
            )
            lx, ly = pts[0][0] + 12.0, pts[0][1] + 18.0
        else:
            continue

        zname = zn.get("name", "")
        if zname:
            if zn.get("label_at"):
                lx, ly = proj_fn(zn["label_at"])
            canvas.add(
                "zones",
                f'<text x="{fmt(lx)}" y="{fmt(ly)}" font-size="10.5" font-weight="800" '
                f'fill="#64748B">{esc(zname)}</text>',
            )


def _draw_loop_direction_markers(
    canvas: SvgCanvas,
    c_pts: List[Point],
    cx_l: float,
    cy_l: float,
    color: str,
    loop_dir: str,
    inner_label: str,
    outer_label: str,
    placed_bboxes: List[Rect],
) -> None:
    """Render clean directional arrows and optional inner/outer loop callouts for circular lines."""
    # Place 2 subtle directional chevrons on opposite sides of the loop
    if len(c_pts) >= 4:
        indices = [0, len(c_pts) // 2]
        for idx in indices:
            p1 = c_pts[idx]
            p2 = c_pts[(idx + 1) % len(c_pts)]
            seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
            if seg_len < 28.0:
                continue
            mx, my = 0.5 * (p1[0] + p2[0]), 0.5 * (p1[1] + p2[1])
            ang = math.degrees(math.atan2(p2[1] - p1[1], p2[0] - p1[0]))
            if loop_dir == "ccw":
                ang += 180.0
            canvas.add(
                "tracks",
                f'<g transform="translate({fmt(mx)},{fmt(my)}) rotate({fmt(ang)})">'
                f'<polygon points="-4,-3.2 4.5,0 -4,3.2" fill="#FFFFFF" stroke="{esc(color)}" stroke-width="0.9"/>'
                f"</g>",
            )

    if inner_label or outer_label:
        lines_l: List[str] = []
        if outer_label:
            lines_l.append(f"↻ {outer_label}")
        if inner_label:
            lines_l.append(f"↺ {inner_label}")
        w_box = max(estimate_text_width(t, 8.6, bold=True) for t in lines_l) + 18.0
        h_box = len(lines_l) * 13.0 + 10.0
        bx = cx_l - 0.5 * w_box
        by = cy_l - 0.5 * h_box
        canvas.add(
            "callouts",
            f'<rect x="{fmt(bx)}" y="{fmt(by)}" width="{fmt(w_box)}" height="{fmt(h_box)}" '
            f'rx="8" fill="#FFFFFF" fill-opacity="0.92" stroke="{esc(color)}" stroke-width="1.3"/>',
        )
        for li, txt in enumerate(lines_l):
            canvas.add(
                "callouts",
                f'<text x="{fmt(cx_l)}" y="{fmt(by + 14.0 + li * 13.0)}" text-anchor="middle" '
                f'font-size="8.6" font-weight="700" fill="{esc(color)}">{esc(txt)}</text>',
            )
        placed_bboxes.append((bx, by, bx + w_box, by + h_box))


def _choose_best_label_slot(
    cx: float,
    cy: float,
    hw: float,
    hh: float,
    w_lbl: float,
    h_lbl: float,
    preferred: str,
    placed_bboxes: List[Rect],
    segment_obstacles: List[Tuple[Point, Point, float]],
    canvas_w: float,
    canvas_h: float,
    min_x: float,
    min_y: float,
    outward_dir: Optional[Point] = None,
) -> Tuple[float, float, str, Rect, Optional[Point], float]:
    def _build_ring(pad_d: float) -> List[Tuple[str, float, float, str, Rect, Point, Point]]:
        # (name, text_x, baseline_y, anchor, bbox, dir_unit, leader_anchor_pt)
        return [
            ("E", cx + hw + pad_d, cy + 3.5, "start", (cx + hw + pad_d, cy - 7.5, cx + hw + pad_d + w_lbl, cy - 7.5 + h_lbl), (1.0, 0.0), (cx + hw + pad_d - 2.0, cy)),
            ("W", cx - hw - pad_d, cy + 3.5, "end", (cx - hw - pad_d - w_lbl, cy - 7.5, cx - hw - pad_d, cy - 7.5 + h_lbl), (-1.0, 0.0), (cx - hw - pad_d + 2.0, cy)),
            ("N", cx, cy - hh - pad_d - (h_lbl - 10.5), "middle", (cx - 0.5 * w_lbl, cy - hh - pad_d - h_lbl, cx + 0.5 * w_lbl, cy - hh - pad_d), (0.0, -1.0), (cx, cy - hh - pad_d + 1.0)),
            ("S", cx, cy + hh + pad_d + 9.5, "middle", (cx - 0.5 * w_lbl, cy + hh + pad_d, cx + 0.5 * w_lbl, cy + hh + pad_d + h_lbl), (0.0, 1.0), (cx, cy + hh + pad_d - 1.0)),
            ("NE", cx + hw + pad_d - 1.0, cy - hh - pad_d + 2.0 - (h_lbl - 10.5), "start", (cx + hw + pad_d - 1.0, cy - hh - pad_d + 2.0 - h_lbl, cx + hw + pad_d - 1.0 + w_lbl, cy - hh - pad_d + 2.0), (0.707, -0.707), (cx + hw + pad_d - 3.0, cy - hh - pad_d + 4.0)),
            ("NW", cx - hw - pad_d + 1.0, cy - hh - pad_d + 2.0 - (h_lbl - 10.5), "end", (cx - hw - pad_d + 1.0 - w_lbl, cy - hh - pad_d + 2.0 - h_lbl, cx - hw - pad_d + 1.0, cy - hh - pad_d + 2.0), (-0.707, -0.707), (cx - hw - pad_d + 3.0, cy - hh - pad_d + 4.0)),
            ("SE", cx + hw + pad_d - 1.0, cy + hh + pad_d + 6.0, "start", (cx + hw + pad_d - 1.0, cy + hh + pad_d - 4.0, cx + hw + pad_d - 1.0 + w_lbl, cy + hh + pad_d - 4.0 + h_lbl), (0.707, 0.707), (cx + hw + pad_d - 3.0, cy + hh + pad_d - 2.0)),
            ("SW", cx - hw - pad_d + 1.0, cy + hh + pad_d + 6.0, "end", (cx - hw - pad_d + 1.0 - w_lbl, cy + hh + pad_d - 4.0, cx - hw - pad_d + 1.0, cy + hh + pad_d - 4.0 + h_lbl), (-0.707, 0.707), (cx - hw - pad_d + 3.0, cy + hh + pad_d - 2.0)),
        ]

    def _score_bbox(bb: Rect, idx: int, dir_u: Point, ring_penalty: float) -> Tuple[float, float]:
        tie = idx * 1.2 + ring_penalty
        if outward_dir is not None:
            dot = dir_u[0] * outward_dir[0] + dir_u[1] * outward_dir[1]
            tie += (1.0 - dot) * 4.5  # gently favor outward radial labels on loop lines
        overlap_pen = 0.0
        if bb[0] < min_x or bb[1] < min_y or bb[2] > canvas_w - 8.0 or bb[3] > canvas_h - 6.0:
            overlap_pen += 4000.0
        for ob in placed_bboxes:
            area = _rects_overlap(bb, ob, pad=2.0)
            if area > 0:
                overlap_pen += 180.0 + area * 8.0
        for seg in segment_obstacles:
            overlap_pen += _rect_to_seg_penalty(bb, seg)
        return (tie + overlap_pen, overlap_pen)

    inner_ring = _build_ring(5.5)
    if preferred and preferred != "AUTO":
        for cname, tx, ty, anc, bb, dir_u, _lp in inner_ring:
            if cname == preferred:
                _, ov = _score_bbox(bb, 0, dir_u, 0.0)
                return (tx, ty, anc, bb, None, ov)

    best_score = float("inf")
    best_ov = 0.0
    best_res: Tuple[float, float, str, Rect, Optional[Point], float] = (
        inner_ring[0][1], inner_ring[0][2], inner_ring[0][3], inner_ring[0][4], None, 0.0
    )

    for idx, (_cname, tx, ty, anc, bb, dir_u, _lp) in enumerate(inner_ring):
        sc, ov = _score_bbox(bb, idx, dir_u, 0.0)
        if sc < best_score:
            best_score = sc
            best_ov = ov
            best_res = (tx, ty, anc, bb, None, ov)
            if sc < 2.0:
                return best_res

    # If all 8 immediate slots collide, try an extended outer ring with a subtle dotted leader line
    if best_ov >= 120.0:
        outer_ring = _build_ring(24.0)
        for idx, (_cname, tx, ty, anc, bb, dir_u, lp) in enumerate(outer_ring):
            sc, ov = _score_bbox(bb, idx, dir_u, 40.0)
            if sc < best_score:
                best_score = sc
                best_ov = ov
                best_res = (tx, ty, anc, bb, lp, ov)

    return best_res


def _draw_angled_station_label(
    canvas: SvgCanvas,
    sid: str,
    x: float,
    y: float,
    angle: float,
    primary: str,
    secondary: str,
    fs_p: float,
    fs_s: float,
    is_major: bool,
    style: Dict[str, Any],
) -> None:
    fw = "800" if is_major else "600"
    p_col = style.get("text_primary", "#111827")
    s_col = style.get("text_secondary", "#4B5563")
    canvas.add(
        "labels",
        f'<g class="station-node" data-station-id="{esc(sid)}" transform="translate({fmt(x)},{fmt(y)}) rotate({fmt(angle)})">'
        f'<text class="halo" x="0" y="0" text-anchor="start" font-size="{fmt(fs_p)}" font-weight="{fw}" fill="{esc(p_col)}">{esc(primary)}</text>'
        + (
            f'<text class="halo" x="0" y="{fmt(fs_s + 1.8)}" text-anchor="start" font-size="{fmt(fs_s)}" font-weight="600" fill="{esc(s_col)}">{esc(secondary)}</text>'
            if secondary
            else ""
        )
        + "</g>",
    )


def _draw_annotations_and_service_cards(
    canvas: SvgCanvas,
    spec: Dict[str, Any],
    st_xy: Dict[str, Point],
    proj_fn: Any,
    style: Dict[str, Any],
    placed_bboxes: Optional[List[Rect]] = None,
) -> None:
    # Text annotations / frequency notes (London Frequency Map style: "Every other train calls at...")
    for ann in spec.get("annotations") or []:
        text = ann.get("text", "")
        if not text:
            continue
        if ann.get("at"):
            ax, ay = proj_fn(ann["at"])
        elif ann.get("station") in st_xy:
            sx, sy = st_xy[ann["station"]]
            ax = sx + float(ann.get("dx", 28.0))
            ay = sy + float(ann.get("dy", -24.0))
        else:
            continue

        if ann.get("station") in st_xy:
            tx_s, ty_s = st_xy[ann["station"]]
            canvas.add(
                "callouts",
                f'<line x1="{fmt(tx_s)}" y1="{fmt(ty_s)}" x2="{fmt(ax)}" y2="{fmt(ay)}" '
                f'stroke="#64748B" stroke-width="1.0" stroke-dasharray="2.5,2.5"/>',
            )
        lines_txt = str(text).split("\n")
        w_box = max(estimate_text_width(line, 8.6, bold=True) for line in lines_txt) + 14.0
        h_box = len(lines_txt) * 11.5 + 8.0
        canvas.add(
            "callouts",
            f'<rect x="{fmt(ax - 6)}" y="{fmt(ay - 10)}" width="{fmt(w_box)}" height="{fmt(h_box)}" '
            f'rx="4" fill="#FFFFFF" fill-opacity="0.93" stroke="#94A3B8" stroke-width="0.9"/>',
        )
        for li, ltxt in enumerate(lines_txt):
            canvas.add(
                "callouts",
                f'<text x="{fmt(ax + 1)}" y="{fmt(ay + li * 11.5)}" font-size="8.5" font-weight="600" '
                f'fill="#334155">{esc(ltxt)}</text>',
            )
        if placed_bboxes is not None:
            placed_bboxes.append((ax - 6, ay - 10, ax - 6 + w_box, ay - 10 + h_box))

    # Regional Limited Express Route Cards (JR Hokkaido / JR Kyushu / tourist map style)
    for card in spec.get("service_cards") or []:
        if not card.get("at"):
            continue
        cx, cy = proj_fn(card["at"])
        ctitle = card.get("title", "Limited Express")
        csub = card.get("sublabel", "")
        full_title = f"{csub} {ctitle}".strip()
        croute = card.get("route", "")
        cdur = card.get("duration", "")
        cbadge = card.get("badge", "")
        ccol = card.get("color", style.get("accent_color", "#E50012"))

        badge_w = (estimate_text_width(cbadge, 7.2, True) + 18.0) if cbadge else 0.0
        w_c = max(
            175.0,
            estimate_text_width(full_title, 10.2, bold=True) + badge_w + 26.0,
            estimate_text_width(croute, 9.5, bold=True) + 24.0,
            estimate_text_width(cdur, 8.5, bold=False) + 24.0,
        )
        h_c = 56.0 if cdur else 44.0
        canvas.add(
            "callouts",
            f'<g filter="url(#shadow-soft)">'
            f'<rect x="{fmt(cx)}" y="{fmt(cy)}" width="{fmt(w_c)}" height="{fmt(h_c)}" rx="6" '
            f'fill="#FFFFFF" stroke="{esc(ccol)}" stroke-width="1.6"/>'
            f'<rect x="{fmt(cx)}" y="{fmt(cy)}" width="5" height="{fmt(h_c)}" rx="2.5" fill="{esc(ccol)}"/>'
            f'<text x="{fmt(cx + 12)}" y="{fmt(cy + 15)}" font-size="10.2" font-weight="800" fill="#0F172A">'
            f'{esc(full_title)}</text>'
            + (
                f'<rect x="{fmt(cx + w_c - estimate_text_width(cbadge, 7.2, True) - 14)}" y="{fmt(cy + 5.5)}" '
                f'width="{fmt(estimate_text_width(cbadge, 7.2, True) + 8)}" height="12" rx="3" fill="#334155"/>'
                f'<text x="{fmt(cx + w_c - 10 - 0.5 * estimate_text_width(cbadge, 7.2, True))}" y="{fmt(cy + 14)}" '
                f'text-anchor="middle" font-size="7.0" font-weight="700" fill="#FFFFFF">{esc(cbadge)}</text>'
                if cbadge
                else ""
            )
            + f'<text x="{fmt(cx + 12)}" y="{fmt(cy + 31)}" font-size="9.4" font-weight="700" fill="{esc(ccol)}">{esc(croute)}</text>'
            + (
                f'<text x="{fmt(cx + 12)}" y="{fmt(cy + 46)}" font-size="8.4" font-weight="600" fill="#475569">{esc(cdur)}</text>'
                if cdur
                else ""
            )
            + "</g>",
        )
        if placed_bboxes is not None:
            placed_bboxes.append((cx, cy, cx + w_c, cy + h_c))


def _draw_network_header_and_legend(
    canvas: SvgCanvas,
    meta: Dict[str, Any],
    lines: List[Dict[str, Any]],
    style: Dict[str, Any],
    legend_pos: str,
    left_sidebar_w: float,
    right_sidebar_w: float,
    top_header_h: float,
    bottom_legend_h: float,
    has_stopping_patterns: bool = False,
    inset_locator: Optional[Dict[str, Any]] = None,
) -> None:
    title = meta.get("title", "Transit Route Map")
    subtitle = meta.get("subtitle", "")
    operator = meta.get("operator", "")
    accent = style.get("accent_color", "#0072BC")
    line_badge_style = style.get("line_badge_style", "jr_square")

    # Optional British Rail / National Rail Top-Right Emblem + Stacked Uppercase Title (uk_mainline_geo style)
    if style.get("br_emblem"):
        em_x = canvas.width - 115.0
        draw_br_double_arrow(canvas, em_x, 58.0, width=124.0, color=accent, layer="legend")
        title_lines = str(meta.get("stacked_title") or title).split("\n")
        if len(title_lines) == 1 and len(title_lines[0]) > 14:
            words = title_lines[0].upper().split()
            if len(words) >= 3:
                title_lines = [words[0], words[1], " ".join(words[2:])]
        for ti, tline in enumerate(title_lines):
            canvas.add(
                "legend",
                f'<text class="halo-white" x="{fmt(canvas.width - 28.0)}" y="{fmt(146.0 + ti * 34.0)}" '
                f'text-anchor="end" font-size="28" font-weight="900" letter-spacing="1.0" fill="#0F172A">{esc(tline.upper())}</text>',
            )

    # Optional Bottom-Left Mini Geographic Locator Inset (showing region outline + red route bounding box)
    if isinstance(inset_locator, dict):
        iw = float(inset_locator.get("width", 142.0))
        ih = float(inset_locator.get("height", 172.0))
        ix = 18.0
        iy = canvas.height - ih - 18.0
        canvas.add(
            "legend",
            f'<rect x="{fmt(ix)}" y="{fmt(iy)}" width="{fmt(iw)}" height="{fmt(ih)}" '
            f'fill="#BAE6FD" stroke="#0F172A" stroke-width="1.4"/>',
        )
        outline = inset_locator.get("outline") or [
            [0.36, 0.08], [0.52, 0.06], [0.58, 0.16], [0.64, 0.30], [0.58, 0.42],
            [0.74, 0.56], [0.84, 0.72], [0.86, 0.84], [0.68, 0.88], [0.46, 0.90],
            [0.24, 0.95], [0.18, 0.88], [0.34, 0.80], [0.24, 0.72], [0.34, 0.62],
            [0.30, 0.46], [0.24, 0.30], [0.30, 0.16],
        ]
        o_pts = [(ix + float(p[0]) * iw, iy + float(p[1]) * ih) for p in outline]
        if len(o_pts) >= 3:
            pd_out = fillet_polyline_path(o_pts, base_radius=4.0, closed=True)
            canvas.add("legend", f'<path d="{pd_out}" fill="#F8FAFC" stroke="#64748B" stroke-width="1.0"/>')
        hb = inset_locator.get("highlight_box") or [0.48, 0.64, 0.24, 0.20]
        canvas.add(
            "legend",
            f'<rect x="{fmt(ix + float(hb[0]) * iw)}" y="{fmt(iy + float(hb[1]) * ih)}" '
            f'width="{fmt(float(hb[2]) * iw)}" height="{fmt(float(hb[3]) * ih)}" '
            f'fill="none" stroke="#DC2626" stroke-width="2.2"/>',
        )

    if legend_pos == "none":
        return

    if legend_pos == "right":
        # Great Northern / UK TOC Editorial Right-Hand Route Guide with Numbered Slanted Flags & Service Notes
        rx = canvas.width - right_sidebar_w + 10.0
        rw = right_sidebar_w - 26.0
        # Top-right operator ribbon pill
        if operator:
            canvas.add(
                "legend",
                f'<polygon points="{fmt(canvas.width - 178)},16 {fmt(canvas.width - 18)},16 {fmt(canvas.width - 18)},42 {fmt(canvas.width - 166)},42" fill="#4A235A"/>'
                f'<text x="{fmt(canvas.width - 96)}" y="34" text-anchor="middle" font-size="13" font-weight="800" fill="#FFFFFF">{esc(operator)}</text>',
            )
        y_cur = 96.0
        canvas.add(
            "legend",
            f'<text x="{fmt(rx)}" y="{fmt(y_cur)}" font-size="22" font-weight="800" fill="{esc(accent)}">{esc(title)}</text>',
        )
        y_cur += 22.0
        if subtitle:
            # Wrap subtitle cleanly at ~44 chars
            words = str(subtitle).split()
            cur_l = ""
            for wd in words:
                if len(cur_l) + len(wd) + 1 > 46:
                    canvas.add("legend", f'<text x="{fmt(rx)}" y="{fmt(y_cur)}" font-size="10.2" font-weight="600" fill="#334155">{esc(cur_l)}</text>')
                    y_cur += 14.5
                    cur_l = wd
                else:
                    cur_l = (cur_l + " " + wd).strip()
            if cur_l:
                canvas.add("legend", f'<text x="{fmt(rx)}" y="{fmt(y_cur)}" font-size="10.2" font-weight="600" fill="#334155">{esc(cur_l)}</text>')
                y_cur += 24.0
        else:
            y_cur += 10.0

        for idx, ln in enumerate(lines):
            lid = ln.get("id", f"line_{idx}")
            lcol = ln.get("color", accent)
            lnum = ln.get("symbol") or str(idx + 1)
            lname = ln.get("name", lid)
            canvas.add(
                "legend",
                f'<g data-line-id="{esc(lid)}">'
                f'<polygon points="{fmt(rx)},{fmt(y_cur - 10)} {fmt(rx + 20)},{fmt(y_cur - 10)} {fmt(rx + 26)},{fmt(y_cur + 5)} {fmt(rx + 6)},{fmt(y_cur + 5)}" fill="{esc(lcol)}"/>'
                f'<text x="{fmt(rx + 36)}" y="{fmt(y_cur + 2)}" font-size="12.5" font-weight="800" fill="#0F172A">{esc(lnum)}  {esc(lname)}</text>',
            )
            y_cur += 19.0
            for note in ln.get("notes") or []:
                canvas.add(
                    "legend",
                    f'<text x="{fmt(rx + 46)}" y="{fmt(y_cur)}" font-size="9.5" font-weight="500" fill="#334155">• {esc(note)}</text>',
                )
                y_cur += 14.5
            canvas.add("legend", "</g>")
            y_cur += 10.0
        return

    if legend_pos == "left":
        # JR West `ubn_en.pdf` style Left Sidebar Line Index + Title
        sw = left_sidebar_w - 16.0
        sub_short = subtitle.split("·")[0].strip() if subtitle else ""
        canvas.add(
            "legend",
            f'<rect x="12" y="12" width="{fmt(sw)}" height="{fmt(canvas.height - 24)}" rx="8" '
            f'fill="#FFFFFF" stroke="#E2E8F0" stroke-width="1.2"/>'
            f'<rect x="24" y="26" width="8" height="22" rx="2" fill="{esc(accent)}"/>'
            f'<text x="38" y="44" font-size="18" font-weight="900" fill="#0F172A">{esc(title)}</text>',
        )
        if sub_short:
            canvas.add("legend", f'<text x="38" y="60" font-size="10.2" font-weight="600" fill="#475569">{esc(sub_short)}</text>')
        y_cursor = 88.0
        canvas.add("legend", f'<line x1="24" y1="70" x2="{fmt(sw - 4)}" y2="70" stroke="#E2E8F0" stroke-width="1"/>')

        for ln in lines:
            if y_cursor > canvas.height - 34.0:
                break
            lid = ln.get("id", "")
            lcol = ln.get("color", accent)
            lsym = ln.get("symbol", "")
            lname = ln.get("name", lid)
            lsub = ln.get("name_secondary", "")
            row_h = 32.0 if lsub else 24.0
            canvas.add("legend", f'<g data-line-id="{esc(lid)}">')
            badge_cy = y_cursor + (4.0 if lsub else 0.0)
            if ln.get("track_style") == "shinkansen":
                draw_track_path(canvas, f"M 25 {fmt(badge_cy)} L 45 {fmt(badge_cy)}", lcol, 6.0, "shinkansen", layer="legend")
            elif ln.get("track_style") == "dashed":
                draw_track_path(canvas, f"M 25 {fmt(badge_cy)} L 45 {fmt(badge_cy)}", lcol, 4.5, "dashed", layer="legend")
            else:
                draw_line_symbol_badge(canvas, 35.0, badge_cy, lsym, lcol, line_badge_style, scale=1.0, layer="legend")
            canvas.add(
                "legend",
                f'<text x="52" y="{fmt(y_cursor + 2.0)}" font-size="10.6" font-weight="800" fill="#111827">{esc(lname)}</text>'
                + (
                    f'<text x="52" y="{fmt(y_cursor + 13.5)}" font-size="8.8" font-weight="600" fill="#64748B">{esc(lsub)}</text>'
                    if lsub
                    else ""
                )
                + f'<line x1="24" y1="{fmt(y_cursor + row_h - 9.0)}" x2="{fmt(sw - 4)}" y2="{fmt(y_cursor + row_h - 9.0)}" stroke="#F1F5F9" stroke-width="1"/>'
                + "</g>",
            )
            y_cursor += row_h

        if has_stopping_patterns:
            ky = max(y_cursor + 10.0, canvas.height - 134.0)
            hfill = style.get("hub_fill", "#1E293B")
            canvas.add(
                "legend",
                f'<rect x="20" y="{fmt(ky)}" width="{fmt(sw - 16)}" height="114" rx="6" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1"/>'
                f'<text x="30" y="{fmt(ky + 16)}" font-size="9.8" font-weight="800" fill="#334155">Stopping Pattern Key · 停車駅凡例</text>'
                # Major hub symbol
                f'<rect x="30" y="{fmt(ky + 24)}" width="22" height="12" rx="3" fill="{esc(hfill)}"/>'
                f'<text x="41" y="{fmt(ky + 32.5)}" text-anchor="middle" font-size="6.5" font-weight="800" fill="#FFFFFF">HUB</text>'
                f'<text x="58" y="{fmt(ky + 33)}" font-size="8.8" font-weight="600" fill="#1E293B">Major Hub (all visiting services call)</text>'
                # Regular stop ●
                f'<line x1="30" y1="{fmt(ky + 49)}" x2="52" y2="{fmt(ky + 49)}" stroke="{esc(accent)}" stroke-width="5" stroke-linecap="round"/>'
                f'<circle cx="41" cy="{fmt(ky + 49)}" r="3.4" fill="#FFFFFF" stroke="#0F172A" stroke-width="1.5"/>'
                f'<text x="58" y="{fmt(ky + 52)}" font-size="8.8" font-weight="600" fill="#1E293B">Service Stops (停車)</text>'
                # Conditional / Peak stop ◎
                f'<line x1="30" y1="{fmt(ky + 67)}" x2="52" y2="{fmt(ky + 67)}" stroke="{esc(accent)}" stroke-width="5" stroke-linecap="round"/>'
                f'<circle cx="41" cy="{fmt(ky + 67)}" r="3.8" fill="#FFFFFF" stroke="#0F172A" stroke-width="1.4"/>'
                f'<circle cx="41" cy="{fmt(ky + 67)}" r="1.6" fill="{esc(accent)}"/>'
                f'<text x="58" y="{fmt(ky + 70)}" font-size="8.8" font-weight="600" fill="#1E293B">Peak / Limited Stop (一部・ピーク停車)</text>'
                # Passes non-stop
                f'<line x1="30" y1="{fmt(ky + 85)}" x2="52" y2="{fmt(ky + 85)}" stroke="#D9468F" stroke-width="5" stroke-linecap="round"/>'
                f'<text x="58" y="{fmt(ky + 88)}" font-size="8.8" font-weight="600" fill="#1E293B">Passes Non-Stop (通過)</text>'
                # Peak-only route
                f'<line x1="30" y1="{fmt(ky + 101)}" x2="52" y2="{fmt(ky + 101)}" stroke="#7C3AED" stroke-width="4" stroke-dasharray="6,4" stroke-linecap="round"/>'
                f'<text x="58" y="{fmt(ky + 104)}" font-size="8.8" font-weight="600" fill="#1E293B">Peak-Hours Only Route (ラッシュ時のみ)</text>',
            )
        return

    if legend_pos == "top":
        # Osaka Metro style Top Brand Banner + Line Pills Grid
        brand_label = operator or title
        brand_sub = (subtitle.split("·")[0].strip() if subtitle else "Route Map")
        brand_w = max(184.0, estimate_text_width(brand_label, 17.0, True) + 28.0, estimate_text_width(brand_sub, 10.5, True) + 28.0)
        canvas.add(
            "legend",
            f'<rect x="0" y="0" width="{fmt(canvas.width)}" height="{fmt(top_header_h - 8)}" fill="#FFFFFF"/>'
            f'<line x1="20" y1="{fmt(top_header_h - 8)}" x2="{fmt(canvas.width - 20)}" y2="{fmt(top_header_h - 8)}" '
            f'stroke="#E2E8F0" stroke-width="1.4"/>'
            f'<rect x="22" y="16" width="{fmt(brand_w)}" height="62" rx="6" fill="{esc(accent)}"/>'
            f'<text x="34" y="43" font-size="17" font-weight="900" fill="#FFFFFF">{esc(brand_label)}</text>'
            f'<text x="34" y="63" font-size="10.5" font-weight="600" fill="#E0F2FE">{esc(brand_sub)}</text>',
        )
        lx0 = 22.0 + brand_w + 22.0
        cols = max(3, min(5, int((canvas.width - lx0 - 24) // 165)))
        col_w = (canvas.width - lx0 - 24) / cols
        for idx, ln in enumerate(lines):
            c_i = idx % cols
            r_i = idx // cols
            px = lx0 + c_i * col_w
            py = 29.0 + r_i * 27.0
            if py > top_header_h - 16:
                break
            draw_line_symbol_badge(
                canvas, px + 10, py, ln.get("symbol", ""), ln.get("color", accent), line_badge_style, scale=0.95, layer="legend"
            )
            canvas.add(
                "legend",
                f'<text data-line-id="{esc(ln.get("id", ""))}" x="{fmt(px + 25)}" y="{fmt(py + 3.5)}" '
                f'font-size="10.2" font-weight="800" fill="#111827">{esc(ln.get("name", ""))}</text>',
            )
        return

    # Standard top-left title header for bottom / bottom_frequency legends
    canvas.add(
        "legend",
        f'<text x="26" y="34" font-size="22" font-weight="900" fill="#0F172A">{esc(title)}</text>',
    )
    if subtitle:
        canvas.add(
            "legend",
            f'<text x="26" y="53" font-size="12" font-weight="700" fill="#475569">{esc(subtitle)}</text>',
        )

    fy0 = canvas.height - bottom_legend_h + 6.0
    canvas.add(
        "legend",
        f'<rect x="18" y="{fmt(fy0)}" width="{fmt(canvas.width - 36)}" height="{fmt(bottom_legend_h - 18)}" '
        f'rx="8" fill="#FFFFFF" fill-opacity="0.95" stroke="#E2E8F0" stroke-width="1.2"/>',
    )

    if legend_pos == "bottom_frequency":
        # London Frequency Map 3-Panel Footer: Key | Frequency Scale (tph) | Operators & Lines
        ky = fy0 + 20.0
        canvas.add("legend", f'<text x="34" y="{fmt(ky)}" font-size="11" font-weight="800" fill="#64748B">Key</text>')
        # Symbols key
        canvas.add(
            "legend",
            f'<circle cx="44" cy="{fmt(ky + 18)}" r="5" fill="#FFFFFF" stroke="#111827" stroke-width="2.1"/>'
            f'<text x="55" y="{fmt(ky + 21.5)}" font-size="9.2" font-weight="600" fill="#1E293B">Interchange</text>'
            f'<line x1="128" y1="{fmt(ky + 11)}" x2="128" y2="{fmt(ky + 25)}" stroke="#111827" stroke-width="2.6"/>'
            f'<text x="137" y="{fmt(ky + 21.5)}" font-size="9.2" font-weight="600" fill="#1E293B">= Major Terminus</text>'
            f'<line x1="36" y1="{fmt(ky + 39)}" x2="56" y2="{fmt(ky + 39)}" stroke="#334155" stroke-width="1.8" stroke-dasharray="5,3.5"/>'
            f'<text x="63" y="{fmt(ky + 42.5)}" font-size="9.2" font-weight="600" fill="#1E293B">Peak / Irregular</text>'
            f'<line x1="148" y1="{fmt(ky + 39)}" x2="168" y2="{fmt(ky + 39)}" stroke="#334155" stroke-width="1.6" stroke-dasharray="2,3.5"/>'
            f'<text x="175" y="{fmt(ky + 42.5)}" font-size="9.2" font-weight="600" fill="#1E293B">No off-peak</text>',
        )

        # Frequency visual staircase (1, 2, 4, 8, 16, 24+ tph)
        fx0 = 268.0
        canvas.add(
            "legend",
            f'<text x="{fmt(fx0)}" y="{fmt(ky)}" font-size="11" font-weight="800" fill="#64748B">'
            f'Frequency (tph = trains per hour)</text>',
        )
        tiers_demo = [(1, "1 tph"), (2, "2 tph"), (4, "4 tph"), (8, "8 tph"), (16, "16 tph"), (24, "24+ tph")]
        for ti, (t_val, t_lbl) in enumerate(tiers_demo):
            sw_t, _ = tph_to_stroke(float(t_val))
            bx = fx0 + ti * 50.0
            by_bar = ky + 22.0
            canvas.add(
                "legend",
                f'<line x1="{fmt(bx)}" y1="{fmt(by_bar)}" x2="{fmt(bx + 36)}" y2="{fmt(by_bar)}" '
                f'stroke="#475569" stroke-width="{fmt(sw_t)}" stroke-linecap="butt"/>'
                f'<text x="{fmt(bx + 18)}" y="{fmt(ky + 44)}" text-anchor="middle" '
                f'font-size="8.6" font-weight="700" fill="#334155">{esc(t_lbl)}</text>',
            )

        # Operators / Lines grid on right & lower band
        ox0 = 595.0 if canvas.width >= 1080 else 34.0
        oy0 = ky if canvas.width >= 1080 else ky + 62.0
        canvas.add("legend", f'<text x="{fmt(ox0)}" y="{fmt(oy0)}" font-size="11" font-weight="800" fill="#64748B">Lines &amp; Operators</text>')
        avail_w = canvas.width - ox0 - 34.0
        cols = max(2, min(4, int(avail_w // 188)))
        col_w = avail_w / cols
        for idx, ln in enumerate(lines):
            cx_l = ox0 + (idx % cols) * col_w
            cy_l = oy0 + 18.0 + (idx // cols) * 20.0
            if cy_l > canvas.height - 18.0:
                break
            lcol = ln.get("color", accent)
            tph_v = ln.get("tph")
            tph_tag = f" ({fmt(float(tph_v))}tph)" if tph_v is not None else ""
            canvas.add(
                "legend",
                f'<g data-line-id="{esc(ln.get("id", ""))}">'
                f'<line x1="{fmt(cx_l)}" y1="{fmt(cy_l)}" x2="{fmt(cx_l + 18)}" y2="{fmt(cy_l)}" '
                f'stroke="{esc(lcol)}" stroke-width="5" stroke-linecap="round"/>'
                f'<text x="{fmt(cx_l + 24)}" y="{fmt(cy_l + 3.3)}" font-size="9.0" font-weight="700" '
                f'fill="#1E293B">{esc(ln.get("name", "") + tph_tag)}</text>'
                f"</g>",
            )
    else:
        # Clean Bottom Line Directory (JR East / JR Central / Tokyo Subway / Geographic)
        avail_w = canvas.width - 68.0
        cols = max(2, min(5, int(avail_w // 195)))
        col_w = avail_w / cols
        for idx, ln in enumerate(lines):
            cx_l = 36.0 + (idx % cols) * col_w
            cy_l = fy0 + 24.0 + (idx // cols) * 23.0
            if cy_l > canvas.height - 16.0:
                break
            lcol = ln.get("color", accent)
            lsym = ln.get("symbol", "")
            lname = ln.get("name", ln.get("id", ""))
            lsub = ln.get("name_secondary", "")
            lbl = f"{lname}  {lsub}".strip()
            canvas.add("legend", f'<g data-line-id="{esc(ln.get("id", ""))}">')
            if ln.get("track_style") == "shinkansen":
                draw_track_path(canvas, f"M {fmt(cx_l)} {fmt(cy_l)} L {fmt(cx_l + 20)} {fmt(cy_l)}", lcol, 5.5, "shinkansen", layer="legend")
            else:
                draw_line_symbol_badge(canvas, cx_l + 9, cy_l, lsym, lcol, line_badge_style, scale=0.92, layer="legend")
            canvas.add(
                "legend",
                f'<text x="{fmt(cx_l + 24)}" y="{fmt(cy_l + 3.5)}" font-size="9.8" font-weight="700" '
                f'fill="#1E293B">{esc(lbl)}</text></g>',
            )
