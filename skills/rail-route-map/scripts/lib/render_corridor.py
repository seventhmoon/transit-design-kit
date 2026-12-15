"""Corridor and strip layout engines:
1. vertical_corridor (Nankai / Odakyu / Kintetsu parallel vertical service-dot matrix + 90-deg curved branches)
2. horizontal_strip  (Hankyu / Keihan / Hanshin split-pillar horizontal stopping-pattern diagram)
3. in_car_lcd        (Tokyo Metro / JR East / Toei single-line over-door & LCD route strip)
"""

from __future__ import annotations
from typing import Any, Dict, List, Optional, Set, Tuple

from .svg_primitives import (
    SvgCanvas,
    contrast_text_color,
    draw_line_symbol_badge,
    draw_station_badge,
    esc,
    estimate_text_width,
    fmt,
    has_cjk,
    is_cjk_only,
)


def _normalize_stops(service: Dict[str, Any]) -> Dict[str, str]:
    """Return mapping station_id -> 'stop' | 'conditional'."""
    raw = service.get("stops", {})
    out: Dict[str, str] = {}
    if isinstance(raw, dict):
        for sid, val in raw.items():
            if val in (True, "stop", "solid", "all", "origin", "here", 1) or (
                isinstance(val, (int, float)) and not isinstance(val, bool)
            ):
                out[str(sid)] = "stop"
            elif val in ("conditional", "partial", "peak", "hollow", "limited"):
                out[str(sid)] = "conditional"
            elif val in ("dir_right", "right", "eastbound", "upbound_only"):
                out[str(sid)] = "dir_right"
            elif val in ("dir_left", "left", "westbound", "downbound_only"):
                out[str(sid)] = "dir_left"
            elif isinstance(val, dict):
                st = str(val.get("type", "stop")).lower()
                if st not in ("pass", "skip"):
                    if st in ("dir_right", "right", "eastbound"):
                        out[str(sid)] = "dir_right"
                    elif st in ("dir_left", "left", "westbound"):
                        out[str(sid)] = "dir_left"
                    elif st in ("conditional", "partial", "peak", "hollow"):
                        out[str(sid)] = "conditional"
                    else:
                        out[str(sid)] = "stop"
    elif isinstance(raw, list):
        for item in raw:
            if isinstance(item, str):
                out[item] = "stop"
            elif isinstance(item, dict) and "station" in item:
                out[str(item["station"])] = str(item.get("type", "stop"))
    for sid in service.get("conditional_stops", []) or []:
        out[str(sid)] = "conditional"
    return out


# ============================================================================
# 1. VERTICAL CORRIDOR (Nankai Style)
# ============================================================================


def render_vertical_corridor(spec: Dict[str, Any], style: Dict[str, Any]) -> SvgCanvas:
    meta = spec.get("meta") or {}
    title = meta.get("title", "Route Map")
    subtitle = meta.get("subtitle", "")

    stations_list: List[Dict[str, Any]] = spec.get("stations") or []
    station_by_id: Dict[str, Dict[str, Any]] = {s["id"]: s for s in stations_list}

    branches: List[Dict[str, Any]] = spec.get("branches") or []
    branch_station_ids: Set[str] = set()
    branches_by_from: Dict[str, List[Dict[str, Any]]] = {}
    for br in branches:
        for bs in br.get("stations") or []:
            branch_station_ids.add(bs["id"] if isinstance(bs, dict) else str(bs))
        j_id = br.get("from_station", "")
        branches_by_from.setdefault(j_id, []).append(br)

    # Trunk stations are stations in top-level `stations` not exclusively inside a branch,
    # or explicitly listed in `trunk_stations`.
    if spec.get("trunk_stations"):
        trunk_ids = [str(sid) for sid in spec["trunk_stations"] if str(sid) in station_by_id]
    else:
        trunk_ids = [s["id"] for s in stations_list if s["id"] not in branch_station_ids]

    # Ensure branch stations are also registered in station_by_id
    for br in branches:
        for bs in br.get("stations") or []:
            if isinstance(bs, dict) and bs["id"] not in station_by_id:
                station_by_id[bs["id"]] = bs

    services: List[Dict[str, Any]] = spec.get("services") or []
    if not services:
        # Fallback single Local band if user only gave stations
        line_c = (spec.get("lines") or [{}])[0].get("color", style.get("accent_color", "#0068B7"))
        services = [
            {
                "id": "local",
                "name": "Local",
                "sublabel": "",
                "color": line_c,
                "stops": {sid: "stop" for sid in trunk_ids},
            }
        ]

    svc_stops: List[Dict[str, str]] = [_normalize_stops(sv) for sv in services]
    num_svc = len(services)

    band_w = float(style.get("track_width", 11.0))
    band_pitch = float(style.get("band_pitch", max(band_w + 4.0, 15.0)))
    st_pitch = float(style.get("station_pitch", 31.0))
    badge_style = style.get("badge_style", "circle_ring")
    accent_color = style.get("accent_color", "#0068B7")

    # Compute left/right branch space needed
    max_left_branch_stations = 0
    max_right_branch_stations = 0
    for br in branches:
        cnt = len(br.get("stations") or [])
        if br.get("side", "left") == "right":
            max_right_branch_stations = max(max_right_branch_stations, cnt)
        else:
            max_left_branch_stations = max(max_left_branch_stations, cnt)

    branch_st_pitch = 34.0
    left_branch_px = (max_left_branch_stations * branch_st_pitch + 95.0) if max_left_branch_stations > 0 else 0.0
    label_col_w = 210.0
    trunk_x0 = max(255.0, left_branch_px + 145.0, label_col_w + 45.0)
    trunk_x_end = trunk_x0 + max(0, num_svc - 1) * band_pitch

    has_transfers = any(station_by_id.get(sid, {}).get("transfers") for sid in trunk_ids)
    max_transfer_w = 0.0
    for sid in trunk_ids:
        trs = station_by_id.get(sid, {}).get("transfers") or []
        if trs:
            joined = " · ".join(t["name"] if isinstance(t, dict) else str(t) for t in trs)
            max_transfer_w = max(max_transfer_w, estimate_text_width(joined, 9.2, bold=True) + 60.0)
    right_transfer_px = max(220.0, max_transfer_w) if has_transfers else 70.0
    right_branch_px = (max_right_branch_stations * branch_st_pitch + 130.0) if max_right_branch_stations > 0 else 0.0

    max_svc_hdr_h = max(
        (
            estimate_text_width(f"{sv.get('sublabel', '')}  {sv.get('name', '')}".strip(), 10.5, bold=True)
            for sv in services
        ),
        default=95.0,
    )
    title_block_h = 74.0
    header_h = title_block_h + max(105.0, max_svc_hdr_h + 26.0)

    min_title_w = estimate_text_width(title, 22.0, bold=True) + 90.0
    canvas_w = max(min_title_w, trunk_x_end + max(right_transfer_px, right_branch_px) + 45.0)

    trunk_index = {sid: idx for idx, sid in enumerate(trunk_ids)}

    # Assign Y positions for trunk stations, inserting vertical clearance above merging branches
    # and below diverging / stub branches
    trunk_y: Dict[str, float] = {}
    branch_Turn_Info: Dict[str, Dict[str, Any]] = {}
    curr_y = header_h
    for idx, sid in enumerate(trunk_ids):
        j_branches = branches_by_from.get(sid, [])
        merge_branches: List[Tuple[Dict[str, Any], List[str], List[int], int]] = []
        diverge_branches: List[Tuple[Dict[str, Any], List[str], List[int], int]] = []

        for br in j_branches:
            b_sids = [bs["id"] if isinstance(bs, dict) else str(bs) for bs in (br.get("stations") or [])]
            diverging = [
                si for si, stops in enumerate(svc_stops) if any(bsid in stops for bsid in b_sids)
            ]
            max_b_chars = max(
                (
                    len(station_by_id.get(bsid, {}).get("name", bsid))
                    + (
                        len(station_by_id.get(bsid, {}).get("name_secondary", "")) + 3
                        if station_by_id.get(bsid, {}).get("name_secondary")
                        else 0
                    )
                    for bsid in b_sids
                ),
                default=4,
            )
            flow = br.get("flow", "auto")
            if flow == "merge":
                is_merge = bool(diverging)
            elif flow == "diverge":
                is_merge = False
            else:
                # Auto-detect merge: every branch service starts at or after j_sid and continues down trunk
                is_merge = bool(diverging) and all(
                    (min((trunk_index[s] for s in svc_stops[si] if s in trunk_index), default=idx) >= idx)
                    and (max((trunk_index[s] for s in svc_stops[si] if s in trunk_index), default=idx) > idx)
                    for si in diverging
                )
            if is_merge:
                merge_branches.append((br, b_sids, diverging, max_b_chars))
            else:
                diverge_branches.append((br, b_sids, diverging, max_b_chars))

        # Place merging branches ABOVE this junction station
        for br, b_sids, diverging, max_b_chars in merge_branches:
            b_id = br.get("id", f"branch_{sid}")
            label_block_h = max(92.0, max_b_chars * 8.2 + 44.0)
            inner_bx = trunk_x0 + diverging[0] * band_pitch
            outer_bx = trunk_x0 + diverging[-1] * band_pitch
            r_base = 18.0
            r_max = r_base + (outer_bx - inner_bx)
            y_top_lane = curr_y + label_block_h + 14.0
            y_curve_end = y_top_lane + r_max
            branch_Turn_Info[b_id] = {
                "type": "curved_merge",
                "diverging": diverging,
                "station_ids": b_sids,
                "y_first_lane": y_top_lane,
                "y_curve_end": y_curve_end,
            }
            curr_y = y_curve_end + 22.0

        trunk_y[sid] = curr_y

        # Place diverging & stub branches BELOW this junction station
        extra_gap = 0.0
        for br, b_sids, diverging, max_b_chars in diverge_branches:
            b_id = br.get("id", f"branch_{sid}")
            if diverging:
                label_block_h = max(92.0, max_b_chars * 8.2 + 44.0)
                curves_h = len(diverging) * band_pitch + 44.0
                branch_Turn_Info[b_id] = {
                    "type": "curved",
                    "diverging": diverging,
                    "station_ids": b_sids,
                    "y_labels_top": curr_y + 20.0,
                    "y_first_lane": curr_y + label_block_h + 18.0,
                }
                extra_gap += label_block_h + curves_h + 30.0
            else:
                stub_label_h = max(78.0, max_b_chars * 8.2 + 34.0)
                branch_Turn_Info[b_id] = {
                    "type": "stub",
                    "diverging": [],
                    "station_ids": b_sids,
                    "y_bar": curr_y + 40.0,
                }
                extra_gap += stub_label_h + 62.0
        curr_y += st_pitch + extra_gap

    has_conditional = any("conditional" in st.values() for st in svc_stops)
    footer_h = 75.0 if has_conditional else 45.0
    canvas_h = curr_y + footer_h

    canvas = SvgCanvas(canvas_w, canvas_h, style, title=title)

    # 1. Title & Header Block (top-left)
    tx, ty = 28.0, 40.0
    line_symbol = meta.get("symbol", "")
    if line_symbol:
        draw_line_symbol_badge(canvas, tx + 11, ty - 7, line_symbol, accent_color, "jr_square", scale=1.25, layer="legend")
        tx += 30.0
    canvas.add(
        "legend",
        f'<text x="{fmt(tx)}" y="{fmt(ty)}" font-size="22" font-weight="800" '
        f'fill="{esc(style.get("text_primary", "#111827"))}">{esc(title)}</text>',
    )
    if subtitle:
        canvas.add(
            "legend",
            f'<text x="{fmt(tx)}" y="{fmt(ty + 22)}" font-size="13" font-weight="600" '
            f'fill="{esc(style.get("text_secondary", "#4B5563"))}">{esc(subtitle)}</text>',
        )

    # 2. Service Column Headers (rotated/vertical above trunk bands)
    header_bottom_y = header_h - 22.0
    for si, sv in enumerate(services):
        bx = trunk_x0 + si * band_pitch
        scolor = sv.get("color", accent_color)
        sname = sv.get("name", sv.get("id", ""))
        ssub = sv.get("sublabel", "")
        label_txt = f"{ssub}  {sname}".strip() if ssub else sname
        canvas.add(
            "legend",
            f'<g data-service-id="{esc(sv.get("id", ""))}">'
            f'<text x="{fmt(bx + 3.5)}" y="{fmt(header_bottom_y - 4)}" '
            f'transform="rotate(-90 {fmt(bx + 3.5)} {fmt(header_bottom_y - 4)})" '
            f'text-anchor="start" font-size="10.5" font-weight="700" fill="{esc(scolor)}">{esc(label_txt)}</text>'
            f"</g>",
        )

    # 3. Draw Vertical Trunk Bands & Merging / Diverging Curved Branches
    branch_x_coords: Dict[str, Dict[str, float]] = {}
    for br in branches:
        b_id = br.get("id", f"branch_{br.get('from_station', '')}")
        b_sids = [bs["id"] if isinstance(bs, dict) else str(bs) for bs in (br.get("stations") or [])]
        side = br.get("side", "left")
        coords: Dict[str, float] = {}
        if side == "left":
            start_x = trunk_x0 - 46.0
            for bi, bsid in enumerate(b_sids):
                coords[bsid] = start_x - bi * branch_st_pitch
        else:
            start_x = trunk_x_end + 46.0
            for bi, bsid in enumerate(b_sids):
                coords[bsid] = start_x + bi * branch_st_pitch
        branch_x_coords[b_id] = coords

    for si, sv in enumerate(services):
        sv_id = sv.get("id", f"svc_{si}")
        scolor = sv.get("color", accent_color)
        stops = svc_stops[si]
        bx = trunk_x0 + si * band_pitch

        stopped_trunk_indices = [trunk_index[sid] for sid in stops if sid in trunk_index]
        if not stopped_trunk_indices:
            continue
        first_ti = min(stopped_trunk_indices)
        last_ti = max(stopped_trunk_indices)
        y_start = trunk_y[trunk_ids[first_ti]] - 8.0
        y_end = trunk_y[trunk_ids[last_ti]] + 8.0

        # Check if this service merges from or diverges onto a curved branch
        for br in branches:
            b_id = br.get("id", f"branch_{br.get('from_station', '')}")
            tinfo = branch_Turn_Info.get(b_id)
            if not tinfo or tinfo["type"] not in ("curved", "curved_merge") or si not in tinfo["diverging"]:
                continue
            j_sid = br.get("from_station", "")
            j_ti = trunk_index.get(j_sid, -1)
            div_list: List[int] = tinfo["diverging"]
            side = br.get("side", "left")
            b_coords = branch_x_coords[b_id]
            stopped_bsids = [bsid for bsid in tinfo["station_ids"] if bsid in stops]
            if not stopped_bsids:
                continue

            if tinfo["type"] == "curved_merge":
                r_base = 18.0
                y_curve_end = tinfo["y_curve_end"]
                if side == "left":
                    inner_bx = trunk_x0 + div_list[0] * band_pitch
                    r_arc = r_base + (bx - inner_bx)
                    lane_y = y_curve_end - r_arc
                    start_x = min(b_coords[bsid] for bsid in stopped_bsids) - 10.0
                    arc_start_x = bx - r_arc
                    path_d = (
                        f"M {fmt(start_x)} {fmt(lane_y)} "
                        f"L {fmt(arc_start_x)} {fmt(lane_y)} "
                        f"A {fmt(r_arc)} {fmt(r_arc)} 0 0 1 {fmt(bx)} {fmt(y_curve_end)} "
                        f"L {fmt(bx)} {fmt(trunk_y[j_sid])}"
                    )
                else:
                    rev_list = list(reversed(div_list))
                    inner_bx = trunk_x0 + rev_list[0] * band_pitch
                    r_arc = r_base + (inner_bx - bx)
                    lane_y = y_curve_end - r_arc
                    start_x = max(b_coords[bsid] for bsid in stopped_bsids) + 10.0
                    arc_start_x = bx + r_arc
                    path_d = (
                        f"M {fmt(start_x)} {fmt(lane_y)} "
                        f"L {fmt(arc_start_x)} {fmt(lane_y)} "
                        f"A {fmt(r_arc)} {fmt(r_arc)} 0 0 0 {fmt(bx)} {fmt(y_curve_end)} "
                        f"L {fmt(bx)} {fmt(trunk_y[j_sid])}"
                    )
                if first_ti >= j_ti:
                    y_start = trunk_y[j_sid]
            else:
                if side == "left":
                    rank = div_list.index(si)
                    lane_y = tinfo["y_first_lane"] + rank * band_pitch
                    r_base = 18.0
                    inner_bx = trunk_x0 + div_list[0] * band_pitch
                    r_arc = r_base + (bx - inner_bx)
                    y_turn_start = lane_y - r_arc
                    end_x = min(b_coords[bsid] for bsid in stopped_bsids) - 10.0
                    arc_end_x = bx - r_arc
                    path_d = (
                        f"M {fmt(bx)} {fmt(min(trunk_y[j_sid], y_turn_start))} "
                        f"L {fmt(bx)} {fmt(y_turn_start)} "
                        f"A {fmt(r_arc)} {fmt(r_arc)} 0 0 1 {fmt(arc_end_x)} {fmt(lane_y)} "
                        f"L {fmt(end_x)} {fmt(lane_y)}"
                    )
                else:
                    rev_list = list(reversed(div_list))
                    rank = rev_list.index(si)
                    lane_y = tinfo["y_first_lane"] + rank * band_pitch
                    r_base = 18.0
                    inner_bx = trunk_x0 + rev_list[0] * band_pitch
                    r_arc = r_base + (inner_bx - bx)
                    y_turn_start = lane_y - r_arc
                    end_x = max(b_coords[bsid] for bsid in stopped_bsids) + 10.0
                    arc_end_x = bx + r_arc
                    path_d = (
                        f"M {fmt(bx)} {fmt(min(trunk_y[j_sid], y_turn_start))} "
                        f"L {fmt(bx)} {fmt(y_turn_start)} "
                        f"A {fmt(r_arc)} {fmt(r_arc)} 0 0 0 {fmt(arc_end_x)} {fmt(lane_y)} "
                        f"L {fmt(end_x)} {fmt(lane_y)}"
                    )
                if last_ti <= j_ti:
                    y_end = trunk_y[j_sid]

            canvas.add(
                "tracks",
                f'<path class="service-band" data-service-id="{esc(sv_id)}" d="{path_d}" '
                f'fill="none" stroke="{esc(scolor)}" stroke-width="{fmt(band_w)}" stroke-linecap="round"/>',
            )
            for bsid in tinfo["station_ids"]:
                stype = stops.get(bsid)
                if stype:
                    _draw_corridor_stop_dot(canvas, b_coords[bsid], lane_y, stype, scolor, band_w, bsid, sv_id)

        # Draw main vertical trunk band
        canvas.add(
            "tracks",
            f'<line class="service-band" data-service-id="{esc(sv_id)}" '
            f'x1="{fmt(bx)}" y1="{fmt(y_start)}" x2="{fmt(bx)}" y2="{fmt(y_end)}" '
            f'stroke="{esc(scolor)}" stroke-width="{fmt(band_w)}" stroke-linecap="round"/>',
        )

        # Draw stop dots along the trunk band
        for sid in trunk_ids:
            stype = stops.get(sid)
            if stype:
                _draw_corridor_stop_dot(canvas, bx, trunk_y[sid], stype, scolor, band_w, sid, sv_id)

    # 4. Special segments (e.g. Cable Car hatched overlay between two trunk stations)
    for seg in spec.get("special_segments") or []:
        f_sid, t_sid = seg.get("from", ""), seg.get("to", "")
        if f_sid in trunk_y and t_sid in trunk_y:
            y1 = min(trunk_y[f_sid], trunk_y[t_sid]) + 9.0
            y2 = max(trunk_y[f_sid], trunk_y[t_sid]) - 9.0
            if y2 > y1:
                canvas.add(
                    "tracks",
                    f'<rect x="{fmt(trunk_x0 - band_w * 0.6)}" y="{fmt(y1)}" '
                    f'width="{fmt(trunk_x_end - trunk_x0 + band_w * 1.2)}" height="{fmt(y2 - y1)}" '
                    f'fill="url(#hatch-cable)" opacity="0.92"/>',
                )
                slabel = seg.get("label", "")
                if slabel:
                    canvas.add(
                        "labels",
                        f'<text x="{fmt(trunk_x_end + 14)}" y="{fmt(0.5 * (y1 + y2) + 4)}" '
                        f'font-size="10.5" font-weight="700" fill="#111827">{esc(slabel)}</text>',
                    )

    # 5. Draw Stub Branches & Branch Station Labels/Badges
    for br in branches:
        b_id = br.get("id", f"branch_{br.get('from_station', '')}")
        tinfo = branch_Turn_Info.get(b_id)
        if not tinfo:
            continue
        j_sid = br.get("from_station", "")
        if j_sid not in trunk_y:
            continue
        side = br.get("side", "left")
        b_color = br.get("color", "#6B7280")
        b_name = br.get("name", "")
        b_coords = branch_x_coords[b_id]
        b_sids = tinfo["station_ids"]
        if not b_sids:
            continue

        if tinfo["type"] == "stub":
            y_bar = tinfo["y_bar"]
            if side == "left":
                end_x = min(b_coords.values()) - 10.0
                path_d = (
                    f"M {fmt(trunk_x0)} {fmt(trunk_y[j_sid])} "
                    f"L {fmt(trunk_x0)} {fmt(y_bar - 10)} "
                    f"A 10 10 0 0 1 {fmt(trunk_x0 - 10)} {fmt(y_bar)} "
                    f"L {fmt(end_x)} {fmt(y_bar)}"
                )
                label_x = end_x
                anchor = "start"
            else:
                end_x = max(b_coords.values()) + 10.0
                path_d = (
                    f"M {fmt(trunk_x_end)} {fmt(trunk_y[j_sid])} "
                    f"L {fmt(trunk_x_end)} {fmt(y_bar - 10)} "
                    f"A 10 10 0 0 0 {fmt(trunk_x_end + 10)} {fmt(y_bar)} "
                    f"L {fmt(end_x)} {fmt(y_bar)}"
                )
                label_x = end_x
                anchor = "end"

            canvas.add(
                "tracks",
                f'<path d="{path_d}" fill="none" stroke="{esc(b_color)}" stroke-width="{fmt(band_w * 0.9)}" '
                f'stroke-linecap="round"/>',
            )
            if b_name:
                canvas.add(
                    "labels",
                    f'<text x="{fmt(label_x)}" y="{fmt(y_bar - 9)}" text-anchor="{anchor}" '
                    f'font-size="9.2" font-weight="800" fill="{esc(b_color)}">{esc(b_name)}</text>',
                )
            for bsid in b_sids:
                bx_s = b_coords[bsid]
                st_obj = station_by_id.get(bsid, {"id": bsid, "name": bsid})
                canvas.add("stations", f'<circle cx="{fmt(bx_s)}" cy="{fmt(y_bar)}" r="2.8" fill="#FFFFFF"/>')
                code = st_obj.get("code", "")
                badge_y = y_bar + 19.0
                if code:
                    draw_station_badge(canvas, bx_s, badge_y, code, b_color, badge_style, scale=0.88, station_id=bsid)
                    text_y = badge_y + 16.0
                else:
                    text_y = y_bar + 14.0
                _draw_vertical_branch_station_name(canvas, bx_s, text_y, st_obj, style, grow_down=True)
        else:
            # Curved through-running branch: place badge + vertical label ABOVE the curved lanes,
            # and branch line title cleanly below the lowest curved lane!
            badge_y = tinfo["y_first_lane"] - 20.0
            if b_name:
                last_lane_y = (
                    (tinfo["y_curve_end"] - 18.0)
                    if tinfo["type"] == "curved_merge"
                    else (tinfo["y_first_lane"] + max(0, len(tinfo["diverging"]) - 1) * band_pitch)
                )
                bx_title = max(b_coords.values()) + 8.0 if side == "left" else min(b_coords.values()) - 8.0
                t_anchor = "end" if side == "left" else "start"
                canvas.add(
                    "labels",
                    f'<text x="{fmt(bx_title)}" y="{fmt(last_lane_y + 18.0)}" text-anchor="{t_anchor}" '
                    f'font-size="10" font-weight="800" fill="{esc(b_color)}">{esc(b_name)}</text>',
                )
            for bsid in b_sids:
                bx_s = b_coords[bsid]
                st_obj = station_by_id.get(bsid, {"id": bsid, "name": bsid})
                code = st_obj.get("code", "")
                if code:
                    draw_station_badge(canvas, bx_s, badge_y, code, b_color, badge_style, scale=0.88, station_id=bsid)
                    text_y = badge_y - 15.0
                else:
                    text_y = badge_y - 4.0
                _draw_vertical_branch_station_name(canvas, bx_s, text_y, st_obj, style, grow_down=False)

    # 6. Trunk Station Badges, Bilingual Names & Right-Side Transfer Callouts
    for sid in trunk_ids:
        st_obj = station_by_id.get(sid, {"id": sid, "name": sid})
        sy = trunk_y[sid]
        code = st_obj.get("code", "")
        bcolor = st_obj.get("badge_color", accent_color)
        badge_x = trunk_x0 - 22.0
        if code:
            bw, _ = draw_station_badge(canvas, badge_x, sy, code, bcolor, badge_style, scale=0.95, station_id=sid)
            name_x = badge_x - bw - 7.0
        else:
            name_x = trunk_x0 - 14.0

        primary = st_obj.get("name", sid)
        secondary = st_obj.get("name_secondary") or st_obj.get("name_ja") or st_obj.get("name_en") or ""
        if secondary and secondary != primary:
            canvas.add(
                "labels",
                f'<text class="station-node halo" data-station-id="{esc(sid)}" x="{fmt(name_x)}" y="{fmt(sy - 1.5)}" '
                f'text-anchor="end" font-size="11.5" font-weight="800" '
                f'fill="{esc(style.get("text_primary", "#111827"))}">{esc(primary)}</text>'
                f'<text class="station-node halo" data-station-id="{esc(sid)}" x="{fmt(name_x)}" y="{fmt(sy + 9.5)}" '
                f'text-anchor="end" font-size="8.8" font-weight="600" '
                f'fill="{esc(style.get("text_secondary", "#4B5563"))}">{esc(secondary)}</text>',
            )
        else:
            canvas.add(
                "labels",
                f'<text class="station-node halo" data-station-id="{esc(sid)}" x="{fmt(name_x)}" y="{fmt(sy + 4.0)}" '
                f'text-anchor="end" font-size="11.5" font-weight="700" '
                f'fill="{esc(style.get("text_primary", "#111827"))}">{esc(primary)}</text>',
            )

        # Transfers on right side
        transfers = st_obj.get("transfers") or []
        if transfers:
            line_x1 = trunk_x_end + band_w * 0.75
            line_x2 = trunk_x_end + 34.0
            t_color = style.get("transfer_line_color", "#9CA3AF")
            canvas.add(
                "callouts",
                f'<line x1="{fmt(line_x1)}" y1="{fmt(sy)}" x2="{fmt(line_x2)}" y2="{fmt(sy)}" '
                f'stroke="{esc(t_color)}" stroke-width="1.0"/>',
            )
            t_names = [t["name"] if isinstance(t, dict) else str(t) for t in transfers]
            joined = " · ".join(t_names)
            canvas.add(
                "callouts",
                f'<text x="{fmt(line_x2 + 6.0)}" y="{fmt(sy + 3.5)}" font-size="9.2" font-weight="600" '
                f'fill="{esc(style.get("text_secondary", "#4B5563"))}">{esc(joined)}</text>',
            )

    # 7. Conditional Stop Legend Box (if any hollow circle exists)
    if has_conditional:
        lx, ly = 28.0, canvas_h - 52.0
        cond_note = meta.get("conditional_note", "Hollow circle (○): Limited / peak / variant trains only")
        box_w = min(canvas_w - 56.0, estimate_text_width(cond_note, 9.5, bold=True) + 46.0)
        canvas.add(
            "legend",
            f'<rect x="{fmt(lx)}" y="{fmt(ly)}" width="{fmt(box_w)}" height="28" rx="5" '
            f'fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.1"/>'
            f'<circle cx="{fmt(lx + 15)}" cy="{fmt(ly + 14)}" r="4.2" fill="#FFFFFF" '
            f'stroke="{esc(accent_color)}" stroke-width="2.0"/>'
            f'<text x="{fmt(lx + 27)}" y="{fmt(ly + 17.5)}" font-size="9.5" font-weight="600" '
            f'fill="#334155">{esc(cond_note)}</text>',
        )

    return canvas


def _draw_corridor_stop_dot(
    canvas: SvgCanvas,
    cx: float,
    cy: float,
    stop_type: str,
    band_color: str,
    band_w: float,
    station_id: str,
    service_id: str,
) -> None:
    r = max(2.8, band_w * 0.29)
    attrs = f'class="station-node" data-station-id="{esc(station_id)}" data-service-id="{esc(service_id)}"'
    if stop_type == "conditional":
        canvas.add(
            "stations",
            f'<circle {attrs} cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(r + 0.5)}" '
            f'fill="{esc(band_color)}" stroke="#FFFFFF" stroke-width="1.7"/>',
        )
    else:
        canvas.add("stations", f'<circle {attrs} cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(r)}" fill="#FFFFFF"/>')


def _draw_vertical_branch_station_name(
    canvas: SvgCanvas,
    cx: float,
    anchor_y: float,
    st_obj: Dict[str, Any],
    style: Dict[str, Any],
    grow_down: bool,
) -> None:
    sid = st_obj.get("id", "")
    primary = st_obj.get("name", sid)
    secondary = st_obj.get("name_secondary") or ""
    fill_p = style.get("text_primary", "#111827")
    fill_s = style.get("text_secondary", "#4B5563")

    if is_cjk_only(primary) and len(primary) <= 7:
        chars = list(primary)
        step = 10.5
        for ci, ch in enumerate(chars):
            cy = (anchor_y + 9.0 + ci * step) if grow_down else (anchor_y - (len(chars) - 1 - ci) * step)
            canvas.add(
                "labels",
                f'<text class="station-node" data-station-id="{esc(sid)}" x="{fmt(cx + (4.0 if secondary else 0.0))}" '
                f'y="{fmt(cy)}" text-anchor="middle" font-size="9.6" font-weight="800" fill="{esc(fill_p)}">{esc(ch)}</text>',
            )
        if secondary:
            rot_y = anchor_y + 4.0 if grow_down else anchor_y - 2.0
            t_anchor = "end" if grow_down else "start"
            canvas.add(
                "labels",
                f'<text class="station-node" data-station-id="{esc(sid)}" x="{fmt(cx - 5.0)}" y="{fmt(rot_y)}" '
                f'transform="rotate(-90 {fmt(cx - 5.0)} {fmt(rot_y)})" text-anchor="{t_anchor}" '
                f'font-size="8.0" font-weight="600" fill="{esc(fill_s)}">{esc(secondary)}</text>',
            )
    else:
        label = f"{primary} ({secondary})" if secondary else primary
        t_anchor = "end" if grow_down else "start"
        canvas.add(
            "labels",
            f'<text class="station-node" data-station-id="{esc(sid)}" x="{fmt(cx + 3.0)}" y="{fmt(anchor_y)}" '
            f'transform="rotate(-90 {fmt(cx + 3.0)} {fmt(anchor_y)})" text-anchor="{t_anchor}" '
            f'font-size="9.0" font-weight="700" fill="{esc(fill_p)}">{esc(label)}</text>',
        )


# ============================================================================
# 2. HORIZONTAL SPLIT-PILLAR STRIP (Hankyu Style)
# ============================================================================


def render_horizontal_strip(spec: Dict[str, Any], style: Dict[str, Any]) -> SvgCanvas:
    meta = spec.get("meta") or {}
    title = meta.get("title", "Stopping Pattern Route Map")
    subtitle = meta.get("subtitle", "")

    stations_list: List[Dict[str, Any]] = spec.get("stations") or []
    station_by_id: Dict[str, Dict[str, Any]] = {s["id"]: s for s in stations_list}
    branches: List[Dict[str, Any]] = spec.get("branches") or []
    branch_sids: Set[str] = set()
    for br in branches:
        for bs in br.get("stations") or []:
            if isinstance(bs, dict):
                station_by_id.setdefault(bs["id"], bs)
                branch_sids.add(bs["id"])
            else:
                branch_sids.add(str(bs))

    if spec.get("trunk_stations"):
        trunk_ids = [str(sid) for sid in spec["trunk_stations"] if str(sid) in station_by_id]
    else:
        trunk_ids = [s["id"] for s in stations_list if s["id"] not in branch_sids]

    services: List[Dict[str, Any]] = spec.get("services") or []
    if not services:
        services = [
            {
                "id": "local",
                "name": "Local",
                "sublabel": "普通",
                "color": "#18181B",
                "pattern": "solid",
                "stops": {sid: "stop" for sid in trunk_ids},
            }
        ]
    svc_stops = [_normalize_stops(sv) for sv in services]
    num_svc = len(services)

    bar_h = float(style.get("bar_height", 11.0))
    bar_pitch = float(style.get("bar_pitch", 15.5))
    st_pitch = float(style.get("station_pitch", 46.0))
    pillar_w = float(style.get("pillar_width", 31.0))
    marker_style = str(style.get("marker_style", "split_pillar")).lower()

    if marker_style == "dot_matrix":
        return _render_horizontal_dot_matrix(
            spec=spec,
            style=style,
            title=title,
            subtitle=subtitle,
            trunk_ids=trunk_ids,
            station_by_id=station_by_id,
            services=services,
            svc_stops=svc_stops,
            branches=branches,
            bar_h=bar_h,
            bar_pitch=bar_pitch,
            st_pitch=st_pitch,
        )

    top_branches = [b for b in branches if b.get("side", "top") == "top"]
    bot_branches = [b for b in branches if b.get("side", "top") == "bottom"]

    top_space = 185.0 if top_branches else 88.0
    bot_space = 185.0 if bot_branches else 95.0

    max_svc_label_w = max(
        (
            estimate_text_width(
                f"{sv.get('sublabel', '')} {sv.get('name', '')}".strip(), 11.0, bold=True
            )
            for sv in services
        ),
        default=90.0,
    )
    left_margin = max(145.0, max_svc_label_w + 42.0)
    right_margin = 90.0

    trunk_y0 = top_space + 18.0
    trunk_bars_h = max(1, num_svc - 1) * bar_pitch + bar_h
    pillar_footer_h = 26.0  # extra height below bottom service bar for station name + code

    # Compute minimum text height needed below bottom service bar so names fit comfortably
    extra_name_h = 68.0
    canvas_w = left_margin + max(1, len(trunk_ids)) * st_pitch + right_margin
    canvas_h = trunk_y0 + trunk_bars_h + extra_name_h + pillar_footer_h + bot_space

    canvas = SvgCanvas(canvas_w, canvas_h, style, title=title)

    # Title banner top-left
    canvas.add(
        "legend",
        f'<text x="24" y="32" font-size="19" font-weight="800" '
        f'fill="{esc(style.get("text_primary", "#111827"))}">{esc(title)}</text>',
    )
    if subtitle:
        canvas.add(
            "legend",
            f'<text x="24" y="50" font-size="11.5" font-weight="600" '
            f'fill="{esc(style.get("text_secondary", "#4B5563"))}">{esc(subtitle)}</text>',
        )

    trunk_x: Dict[str, float] = {
        sid: left_margin + idx * st_pitch + pillar_w * 0.5 for idx, sid in enumerate(trunk_ids)
    }
    trunk_index = {sid: idx for idx, sid in enumerate(trunk_ids)}

    # 1. Draw Horizontal Service Bars
    for si, sv in enumerate(services):
        sv_id = sv.get("id", f"svc_{si}")
        scolor = sv.get("color", "#18181B")
        pattern = sv.get("pattern", "solid")
        stops = svc_stops[si]
        stopped_idxs = [trunk_index[sid] for sid in stops if sid in trunk_index]
        if not stopped_idxs:
            continue
        x_first = trunk_x[trunk_ids[min(stopped_idxs)]] - pillar_w * 0.5 - 14.0
        x_last = trunk_x[trunk_ids[max(stopped_idxs)]] + pillar_w * 0.5 + 14.0
        by = trunk_y0 + si * bar_pitch

        _draw_service_bar(canvas, x_first, by, x_last - x_first, bar_h, scolor, pattern, sv_id)

        # Service label at left of bar
        sname = sv.get("name", "")
        ssub = sv.get("sublabel", "")
        full_lbl = f"{ssub} {sname}".strip() if ssub else sname
        lbl_x = (left_margin - 18.0)
        canvas.add(
            "labels",
            f'<text data-service-id="{esc(sv_id)}" x="{fmt(lbl_x)}" y="{fmt(by + bar_h * 0.78)}" '
            f'text-anchor="end" font-size="11" font-weight="800" fill="{esc(scolor)}">{esc(full_lbl)}</text>',
        )

    # 2. Draw Split-Pillar Station Boxes on Trunk
    bottom_body_end = trunk_y0 + trunk_bars_h + extra_name_h + pillar_footer_h
    for sid in trunk_ids:
        st_obj = station_by_id.get(sid, {"id": sid, "name": sid})
        cx = trunk_x[sid]
        stopping_rows = [si for si in range(num_svc) if sid in svc_stops[si]]
        _draw_split_station_pillar(
            canvas=canvas,
            cx=cx,
            bar_top_y0=trunk_y0,
            bar_h=bar_h,
            bar_pitch=bar_pitch,
            num_bars=num_svc,
            stopping_rows=stopping_rows,
            bottom_body_end=bottom_body_end,
            pillar_w=pillar_w,
            st_obj=st_obj,
            style=style,
        )

    # 3. Draw Upper and Lower Branch Corridors
    for br in branches:
        _draw_horizontal_strip_branch(
            canvas=canvas,
            br=br,
            trunk_x=trunk_x,
            trunk_y0=trunk_y0,
            bottom_body_end=bottom_body_end,
            station_by_id=station_by_id,
            bar_h=bar_h,
            pillar_w=pillar_w * 0.90,
            style=style,
        )

    return canvas


def _render_horizontal_dot_matrix(
    spec: Dict[str, Any],
    style: Dict[str, Any],
    title: str,
    subtitle: str,
    trunk_ids: List[str],
    station_by_id: Dict[str, Dict[str, Any]],
    services: List[Dict[str, Any]],
    svc_stops: List[Dict[str, str]],
    branches: List[Dict[str, Any]],
    bar_h: float,
    bar_pitch: float,
    st_pitch: float,
) -> SvgCanvas:
    """Hanshin-style horizontal dot-matrix stopping strip with ● / ○ / ▶ / ◀ stop markers."""
    meta = spec.get("meta") or {}
    num_svc = len(services)
    accent_color = style.get("accent_color", "#003B82")
    text_primary = style.get("text_primary", "#111827")
    text_secondary = style.get("text_secondary", "#4B5563")
    badge_style = style.get("badge_style", "circle_ring")

    # Compute top station-header height based on longest station name
    max_name_h = 84.0
    for sid in trunk_ids:
        st = station_by_id.get(sid, {})
        nm = st.get("name", sid)
        sub = st.get("name_secondary", "")
        if is_cjk_only(nm):
            h_cjk = len(nm) * 12.2 + 12.0
            h_sub = estimate_text_width(sub, 8.2) + 8.0 if sub else 0.0
            max_name_h = max(max_name_h, h_cjk, h_sub)
        else:
            max_name_h = max(max_name_h, estimate_text_width(nm, 9.6, bold=True) * 0.78 + 18.0)

    max_svc_label_w = max(
        (
            estimate_text_width(
                f"{sv.get('sublabel', '')} {sv.get('name', '')}".strip(), 10.6, bold=True
            )
            for sv in services
        ),
        default=110.0,
    )
    left_margin = max(155.0, max_svc_label_w + 38.0)
    right_margin = 44.0

    header_top = 64.0
    badge_y = header_top + max_name_h + 18.0
    bars_y0 = badge_y + 24.0
    bars_h = max(1, num_svc - 1) * bar_pitch + bar_h
    has_transfers = any(station_by_id.get(sid, {}).get("transfers") for sid in trunk_ids)
    transfer_h = 54.0 if has_transfers else 16.0
    footer_h = 46.0

    canvas_w = left_margin + max(1, len(trunk_ids)) * st_pitch + right_margin
    canvas_h = bars_y0 + bars_h + transfer_h + footer_h

    canvas = SvgCanvas(canvas_w, canvas_h, style, title=title)

    # Top title banner
    canvas.add(
        "legend",
        f'<rect x="20" y="16" width="6" height="36" rx="2" fill="{esc(accent_color)}"/>'
        f'<text x="34" y="34" font-size="18.5" font-weight="800" fill="{esc(text_primary)}">{esc(title)}</text>',
    )
    if subtitle:
        canvas.add(
            "legend",
            f'<text x="34" y="51" font-size="10.8" font-weight="600" fill="{esc(text_secondary)}">{esc(subtitle)}</text>',
        )

    trunk_x: Dict[str, float] = {
        sid: left_margin + idx * st_pitch + st_pitch * 0.5 for idx, sid in enumerate(trunk_ids)
    }
    trunk_index = {sid: idx for idx, sid in enumerate(trunk_ids)}

    # 1. Subtle vertical station guide stems from badge down to last stopping bar
    for sid in trunk_ids:
        cx = trunk_x[sid]
        stopping_rows = [si for si in range(num_svc) if sid in svc_stops[si]]
        if not stopping_rows:
            continue
        y_end = bars_y0 + max(stopping_rows) * bar_pitch + bar_h * 0.5
        canvas.add(
            "context",
            f'<line x1="{fmt(cx)}" y1="{fmt(badge_y + 10)}" x2="{fmt(cx)}" y2="{fmt(y_end)}" '
            f'stroke="#CBD5E1" stroke-width="1.2"/>',
        )

    # 2. Horizontal colored service bars
    used_types: Set[str] = set()
    for si, sv in enumerate(services):
        sv_id = sv.get("id", f"svc_{si}")
        scolor = sv.get("color", "#003B82")
        pattern = sv.get("pattern", "solid")
        stops = svc_stops[si]
        stopped_idxs = [trunk_index[sid] for sid in stops if sid in trunk_index]
        if not stopped_idxs:
            continue
        x_first = trunk_x[trunk_ids[min(stopped_idxs)]] - 14.0
        x_last = trunk_x[trunk_ids[max(stopped_idxs)]] + 14.0
        by = bars_y0 + si * bar_pitch
        _draw_service_bar(canvas, x_first, by, x_last - x_first, bar_h, scolor, pattern, sv_id)

        # Left service label
        sname = sv.get("name", "")
        ssub = sv.get("sublabel", "")
        full_lbl = f"{ssub} {sname}".strip() if ssub else sname
        canvas.add(
            "labels",
            f'<text data-service-id="{esc(sv_id)}" x="{fmt(left_margin - 14.0)}" y="{fmt(by + bar_h * 0.80)}" '
            f'text-anchor="end" font-size="10.6" font-weight="800" fill="{esc(scolor)}">{esc(full_lbl)}</text>',
        )

        # Stop markers on this bar
        cy = by + bar_h * 0.5
        dot_r = max(3.6, bar_h * 0.40)
        for sid in trunk_ids:
            stype = stops.get(sid)
            if not stype:
                continue
            used_types.add(stype)
            cx = trunk_x[sid]
            attrs = f'class="stop-dot" data-service-id="{esc(sv_id)}" data-station-id="{esc(sid)}"'
            if stype == "conditional":
                canvas.add(
                    "stations",
                    f'<circle {attrs} cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(dot_r + 0.4)}" '
                    f'fill="{esc(scolor)}" stroke="#FFFFFF" stroke-width="1.8"/>',
                )
            elif stype in ("dir_right", "dir_left"):
                r_dir = dot_r + 1.0
                s_dir = 1.0 if stype == "dir_right" else -1.0
                canvas.add(
                    "stations",
                    f'<g {attrs}>'
                    f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(r_dir)}" fill="#FFFFFF" '
                    f'stroke="{esc(scolor)}" stroke-width="1.4"/>'
                    f'<polygon points="{fmt(cx - s_dir * 2.0)},{fmt(cy - 2.6)} '
                    f'{fmt(cx + s_dir * 2.8)},{fmt(cy)} '
                    f'{fmt(cx - s_dir * 2.0)},{fmt(cy + 2.6)}" fill="{esc(scolor)}"/>'
                    f"</g>",
                )
            else:
                canvas.add(
                    "stations",
                    f'<circle {attrs} cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(dot_r)}" fill="#FFFFFF"/>',
                )

    # 3. Station badges & vertical names above bars + optional transfer notes below
    last_transfer_x = -999.0
    transfer_row_toggle = 0
    for sid in trunk_ids:
        st_obj = station_by_id.get(sid, {"id": sid, "name": sid})
        cx = trunk_x[sid]
        code = st_obj.get("code", "")
        bcolor = st_obj.get("badge_color", accent_color)
        if code:
            draw_station_badge(
                canvas,
                cx,
                badge_y,
                code,
                bcolor,
                badge_style=badge_style,
                scale=0.88,
                layer="stations",
                station_id=sid,
            )
        _draw_vertical_branch_station_name(
            canvas,
            cx,
            badge_y - 16.0,
            st_obj,
            style,
            grow_down=False,
        )
        transfers = st_obj.get("transfers") or []
        if transfers:
            if cx - last_transfer_x < 105.0:
                transfer_row_toggle = (transfer_row_toggle + 1) % 2
            else:
                transfer_row_toggle = 0
            last_transfer_x = cx
            ty = bars_y0 + bars_h + 12.0 + transfer_row_toggle * 15.0
            t_names = [t.get("name", "") if isinstance(t, dict) else str(t) for t in transfers[:2]]
            canvas.add(
                "labels",
                f'<line x1="{fmt(cx)}" y1="{fmt(bars_y0 + bars_h + 2)}" x2="{fmt(cx)}" y2="{fmt(ty - 3)}" '
                f'stroke="#94A3B8" stroke-width="1.0"/>',
            )
            for ti, tn in enumerate(t_names):
                canvas.add(
                    "labels",
                    f'<text x="{fmt(cx)}" y="{fmt(ty + 8 + ti * 11)}" text-anchor="middle" '
                    f'font-size="7.4" font-weight="600" fill="{esc(text_secondary)}">{esc(tn)}</text>',
                )

    # 4. Compact bottom legend for marker types
    ly = canvas_h - 20.0
    canvas.add(
        "legend",
        f'<line x1="20" y1="{fmt(ly - 14)}" x2="{fmt(canvas_w - 20)}" y2="{fmt(ly - 14)}" stroke="#E2E8F0" stroke-width="1"/>',
    )
    lx = 28.0
    legend_entries = [
        ("stop", "All trains stop / 全列車停車"),
        ("conditional", meta.get("conditional_note") or "Some trains stop / 一部列車停車"),
        ("dir_right", meta.get("dir_right_note") or "Eastbound only / 上り(梅田方面)のみ停車"),
        ("dir_left", meta.get("dir_left_note") or "Westbound only / 下り(姫路方面)のみ停車"),
    ]
    for mtype, mlbl in legend_entries:
        if mtype != "stop" and mtype not in used_types:
            continue
        if mtype == "stop":
            canvas.add(
                "legend",
                f'<circle cx="{fmt(lx + 6)}" cy="{fmt(ly - 2)}" r="4.5" fill="#FFFFFF" stroke="#1E293B" stroke-width="1.6"/>',
            )
        elif mtype == "conditional":
            canvas.add(
                "legend",
                f'<circle cx="{fmt(lx + 6)}" cy="{fmt(ly - 2)}" r="4.8" fill="#E60012" stroke="#FFFFFF" stroke-width="1.6"/>'
                f'<circle cx="{fmt(lx + 6)}" cy="{fmt(ly - 2)}" r="5.6" fill="none" stroke="#E60012" stroke-width="1.0"/>',
            )
        else:
            s_dir = 1.0 if mtype == "dir_right" else -1.0
            canvas.add(
                "legend",
                f'<circle cx="{fmt(lx + 6)}" cy="{fmt(ly - 2)}" r="5.4" fill="#FFFFFF" stroke="#003B82" stroke-width="1.4"/>'
                f'<polygon points="{fmt(lx + 6 - s_dir * 2.0)},{fmt(ly - 4.6)} '
                f'{fmt(lx + 6 + s_dir * 2.8)},{fmt(ly - 2)} '
                f'{fmt(lx + 6 - s_dir * 2.0)},{fmt(ly + 0.6)}" fill="#003B82"/>',
            )
        canvas.add(
            "legend",
            f'<text x="{fmt(lx + 16)}" y="{fmt(ly + 1.5)}" font-size="8.6" font-weight="600" fill="{esc(text_secondary)}">{esc(mlbl)}</text>',
        )
        lx += estimate_text_width(mlbl, 8.6, bold=True) + 36.0

    return canvas


def _draw_service_bar(
    canvas: SvgCanvas,
    x: float,
    y: float,
    w: float,
    h: float,
    color: str,
    pattern: str,
    service_id: str,
) -> None:
    if w <= 0:
        return
    rx = h * 0.35
    attrs = f'class="service-band" data-service-id="{esc(service_id)}"'
    if pattern in ("pinstripe", "hatched"):
        pid = canvas.ensure_pinstripe_pattern(color)
        canvas.add(
            "tracks",
            f'<rect {attrs} x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" '
            f'rx="{fmt(rx)}" fill="url(#{pid})" stroke="{esc(color)}" stroke-width="0.8"/>',
        )
    else:
        canvas.add(
            "tracks",
            f'<rect {attrs} x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" '
            f'rx="{fmt(rx)}" fill="{esc(color)}"/>',
        )
        if pattern == "dotted_center":
            cy = y + h * 0.5
            canvas.add(
                "tracks",
                f'<line {attrs} x1="{fmt(x + 6)}" y1="{fmt(cy)}" x2="{fmt(x + w - 6)}" y2="{fmt(cy)}" '
                f'stroke="#FFFFFF" stroke-width="2.0" stroke-linecap="round" stroke-dasharray="0.5,6.5"/>',
            )
        elif pattern in ("chevron_left", "chevron_right"):
            cy = y + h * 0.5
            step = 28.0
            pos = x + 16.0
            dir_s = -1.0 if pattern == "chevron_left" else 1.0
            while pos < x + w - 12.0:
                canvas.add(
                    "tracks",
                    f'<path {attrs} d="M {fmt(pos - dir_s * 3)} {fmt(cy - 3)} L {fmt(pos + dir_s * 2)} {fmt(cy)} '
                    f'L {fmt(pos - dir_s * 3)} {fmt(cy + 3)}" fill="none" stroke="#FFFFFF" '
                    f'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>',
                )
                pos += step


def _contiguous_runs(rows: List[int]) -> List[Tuple[int, int]]:
    if not rows:
        return []
    s = sorted(set(rows))
    runs: List[Tuple[int, int]] = []
    start = prev = s[0]
    for r in s[1:]:
        if r == prev + 1:
            prev = r
        else:
            runs.append((start, prev))
            start = prev = r
    runs.append((start, prev))
    return runs


def _draw_split_station_pillar(
    canvas: SvgCanvas,
    cx: float,
    bar_top_y0: float,
    bar_h: float,
    bar_pitch: float,
    num_bars: int,
    stopping_rows: List[int],
    bottom_body_end: float,
    pillar_w: float,
    st_obj: Dict[str, Any],
    style: Dict[str, Any],
) -> None:
    sid = st_obj.get("id", "")
    muted = bool(st_obj.get("muted", False))
    stroke_c = style.get("pillar_muted_stroke", "#CBD5E1") if muted else style.get("pillar_stroke", "#52525B")
    text_c = "#64748B" if muted else style.get("text_primary", "#111827")

    runs = _contiguous_runs(stopping_rows)
    if not runs:
        return

    pad_v = 2.6
    segments_px: List[Tuple[float, float]] = []
    for idx, (r_start, r_end) in enumerate(runs):
        y_top = bar_top_y0 + r_start * bar_pitch - pad_v
        if idx == 0 and "_override_top" in st_obj:
            y_top = min(y_top, float(st_obj["_override_top"]))
        if idx == len(runs) - 1 and r_end == num_bars - 1:
            y_bot = bottom_body_end
        elif idx == len(runs) - 1:
            # Station does not stop on bottom bar: still give a clean lower tail below its lowest stop if no bars below, else keep tight
            y_bot = bar_top_y0 + r_end * bar_pitch + bar_h + pad_v
        else:
            y_bot = bar_top_y0 + r_end * bar_pitch + bar_h + pad_v
        segments_px.append((y_top, y_bot))

    # Draw white rounded-rect islands in `stations` layer (above `tracks` so stopping islands cover bars while gaps expose passing bars!)
    x_left = cx - pillar_w * 0.5
    for y_top, y_bot in segments_px:
        canvas.add(
            "stations",
            f'<rect class="station-node" data-station-id="{esc(sid)}" '
            f'x="{fmt(x_left)}" y="{fmt(y_top)}" width="{fmt(pillar_w)}" height="{fmt(y_bot - y_top)}" '
            f'rx="3.2" fill="#FFFFFF" stroke="{esc(stroke_c)}" stroke-width="1.35"/>',
        )

    # Choose tallest segment for station name; bottom-most segment for station code
    code = st_obj.get("code", "")
    bot_top, bot_end = segments_px[-1]
    code_reserved = 16.0 if code else 4.0

    # Compute available label span in each segment
    best_seg_idx = max(
        range(len(segments_px)),
        key=lambda i: (segments_px[i][1] - (code_reserved if i == len(segments_px) - 1 else 2.0)) - segments_px[i][0],
    )
    lbl_top, lbl_bot = segments_px[best_seg_idx]
    if best_seg_idx == len(segments_px) - 1:
        lbl_bot -= code_reserved

    primary = st_obj.get("name", sid)
    secondary = st_obj.get("name_secondary") or ""
    avail_h = max(14.0, lbl_bot - lbl_top - 6.0)
    mid_y = 0.5 * (lbl_top + lbl_bot)

    if is_cjk_only(primary):
        chars = list(primary)
        fs = min(13.0, max(8.5, avail_h / max(1.2, len(chars) * 1.08)))
        step = fs * 1.06
        total_h = (len(chars) - 1) * step
        start_y = mid_y - 0.5 * total_h + fs * 0.35
        x_shift = -3.8 if secondary else 0.0
        for ci, ch in enumerate(chars):
            canvas.add(
                "labels",
                f'<text class="station-node" data-station-id="{esc(sid)}" '
                f'x="{fmt(cx + x_shift)}" y="{fmt(start_y + ci * step)}" text-anchor="middle" '
                f'font-size="{fmt(fs)}" font-weight="800" fill="{esc(text_c)}">{esc(ch)}</text>',
            )
        if secondary:
            s_fs = min(7.6, max(6.2, avail_h / max(4.0, len(secondary) * 0.56)))
            canvas.add(
                "labels",
                f'<text class="station-node" data-station-id="{esc(sid)}" '
                f'x="{fmt(cx + 8.5)}" y="{fmt(mid_y)}" '
                f'transform="rotate(-90 {fmt(cx + 8.5)} {fmt(mid_y)})" '
                f'text-anchor="middle" font-size="{fmt(s_fs)}" font-weight="600" fill="#64748B">{esc(secondary)}</text>',
            )
    else:
        full_name = f"{primary}"
        fs = min(10.5, max(7.2, avail_h / max(3.5, len(full_name) * 0.58)))
        if secondary:
            canvas.add(
                "labels",
                f'<text class="station-node" data-station-id="{esc(sid)}" '
                f'x="{fmt(cx - 2.0)}" y="{fmt(mid_y)}" '
                f'transform="rotate(-90 {fmt(cx - 2.0)} {fmt(mid_y)})" '
                f'text-anchor="middle" font-size="{fmt(fs)}" font-weight="800" fill="{esc(text_c)}">{esc(primary)}</text>'
                f'<text class="station-node" data-station-id="{esc(sid)}" '
                f'x="{fmt(cx + 7.5)}" y="{fmt(mid_y)}" '
                f'transform="rotate(-90 {fmt(cx + 7.5)} {fmt(mid_y)})" '
                f'text-anchor="middle" font-size="{fmt(max(6.8, fs - 1.8))}" font-weight="600" fill="#64748B">{esc(secondary)}</text>',
            )
        else:
            canvas.add(
                "labels",
                f'<text class="station-node" data-station-id="{esc(sid)}" '
                f'x="{fmt(cx + 3.2)}" y="{fmt(mid_y)}" '
                f'transform="rotate(-90 {fmt(cx + 3.2)} {fmt(mid_y)})" '
                f'text-anchor="middle" font-size="{fmt(fs)}" font-weight="800" fill="{esc(text_c)}">{esc(primary)}</text>',
            )

    if code:
        canvas.add(
            "labels",
            f'<text class="station-node" data-station-id="{esc(sid)}" '
            f'x="{fmt(cx)}" y="{fmt(bot_end - 4.2)}" text-anchor="middle" '
            f'font-size="8.0" font-weight="800" fill="{esc(text_c)}">{esc(code)}</text>',
        )

    # Optional transfer whisker below or above pillar
    transfers = st_obj.get("transfers") or []
    if transfers:
        t_txt = " / ".join(t["name"] if isinstance(t, dict) else str(t) for t in transfers)
        wy1 = bot_end + 1.0
        wy2 = bot_end + 14.0
        canvas.add(
            "callouts",
            f'<line x1="{fmt(cx)}" y1="{fmt(wy1)}" x2="{fmt(cx)}" y2="{fmt(wy2)}" '
            f'stroke="#64748B" stroke-width="1.1"/>'
            f'<text x="{fmt(cx)}" y="{fmt(wy2 + 10.0)}" text-anchor="middle" '
            f'font-size="8.2" font-weight="700" fill="#334155">{esc(t_txt)}</text>',
        )


def _draw_horizontal_strip_branch(
    canvas: SvgCanvas,
    br: Dict[str, Any],
    trunk_x: Dict[str, float],
    trunk_y0: float,
    bottom_body_end: float,
    station_by_id: Dict[str, Dict[str, Any]],
    bar_h: float,
    pillar_w: float,
    style: Dict[str, Any],
) -> None:
    j_sid = br.get("from_station", "")
    if j_sid not in trunk_x:
        return
    b_stations = br.get("stations") or []
    if not b_stations:
        return

    jx = trunk_x[j_sid]
    side = br.get("side", "top")
    direction = 1.0 if br.get("direction", "right") == "right" else -1.0
    b_color = br.get("color", "#18181B")
    b_name = br.get("name", "")
    b_pitch = 38.0
    box_h = 84.0

    if side == "top":
        bar_y = trunk_y0 - 66.0
        p_top = bar_y - 44.0
        p_bot = p_top + box_h
        conn_start_y = trunk_y0 - 2.0
    else:
        bar_y = bottom_body_end + 66.0
        p_top = bar_y - 18.0
        p_bot = p_top + box_h
        conn_start_y = bottom_body_end + 2.0

    first_bx = jx + direction * 34.0
    last_bx = first_bx + direction * (len(b_stations) - 1) * b_pitch
    end_bar_x = last_bx + direction * (pillar_w * 0.5 + 10.0)

    # Stepped diagonal connector from junction pillar to branch bar
    canvas.add(
        "tracks",
        f'<path d="M {fmt(jx)} {fmt(conn_start_y)} L {fmt(first_bx - direction * 10)} {fmt(bar_y + bar_h * 0.5)} '
        f'L {fmt(end_bar_x)} {fmt(bar_y + bar_h * 0.5)}" fill="none" stroke="{esc(b_color)}" '
        f'stroke-width="{fmt(bar_h * 0.85)}" stroke-linejoin="round" stroke-linecap="round"/>',
    )
    if b_name:
        mid_bx = 0.5 * (first_bx + last_bx)
        title_y = (p_top - 8.0) if side == "top" else (p_bot + 14.0)
        canvas.add(
            "labels",
            f'<text x="{fmt(mid_bx)}" y="{fmt(title_y)}" text-anchor="middle" '
            f'font-size="10.5" font-weight="800" fill="{esc(b_color)}">« {esc(b_name)} »</text>',
        )

    for bi, bs in enumerate(b_stations):
        st_obj = bs if isinstance(bs, dict) else station_by_id.get(str(bs), {"id": str(bs), "name": str(bs)})
        bx = first_bx + direction * bi * b_pitch
        _draw_split_station_pillar(
            canvas=canvas,
            cx=bx,
            bar_top_y0=bar_y,
            bar_h=bar_h,
            bar_pitch=bar_h + 4.0,
            num_bars=1,
            stopping_rows=[0],
            bottom_body_end=p_bot,
            pillar_w=pillar_w,
            st_obj={**st_obj, "_override_top": p_top},
            style=style,
        )


# ============================================================================
# 3. SINGLE-LINE IN-CAR LCD / OVER-DOOR STRIP (Tokyo Metro / JR East / Toei)
# ============================================================================


def render_in_car_lcd(spec: Dict[str, Any], style: Dict[str, Any]) -> SvgCanvas:
    meta = spec.get("meta") or {}
    title = meta.get("title", "Line Route Map")
    subtitle = meta.get("subtitle", "")
    line_obj = (spec.get("lines") or [{}])[0]
    line_color = line_obj.get("color", style.get("accent_color", "#009BBF"))
    line_symbol = line_obj.get("symbol") or meta.get("symbol") or ""
    badge_style = style.get("badge_style", "circle_ring")

    stations: List[Dict[str, Any]] = spec.get("stations") or []
    services: List[Dict[str, Any]] = spec.get("services") or []
    svc_stops = [_normalize_stops(sv) for sv in services]

    st_pitch = float(style.get("station_pitch", 66.0))
    left_pad = 135.0 if services else 70.0
    right_pad = 75.0
    n_st = max(1, len(stations))

    header_h = 64.0
    names_h = 112.0
    svc_matrix_h = (len(services) * 18.0 + 16.0) if services else 0.0
    ribbon_y = header_h + names_h + svc_matrix_h + 22.0

    max_transfers = max((len(s.get("transfers") or []) for s in stations), default=0)
    transfers_h = max(55.0, max_transfers * 22.0 + 38.0)

    canvas_w = left_pad + max(0, n_st - 1) * st_pitch + right_pad
    canvas_h = ribbon_y + transfers_h + 24.0

    canvas = SvgCanvas(canvas_w, canvas_h, style, title=title)

    # Sleek top LCD header bar
    hdr_bg = style.get("header_bg", "#0F172A")
    canvas.add("backdrop", f'<rect x="0" y="0" width="{fmt(canvas_w)}" height="{fmt(header_h)}" fill="{esc(hdr_bg)}"/>')
    canvas.add("backdrop", f'<rect x="0" y="{fmt(header_h - 5)}" width="{fmt(canvas_w)}" height="5" fill="{esc(line_color)}"/>')

    hx = 24.0
    if line_symbol:
        w_b = draw_line_symbol_badge(canvas, hx + 12, header_h * 0.46, line_symbol, line_color, badge_style, scale=1.35, layer="legend")
        hx += w_b + 12.0
    canvas.add(
        "legend",
        f'<text x="{fmt(hx)}" y="29" font-size="18.5" font-weight="800" fill="#FFFFFF">{esc(title)}</text>',
    )
    if subtitle:
        canvas.add(
            "legend",
            f'<text x="{fmt(hx)}" y="47" font-size="11" font-weight="500" fill="#CBD5E1">{esc(subtitle)}</text>',
        )

    st_x = [left_pad + i * st_pitch for i in range(n_st)]

    # Optional Rapid/Express service bars above main ribbon
    for si, sv in enumerate(services):
        sv_id = sv.get("id", f"svc_{si}")
        scolor = sv.get("color", line_color)
        stops = svc_stops[si]
        by = header_h + names_h + 8.0 + si * 18.0
        s_indices = [i for i, s in enumerate(stations) if s["id"] in stops]
        if not s_indices:
            continue
        x1, x2 = st_x[min(s_indices)], st_x[max(s_indices)]
        canvas.add(
            "tracks",
            f'<line class="service-band" data-service-id="{esc(sv_id)}" '
            f'x1="{fmt(x1)}" y1="{fmt(by)}" x2="{fmt(x2)}" y2="{fmt(by)}" '
            f'stroke="{esc(scolor)}" stroke-width="7.5" stroke-linecap="round"/>',
        )
        canvas.add(
            "labels",
            f'<text x="{fmt(left_pad - 18)}" y="{fmt(by + 3.5)}" text-anchor="end" '
            f'font-size="9.5" font-weight="800" fill="{esc(scolor)}">{esc(sv.get("name", sv_id))}</text>',
        )
        for idx, s in enumerate(stations):
            stype = stops.get(s["id"])
            if stype:
                _draw_corridor_stop_dot(canvas, st_x[idx], by, stype, scolor, 7.5, s["id"], sv_id)

    # Main horizontal colored ribbon
    track_w = float(style.get("track_width", 18.0))
    if n_st >= 2:
        canvas.add(
            "tracks",
            f'<line class="route-track" data-line-id="{esc(line_obj.get("id", "main"))}" '
            f'x1="{fmt(st_x[0])}" y1="{fmt(ribbon_y)}" x2="{fmt(st_x[-1])}" y2="{fmt(ribbon_y)}" '
            f'stroke="{esc(line_color)}" stroke-width="{fmt(track_w)}" stroke-linecap="round"/>',
        )

    # Inter-station travel time pills (if travel_minutes provided)
    for idx in range(n_st - 1):
        mins = stations[idx + 1].get("travel_minutes_from_prev")
        if mins is not None:
            mx = 0.5 * (st_x[idx] + st_x[idx + 1])
            tc = contrast_text_color(line_color)
            canvas.add(
                "labels",
                f'<text x="{fmt(mx)}" y="{fmt(ribbon_y + 3.5)}" text-anchor="middle" '
                f'font-size="8.5" font-weight="800" fill="{tc}">{esc(mins)}m</text>',
            )

    # Station badges, angled bilingual names above, and transfer chips below
    for idx, s in enumerate(stations):
        sid = s["id"]
        sx = st_x[idx]
        code = s.get("code", f"{idx + 1:02d}")
        draw_station_badge(canvas, sx, ribbon_y, code, line_color, badge_style, scale=1.18, station_id=sid)

        # Angled -55 deg station name above
        ny = header_h + names_h - 6.0
        primary = s.get("name", sid)
        secondary = s.get("name_secondary") or ""
        canvas.add(
            "labels",
            f'<g class="station-node" data-station-id="{esc(sid)}" transform="translate({fmt(sx)},{fmt(ny)}) rotate(-52)">'
            f'<text x="0" y="0" text-anchor="start" font-size="11.5" font-weight="800" '
            f'fill="{esc(style.get("text_primary", "#0F172A"))}">{esc(primary)}</text>'
            + (
                f'<text x="0" y="11.5" text-anchor="start" font-size="8.8" font-weight="600" '
                f'fill="{esc(style.get("text_secondary", "#475569"))}">{esc(secondary)}</text>'
                if secondary
                else ""
            )
            + "</g>",
        )

        # Transfer pills hanging below ribbon
        transfers = s.get("transfers") or []
        if transfers:
            top_ty = ribbon_y + 18.0
            last_ty = top_ty + (len(transfers) - 1) * 21.0 + 7.0
            canvas.add(
                "callouts",
                f'<line x1="{fmt(sx)}" y1="{fmt(ribbon_y + 13)}" x2="{fmt(sx)}" y2="{fmt(last_ty)}" '
                f'stroke="#94A3B8" stroke-width="1.3"/>',
            )
            for ti, tr in enumerate(transfers):
                ty = top_ty + ti * 21.0
                if isinstance(tr, dict):
                    t_name = tr.get("name", "")
                    t_sym = tr.get("symbol", "")
                    t_col = tr.get("color", "#475569")
                else:
                    t_name, t_sym, t_col = str(tr), "", "#475569"
                pill_lbl = f"{t_sym} {t_name}".strip() if t_sym else t_name
                raw_w = estimate_text_width(pill_lbl, 7.5, bold=True)
                pw = min(st_pitch - 4.0, max(38.0, raw_w + 10.0))
                chip_fs = min(7.5, max(6.0, 7.5 * (pw - 7.0) / max(1.0, raw_w)))
                tc = contrast_text_color(t_col)
                canvas.add(
                    "callouts",
                    f'<rect x="{fmt(sx - pw / 2)}" y="{fmt(ty)}" width="{fmt(pw)}" height="15.5" rx="4" '
                    f'fill="{esc(t_col)}" stroke="#FFFFFF" stroke-width="1"/>'
                    f'<text x="{fmt(sx)}" y="{fmt(ty + 10.5)}" text-anchor="middle" '
                    f'font-size="{fmt(chip_fs)}" font-weight="800" fill="{tc}">{esc(pill_lbl)}</text>',
                )

    return canvas
