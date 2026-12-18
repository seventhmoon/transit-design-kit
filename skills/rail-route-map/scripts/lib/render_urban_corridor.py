"""Tokyo Metro / Urban Planning Proposal Geographic Corridor (`urban_corridor`) layout engine.

Signature cartographic & editorial grammar:
  - Editorial masthead above the map frame:
      * Dual-tone operator brand tile (e.g. Tokyo Metro Sky Blue + Navy)
      * Bold bilingual title + full-width line-colored accent bar
      * Large double-ring circular Route Symbol Medallion (`M / 6.5`) anchored top-right
      * Urban planning corridor / alignment subtitle
  - Desaturated urban context basemap clipped neatly inside the map viewport:
      * Warm off-white city land (`#F4F5F2`)
      * Soft sage urban parks (`parks`)
      * Pale blue rivers, canals, & bay coastline (`water_bodies`)
      * Delicate arterial road network (`arterial_roads`) with optional street labels (`環七通り`, `山手通り`)
      * Existing background railway network (`context_lines` / `existing_railways`) rendered in classic
        Japanese topographic alternating slate-and-white rail ticks
  - Smooth Catmull-Rom cubic Bezier hero corridor (`cased` double-track ribbon with crisp white center divider)
  - Circular station-code rings (`6.5 / 01` .. `6.5 / 19`, or terminal hollow rings `○`) directly on the curve
  - Flanking bilingual station names (`left` or `right` of the curve) with inline colored transfer icon badges
    sitting neatly beside the station name (`[JR]`, `[T]`, `[M]`, `[KO]`, `[OH]`, `[DT]`, `[TY]`, `[JK]`, `[R]`)
  - Floating white bottom-left inset legend card (Route Symbol, Transfers, Local/Express track key)
"""

from __future__ import annotations
import math
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from .svg_primitives import (
    Point,
    SvgCanvas,
    contrast_text_color,
    dedupe_consecutive,
    esc,
    estimate_text_width,
    fmt,
    split_station_code,
)


def catmull_rom_bezier_path(points: Sequence[Point], tension: float = 0.5) -> str:
    """Convert a sequence of 2D points into a smooth C1 cubic Bezier SVG path."""
    pts = dedupe_consecutive(points, eps=0.5)
    if not pts:
        return ""
    if len(pts) == 1:
        return f"M {fmt(pts[0][0])} {fmt(pts[0][1])}"
    if len(pts) == 2:
        return f"M {fmt(pts[0][0])} {fmt(pts[0][1])} L {fmt(pts[1][0])} {fmt(pts[1][1])}"

    alpha = max(0.1, min(1.0, tension)) / 3.0
    d_parts = [f"M {fmt(pts[0][0])} {fmt(pts[0][1])}"]
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[i - 1] if i > 0 else pts[0]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[i + 2] if (i + 2) < n else pts[-1]

        c1x = p1[0] + (p2[0] - p0[0]) * alpha
        c1y = p1[1] + (p2[1] - p0[1]) * alpha
        c2x = p2[0] - (p3[0] - p1[0]) * alpha
        c2y = p2[1] - (p3[1] - p1[1]) * alpha
        d_parts.append(
            f"C {fmt(c1x)} {fmt(c1y)}, {fmt(c2x)} {fmt(c2y)}, {fmt(p2[0])} {fmt(p2[1])}"
        )
    return " ".join(d_parts)


def _build_projector(
    stations: List[Dict[str, Any]],
    spec: Dict[str, Any],
    vp_x: float,
    vp_y: float,
    vp_w: float,
    vp_h: float,
) -> Callable[[Sequence[float]], Point]:
    """Build either a lat/lon equirectangular projector or an (x, y) normalized grid projector into viewport."""
    has_latlon = all(("lat" in s and "lon" in s) for s in stations) and len(stations) > 0
    bounds_override = (spec.get("layout") or {}).get("bounds")  # [min_lon/x, min_lat/y, max_lon/x, max_lat/y]

    if has_latlon:
        lats = [float(s["lat"]) for s in stations]
        lons = [float(s["lon"]) for s in stations]
        if bounds_override and len(bounds_override) == 4:
            min_lon, min_lat, max_lon, max_lat = [float(v) for v in bounds_override]
        else:
            lat_span = max(0.02, max(lats) - min(lats))
            lon_span = max(0.02, max(lons) - min(lons))
            min_lat = min(lats) - lat_span * 0.10
            max_lat = max(lats) + lat_span * 0.10
            min_lon = min(lons) - lon_span * 0.45
            max_lon = max(lons) + lon_span * 0.75

        mid_lat = 0.5 * (min_lat + max_lat)
        cos_lat = math.cos(math.radians(mid_lat))
        eff_lon_span = max(1e-4, (max_lon - min_lon) * cos_lat)
        eff_lat_span = max(1e-4, max_lat - min_lat)
        scale = min(vp_w / eff_lon_span, vp_h / eff_lat_span)
        used_w = eff_lon_span * scale
        used_h = eff_lat_span * scale
        ox = vp_x + (vp_w - used_w) * 0.5
        oy = vp_y + (vp_h - used_h) * 0.5

        def proj_ll(pt: Sequence[float]) -> Point:
            # Accept [lat, lon]
            lat, lon = float(pt[0]), float(pt[1])
            px = ox + (lon - min_lon) * cos_lat * scale
            py = oy + (max_lat - lat) * scale
            return (px, py)

        return proj_ll

    # Grid (x, y) coordinates (0..100 or arbitrary grid)
    xs = [float(s.get("x", 50.0)) for s in stations]
    ys = [float(s.get("y", idx * 5.0)) for idx, s in enumerate(stations)]
    if bounds_override and len(bounds_override) == 4:
        min_x, min_y, max_x, max_y = [float(v) for v in bounds_override]
    else:
        x_span = max(10.0, max(xs) - min(xs))
        y_span = max(10.0, max(ys) - min(ys))
        min_x = min(xs) - x_span * 0.55
        max_x = max(xs) + x_span * 0.85
        min_y = min(ys) - y_span * 0.08
        max_y = max(ys) + y_span * 0.08

    span_x = max(1e-4, max_x - min_x)
    span_y = max(1e-4, max_y - min_y)
    scale = min(vp_w / span_x, vp_h / span_y)
    ox = vp_x + (vp_w - span_x * scale) * 0.5
    oy = vp_y + (vp_h - span_y * scale) * 0.5

    def proj_xy(pt: Sequence[float]) -> Point:
        gx, gy = float(pt[0]), float(pt[1])
        return (ox + (gx - min_x) * scale, oy + (gy - min_y) * scale)

    return proj_xy


def _draw_transfer_mini_badge(
    canvas: SvgCanvas,
    cx: float,
    cy: float,
    tr: Dict[str, Any],
    layer: str = "labels",
) -> Tuple[float, str]:
    """Draw an inline transfer line icon (`[JR]`, `(T)`, `[KO]`, `(6)`) and return (width, sub_caption)."""
    sym = str(tr.get("symbol", tr.get("code", ""))).strip()
    col = tr.get("color", "#334155")
    shape = str(tr.get("shape", "auto")).lower()
    sub = str(tr.get("sublabel", "")).strip()

    if not sym:
        sym = str(tr.get("name", "?"))[:2]

    if shape == "circle" or (shape == "auto" and len(sym) == 1 and sym.isalnum()):
        r = 7.8
        canvas.add(
            layer,
            f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(r)}" fill="#FFFFFF" '
            f'stroke="{esc(col)}" stroke-width="2.6"/>'
            f'<text x="{fmt(cx)}" y="{fmt(cy + 2.7)}" text-anchor="middle" '
            f'font-size="7.6" font-weight="800" fill="#111827">{esc(sym)}</text>',
        )
        return (r * 2 + 2.0, sub)

    fs = 7.4 if len(sym) <= 2 else 6.3
    w = max(16.0, estimate_text_width(sym, fs, bold=True) + 6.5)
    h = 15.0
    canvas.add(
        layer,
        f'<rect x="{fmt(cx - w / 2)}" y="{fmt(cy - h / 2)}" width="{fmt(w)}" height="{fmt(h)}" '
        f'rx="3.0" fill="{esc(col)}"/>'
        f'<text x="{fmt(cx)}" y="{fmt(cy + fs * 0.36)}" text-anchor="middle" '
        f'font-size="{fmt(fs)}" font-weight="800" fill="{contrast_text_color(col)}">{esc(sym)}</text>',
    )
    return (w + 1.5, sub)


def render_urban_corridor(spec: Dict[str, Any], style: Dict[str, Any]) -> SvgCanvas:
    """Render a Tokyo Metro / urban-planning style single-corridor geographic route map."""
    meta = spec.get("meta") or {}
    title = meta.get("title", "Urban Metro Corridor Route Map")
    title_en = meta.get("title_en", meta.get("subtitle_en", ""))
    corridor_title = meta.get("corridor_title", meta.get("subtitle", ""))
    corridor_en = meta.get("corridor_en", "")
    alignment_note = meta.get("alignment_note", "")
    route_symbol = str(meta.get("symbol", "M")).strip()
    route_number = str(meta.get("line_number", "")).strip()
    brand_code = str(meta.get("brand_logo", "M")).strip()
    brand_name = str(meta.get("operator_short", "東京メトロ")).strip()
    brand_sub = str(meta.get("operator_en", "Tokyo Metro")).strip()

    line_color = style.get("line_color") or (spec.get("lines") or [{}])[0].get("color") or style.get("accent_color", "#E1467C")
    ring_outer_color = style.get("medallion_ring_color", "#00A7DB")
    brand_c1 = style.get("brand_primary", "#00A7DB")
    brand_c2 = style.get("brand_secondary", "#004098")
    land_bg = style.get("land_color", "#F4F5F2")
    water_col = style.get("water_color", "#CBE5F6")
    park_col = style.get("park_color", "#DCEAD6")
    road_col = style.get("road_color", "#DFE3E8")
    rail_col = style.get("context_rail_color", "#94A3B8")
    text_primary = style.get("text_primary", "#111827")
    text_secondary = style.get("text_secondary", "#374151")

    canvas_w = float(style.get("width", 880.0))
    masthead_h = 148.0 if (corridor_title or alignment_note) else 104.0
    pad_frame = 22.0
    vp_x = pad_frame
    vp_y = masthead_h
    vp_w = canvas_w - pad_frame * 2
    vp_h = float(style.get("map_height", 980.0))
    canvas_h = vp_y + vp_h + pad_frame

    outer_style = dict(style)
    outer_style["background"] = "#FFFFFF"
    canvas = SvgCanvas(canvas_w, canvas_h, outer_style, title=title)

    stations: List[Dict[str, Any]] = spec.get("stations") or []
    station_by_id = {s["id"]: s for s in stations}
    proj = _build_projector(stations, spec, vp_x, vp_y, vp_w, vp_h)

    # Clip path for the urban basemap viewport so rivers, roads, and context railways trim cleanly!
    canvas.add_def(
        "urban-map-clip",
        f'<clipPath id="urban-map-clip">'
        f'<rect x="{fmt(vp_x)}" y="{fmt(vp_y)}" width="{fmt(vp_w)}" height="{fmt(vp_h)}" rx="3"/>'
        f"</clipPath>",
    )

    # ------------------------------------------------------------------
    # 1. EDITORIAL MASTHEAD & DOUBLE-RING ROUTE SYMBOL MEDALLION
    # ------------------------------------------------------------------
    # Brand dual-tile (Tokyo Metro style)
    bx0, by0 = pad_frame, 18.0
    canvas.add(
        "legend",
        f'<rect x="{fmt(bx0)}" y="{fmt(by0)}" width="48" height="48" rx="4" fill="{esc(brand_c1)}"/>'
        f'<text x="{fmt(bx0 + 24)}" y="{fmt(by0 + 33)}" text-anchor="middle" '
        f'font-size="25" font-weight="900" fill="#FFFFFF">{esc(brand_code[:2])}</text>'
        f'<rect x="{fmt(bx0 + 51)}" y="{fmt(by0)}" width="48" height="48" rx="4" fill="{esc(brand_c2)}"/>'
        f'<text x="{fmt(bx0 + 75)}" y="{fmt(by0 + 24)}" text-anchor="middle" '
        f'font-size="8.2" font-weight="800" fill="#FFFFFF">{esc(brand_name[:6])}</text>'
        f'<text x="{fmt(bx0 + 75)}" y="{fmt(by0 + 36)}" text-anchor="middle" '
        f'font-size="6.8" font-weight="700" fill="#E0F2FE">{esc(brand_sub[:12])}</text>',
    )

    tx0 = bx0 + 112.0
    canvas.add(
        "legend",
        f'<text x="{fmt(tx0)}" y="{fmt(by0 + 26)}" font-size="27" font-weight="900" fill="{esc(text_primary)}">{esc(title)}</text>',
    )
    if title_en:
        canvas.add(
            "legend",
            f'<text x="{fmt(tx0)}" y="{fmt(by0 + 45)}" font-size="14" font-weight="700" '
            f'letter-spacing="0.6" fill="{esc(text_secondary)}">{esc(title_en)}</text>',
        )

    # Full-width line-colored accent rule + Top-right double-ring Route Medallion
    rule_y = by0 + 60.0
    med_cx = canvas_w - pad_frame - 48.0
    med_cy = rule_y + 4.0
    canvas.add(
        "legend",
        f'<line x1="{fmt(pad_frame)}" y1="{fmt(rule_y)}" x2="{fmt(med_cx - 46)}" y2="{fmt(rule_y)}" '
        f'stroke="{esc(line_color)}" stroke-width="4.2" stroke-linecap="round"/>',
    )

    # Double-ring circular route medallion (outer cyan ring + inner thick line-color ring)
    canvas.add(
        "legend",
        f'<circle cx="{fmt(med_cx)}" cy="{fmt(med_cy)}" r="44" fill="#FFFFFF" '
        f'stroke="{esc(ring_outer_color)}" stroke-width="3.6"/>'
        f'<circle cx="{fmt(med_cx)}" cy="{fmt(med_cy)}" r="36" fill="#FFFFFF" '
        f'stroke="{esc(line_color)}" stroke-width="6.5"/>',
    )
    if route_number:
        canvas.add(
            "legend",
            f'<text x="{fmt(med_cx)}" y="{fmt(med_cy - 8)}" text-anchor="middle" '
            f'font-size="16" font-weight="900" fill="#111827">{esc(route_symbol)}</text>'
            f'<text x="{fmt(med_cx)}" y="{fmt(med_cy + 16)}" text-anchor="middle" '
            f'font-size="24" font-weight="900" fill="#111827">{esc(route_number)}</text>',
        )
    else:
        canvas.add(
            "legend",
            f'<text x="{fmt(med_cx)}" y="{fmt(med_cy + 8)}" text-anchor="middle" '
            f'font-size="24" font-weight="900" fill="#111827">{esc(route_symbol)}</text>',
        )

    # Corridor alignment subtitles below accent rule
    sub_y = rule_y + 22.0
    if corridor_title:
        canvas.add(
            "legend",
            f'<text x="{fmt(pad_frame)}" y="{fmt(sub_y)}" font-size="15.5" font-weight="800" fill="{esc(text_primary)}">{esc(corridor_title)}</text>',
        )
        sub_y += 18.0
    if corridor_en:
        canvas.add(
            "legend",
            f'<text x="{fmt(pad_frame)}" y="{fmt(sub_y)}" font-size="12.5" font-weight="700" fill="{esc(text_secondary)}">{esc(corridor_en)}</text>',
        )
        sub_y += 16.0
    if alignment_note:
        canvas.add(
            "legend",
            f'<text x="{fmt(pad_frame)}" y="{fmt(sub_y)}" font-size="10.8" font-weight="700" fill="{esc(text_secondary)}">{esc(alignment_note)}</text>',
        )

    # ------------------------------------------------------------------
    # 2. DESATURATED URBAN BASEMAP (Clipped to Map Frame)
    # ------------------------------------------------------------------
    bmap: List[str] = [
        f'<g clip-path="url(#urban-map-clip)">',
        f'<rect x="{fmt(vp_x)}" y="{fmt(vp_y)}" width="{fmt(vp_w)}" height="{fmt(vp_h)}" fill="{esc(land_bg)}"/>',
    ]

    # Parks (soft sage green polygons)
    for pk in spec.get("parks") or []:
        pts = [proj(p) for p in (pk.get("points") or [])]
        if len(pts) >= 3:
            p_str = " ".join(f"{fmt(x)},{fmt(y)}" for x, y in pts)
            bmap.append(f'<polygon points="{p_str}" fill="{esc(park_col)}" opacity="0.85"/>')

    # Water bodies (bays / lakes polygons & smooth river ribbons)
    for wb in spec.get("water_bodies") or []:
        pts = [proj(p) for p in (wb.get("points") or [])]
        if len(pts) < 2:
            continue
        if wb.get("closed") or wb.get("type") in ("bay", "sea", "lake"):
            p_str = " ".join(f"{fmt(x)},{fmt(y)}" for x, y in pts)
            bmap.append(f'<polygon points="{p_str}" fill="{esc(water_col)}"/>')
        else:
            rw = float(wb.get("width", 12.0))
            d_w = catmull_rom_bezier_path(pts, tension=0.45)
            bmap.append(
                f'<path d="{d_w}" fill="none" stroke="{esc(water_col)}" stroke-width="{fmt(rw)}" '
                f'stroke-linecap="round" stroke-linejoin="round"/>'
            )

    # Fine urban arterial road mesh (`arterial_roads`)
    for rd in spec.get("arterial_roads") or []:
        pts = [proj(p) for p in (rd.get("points") or [])]
        if len(pts) < 2:
            continue
        rw = float(rd.get("width", 2.2))
        d_r = catmull_rom_bezier_path(pts, tension=0.4)
        bmap.append(
            f'<path d="{d_r}" fill="none" stroke="{esc(road_col)}" stroke-width="{fmt(rw)}" stroke-linecap="round"/>'
        )
        rname = rd.get("name", "")
        if rname:
            mid = proj(rd["label_point"]) if rd.get("label_point") else pts[len(pts) // 2]
            vertical_lbl = bool(rd.get("vertical"))
            if vertical_lbl:
                bmap.append(
                    f'<text x="{fmt(mid[0] - 6)}" y="{fmt(mid[1])}" text-anchor="middle" '
                    f'writing-mode="tb" font-size="8.6" font-weight="700" fill="#6B7280" opacity="0.85">{esc(rname)}</text>'
                )
            else:
                bmap.append(
                    f'<text x="{fmt(mid[0])}" y="{fmt(mid[1] - 5)}" text-anchor="middle" '
                    f'font-size="8.6" font-weight="700" fill="#6B7280" opacity="0.85">{esc(rname)}</text>'
                )

    # Existing background railway lines (`existing_railways` + `context_lines`) in classic Japanese alternating ticks
    bg_rails = list(spec.get("existing_railways") or []) + list(spec.get("context_lines") or [])
    for rl in bg_rails:
        raw_pts = rl.get("points")
        if raw_pts:
            pts = [proj(p) for p in raw_pts]
        else:
            pts = [proj([station_by_id[sid].get("lat", station_by_id[sid].get("x", 0)),
                         station_by_id[sid].get("lon", station_by_id[sid].get("y", 0))])
                   for sid in (rl.get("stations") or []) if sid in station_by_id]
        if len(pts) < 2:
            continue
        closed_loop = bool(rl.get("loop"))
        if closed_loop and pts[0] != pts[-1]:
            pts = list(pts) + [pts[0]]
        d_rl = catmull_rom_bezier_path(pts, tension=0.45)
        bmap.append(
            f'<path d="{d_rl}" fill="none" stroke="{esc(rail_col)}" stroke-width="2.4" stroke-linecap="butt"/>'
            f'<path d="{d_rl}" fill="none" stroke="#FFFFFF" stroke-width="1.3" stroke-dasharray="5,5" stroke-linecap="butt"/>'
        )

    bmap.append("</g>")
    canvas.add("backdrop", "".join(bmap))
    # Crisp outer border around the map viewport
    canvas.add(
        "backdrop",
        f'<rect x="{fmt(vp_x)}" y="{fmt(vp_y)}" width="{fmt(vp_w)}" height="{fmt(vp_h)}" rx="3" '
        f'fill="none" stroke="#CBD5E1" stroke-width="1.2"/>',
    )

    # ------------------------------------------------------------------
    # 3. SMOOTH DOUBLE-CASED HERO METRO CORRIDOR RIBBON
    # ------------------------------------------------------------------
    st_xy: Dict[str, Point] = {}
    ordered_pts: List[Point] = []
    for st in stations:
        if "lat" in st and "lon" in st:
            pt = proj([st["lat"], st["lon"]])
        else:
            pt = proj([st.get("x", 50.0), st.get("y", 50.0)])
        st_xy[st["id"]] = pt
        ordered_pts.append(pt)

    # Separate active main stations vs optional dashed/lighter extension ends (`terminal_extension: true`)
    active_pts: List[Point] = [
        st_xy[s["id"]] for s in stations if not s.get("extension")
    ]
    full_spline_d = catmull_rom_bezier_path(ordered_pts, tension=0.48)
    main_spline_d = catmull_rom_bezier_path(active_pts, tension=0.48) if len(active_pts) >= 2 else full_spline_d

    track_w = float(style.get("track_width", 9.6))
    inner_div_w = max(1.5, track_w * 0.18)

    if len(active_pts) < len(ordered_pts):
        # Draw extension ends as slightly lighter double-cased spline underneath
        canvas.add(
            "tracks",
            f'<path d="{full_spline_d}" class="route-track" fill="none" stroke="{esc(line_color)}" '
            f'stroke-width="{fmt(track_w * 0.85)}" stroke-linecap="round" opacity="0.55"/>'
            f'<path d="{full_spline_d}" fill="none" stroke="#FFFFFF" '
            f'stroke-width="{fmt(inner_div_w)}" stroke-linecap="round"/>',
        )

    # Primary hero corridor (thick colored casing + crisp white center double-track divider + soft drop glow)
    canvas.add(
        "tracks",
        f'<path d="{main_spline_d}" fill="none" stroke="#FFFFFF" '
        f'stroke-width="{fmt(track_w + 3.2)}" stroke-linecap="round" opacity="0.85"/>'
        f'<path d="{main_spline_d}" class="route-track" data-line-id="{esc(route_symbol)}" fill="none" '
        f'stroke="{esc(line_color)}" stroke-width="{fmt(track_w)}" stroke-linecap="round"/>'
        f'<path d="{main_spline_d}" fill="none" stroke="#FFFFFF" '
        f'stroke-width="{fmt(inner_div_w)}" stroke-linecap="round"/>',
    )

    # ------------------------------------------------------------------
    # 4. INLINE STATION RINGS + FLANKING BILINGUAL LABELS + TRANSFER CHIPS
    # ------------------------------------------------------------------
    badge_r = float(style.get("station_radius", 10.6))
    for idx, st in enumerate(stations):
        sid = st["id"]
        cx, cy = st_xy[sid]
        code = str(st.get("code", "")).strip()
        is_ext = bool(st.get("extension"))

        if is_ext or not code:
            # Terminal / extension hollow dark-ring dot (`○ 板橋`, `○ 品川・八潮`)
            r_ext = 5.4
            canvas.add(
                "stations",
                f'<circle class="station-node" data-station-id="{esc(sid)}" '
                f'cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(r_ext)}" fill="#FFFFFF" '
                f'stroke="#1E293B" stroke-width="2.4"/>',
            )
            eff_r = r_ext + 2.0
        else:
            # Tokyo Metro circular white badge with line-colored ring (`6.5 / 01` or `M / 01`)
            if "/" in code:
                p_top, p_bot = [x.strip() for x in code.split("/", 1)]
            elif "-" in code:
                p_top, p_bot = [x.strip() for x in code.split("-", 1)]
            else:
                p_top, p_bot = split_station_code(code)
                if not p_top and route_number:
                    p_top, p_bot = route_number, code

            canvas.add(
                "stations",
                f'<g class="station-node" data-station-id="{esc(sid)}">'
                f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(badge_r)}" fill="#FFFFFF" '
                f'stroke="{esc(line_color)}" stroke-width="2.3"/>'
                + (
                    f'<text x="{fmt(cx)}" y="{fmt(cy - 2.3)}" text-anchor="middle" '
                    f'font-size="6.2" font-weight="800" fill="#111827">{esc(p_top)}</text>'
                    f'<text x="{fmt(cx)}" y="{fmt(cy + 6.4)}" text-anchor="middle" '
                    f'font-size="8.0" font-weight="900" fill="#111827">{esc(p_bot)}</text>'
                    if p_top and p_bot
                    else f'<text x="{fmt(cx)}" y="{fmt(cy + 3.2)}" text-anchor="middle" '
                    f'font-size="8.2" font-weight="900" fill="#111827">{esc(code)}</text>'
                )
                + "</g>",
            )
            eff_r = badge_r + 2.0

        # Determine flanking side (`left` vs `right`)
        side = str(st.get("label_side", st.get("side", ""))).lower()
        if side not in ("left", "right"):
            side = "right" if cx > (vp_x + vp_w * 0.56) else "left"

        name_ja = st.get("name", sid)
        name_en = st.get("name_secondary", st.get("name_en", ""))
        dy_lbl = float(st.get("label_dy", 0.0))
        ly = cy + dy_lbl

        # White text halo for crisp legibility over delicate road/rail basemap!
        halo = 'paint-order="stroke" stroke="#FFFFFF" stroke-width="3.4" stroke-linejoin="round"'
        ja_fs = 13.4
        en_fs = 8.4
        ja_w = estimate_text_width(name_ja, ja_fs, bold=True)
        en_w = estimate_text_width(name_en, en_fs, bold=False) if name_en else 0.0
        lbl_block_w = max(ja_w, en_w)

        trs = st.get("transfers") or []

        def _tr_span(tr_item: Any) -> float:
            td = tr_item if isinstance(tr_item, dict) else {"symbol": str(tr_item)}
            sp = str(td.get("sublabel", "")).strip()
            sy_t = str(td.get("symbol", td.get("code", ""))).strip()
            bw_est = 17.6 if len(sy_t) <= 1 else max(16.0, estimate_text_width(sy_t, 7.4, bold=True) + 8.0)
            sw_est = estimate_text_width(sp, 6.8, bold=True) + 4.0 if sp else 0.0
            return max(bw_est, sw_est)

        if side == "left":
            tx = cx - eff_r - 7.0
            canvas.add(
                "labels",
                f'<g data-station-id="{esc(sid)}">'
                f'<text x="{fmt(tx)}" y="{fmt(ly + (1.5 if name_en else 4.5))}" text-anchor="end" '
                f'font-size="{fmt(ja_fs)}" font-weight="900" fill="{esc(text_primary)}" {halo}>{esc(name_ja)}</text>'
                + (
                    f'<text x="{fmt(tx)}" y="{fmt(ly + 11.8)}" text-anchor="end" '
                    f'font-size="{fmt(en_fs)}" font-weight="600" fill="{esc(text_secondary)}" {halo}>{esc(name_en)}</text>'
                    if name_en
                    else ""
                )
                + "</g>",
            )
            # Inline colored transfer icon badges directly to the LEFT of the station name block!
            if trs:
                edge_x = tx - lbl_block_w - 8.0
                for tr in reversed(trs):
                    tr_d = tr if isinstance(tr, dict) else {"symbol": str(tr)}
                    span_w = _tr_span(tr_d)
                    bx_cur = edge_x - span_w * 0.5
                    _, sub_cap = _draw_transfer_mini_badge(canvas, bx_cur, ly - 2.5, tr_d)
                    if sub_cap:
                        canvas.add(
                            "labels",
                            f'<text x="{fmt(bx_cur)}" y="{fmt(ly + 12.2)}" text-anchor="middle" '
                            f'font-size="6.8" font-weight="700" fill="{esc(text_secondary)}" {halo}>{esc(sub_cap)}</text>',
                        )
                    edge_x -= span_w + 4.5
        else:
            tx = cx + eff_r + 7.0
            canvas.add(
                "labels",
                f'<g data-station-id="{esc(sid)}">'
                f'<text x="{fmt(tx)}" y="{fmt(ly + (1.5 if name_en else 4.5))}" text-anchor="start" '
                f'font-size="{fmt(ja_fs)}" font-weight="900" fill="{esc(text_primary)}" {halo}>{esc(name_ja)}</text>'
                + (
                    f'<text x="{fmt(tx)}" y="{fmt(ly + 11.8)}" text-anchor="start" '
                    f'font-size="{fmt(en_fs)}" font-weight="600" fill="{esc(text_secondary)}" {halo}>{esc(name_en)}</text>'
                    if name_en
                    else ""
                )
                + "</g>",
            )
            # Inline colored transfer icon badges directly to the RIGHT of the station name block!
            if trs:
                edge_x = tx + lbl_block_w + 8.0
                for tr in trs:
                    tr_d = tr if isinstance(tr, dict) else {"symbol": str(tr)}
                    span_w = _tr_span(tr_d)
                    bx_cur = edge_x + span_w * 0.5
                    _, sub_cap = _draw_transfer_mini_badge(canvas, bx_cur, ly - 2.5, tr_d)
                    if sub_cap:
                        canvas.add(
                            "labels",
                            f'<text x="{fmt(bx_cur)}" y="{fmt(ly + 12.2)}" text-anchor="middle" '
                            f'font-size="6.8" font-weight="700" fill="{esc(text_secondary)}" {halo}>{esc(sub_cap)}</text>',
                        )
                    edge_x += span_w + 4.5

    # ------------------------------------------------------------------
    # 5. FLOATING WHITE BOTTOM-LEFT INSET LEGEND CARD
    # ------------------------------------------------------------------
    lx0 = vp_x + 14.0
    ly0 = vp_y + vp_h - 134.0
    lw_box = 236.0
    lh_box = 120.0
    sym_code_lbl = f"{route_symbol}{route_number}" if route_number else route_symbol
    ring_demo = route_number if route_number else route_symbol

    canvas.add(
        "legend",
        f'<rect x="{fmt(lx0)}" y="{fmt(ly0)}" width="{fmt(lw_box)}" height="{fmt(lh_box)}" rx="4" '
        f'fill="#FFFFFF" fill-opacity="0.95" stroke="#CBD5E1" stroke-width="1.2"/>'
        # Row 1: Route Symbol
        f'<text x="{fmt(lx0 + 12)}" y="{fmt(ly0 + 20)}" font-size="10.2" font-weight="800" fill="{esc(text_primary)}">路線記号</text>'
        f'<text x="{fmt(lx0 + 12)}" y="{fmt(ly0 + 30)}" font-size="7.4" fill="{esc(text_secondary)}">(Route Symbol)</text>'
        f'<circle cx="{fmt(lx0 + 82)}" cy="{fmt(ly0 + 22)}" r="10.5" fill="#FFFFFF" stroke="{esc(line_color)}" stroke-width="2.3"/>'
        f'<text x="{fmt(lx0 + 82)}" y="{fmt(ly0 + 25)}" text-anchor="middle" font-size="7.8" font-weight="900" fill="#111827">{esc(ring_demo)}</text>'
        f'<text x="{fmt(lx0 + 98)}" y="{fmt(ly0 + 26)}" font-size="11.5" font-weight="900" fill="#111827">/ {esc(sym_code_lbl)}</text>'
        # Divider
        f'<line x1="{fmt(lx0 + 10)}" y1="{fmt(ly0 + 39)}" x2="{fmt(lx0 + lw_box - 10)}" y2="{fmt(ly0 + 39)}" stroke="#E2E8F0" stroke-width="1"/>'
        f'<text x="{fmt(lx0 + 12)}" y="{fmt(ly0 + 53)}" font-size="9.5" font-weight="800" fill="{esc(text_primary)}">凡例 <tspan font-size="7.6" font-weight="600" fill="{esc(text_secondary)}">(Legend)</tspan></text>'
        # Row 2: Transfers
        f'<rect x="{fmt(lx0 + 12)}" y="{fmt(ly0 + 61)}" width="15" height="15" rx="2.5" fill="#16A34A"/>'
        f'<text x="{fmt(lx0 + 19.5)}" y="{fmt(ly0 + 71.2)}" text-anchor="middle" font-size="7.2" font-weight="800" fill="#FFFFFF">JR</text>'
        f'<rect x="{fmt(lx0 + 30)}" y="{fmt(ly0 + 61)}" width="15" height="15" rx="2.5" fill="#009BBF"/>'
        f'<text x="{fmt(lx0 + 37.5)}" y="{fmt(ly0 + 71.2)}" text-anchor="middle" font-size="7.2" font-weight="800" fill="#FFFFFF">T</text>'
        f'<text x="{fmt(lx0 + 52)}" y="{fmt(ly0 + 68)}" font-size="9.2" font-weight="700" fill="{esc(text_primary)}">乗換案内</text>'
        f'<text x="{fmt(lx0 + 52)}" y="{fmt(ly0 + 78)}" font-size="7.4" fill="{esc(text_secondary)}">(Transfers)</text>'
        # Row 3: Double-cased Track Swatch (Local / Express)
        f'<line x1="{fmt(lx0 + 13)}" y1="{fmt(ly0 + 95)}" x2="{fmt(lx0 + 44)}" y2="{fmt(ly0 + 95)}" stroke="{esc(line_color)}" stroke-width="6.5" stroke-linecap="round"/>'
        f'<line x1="{fmt(lx0 + 13)}" y1="{fmt(ly0 + 95)}" x2="{fmt(lx0 + 44)}" y2="{fmt(ly0 + 95)}" stroke="#FFFFFF" stroke-width="1.4" stroke-linecap="round"/>'
        f'<text x="{fmt(lx0 + 52)}" y="{fmt(ly0 + 97)}" font-size="8.8" font-weight="700" fill="{esc(text_primary)}">普通 (Local) / 急行 (Express)</text>'
        f'<text x="{fmt(lx0 + 52)}" y="{fmt(ly0 + 108)}" font-size="7.0" fill="{esc(text_secondary)}">'
        f'{esc(meta.get("legend_track_note", "Double-track urban subway corridor"))}</text>',
    )

    return canvas
