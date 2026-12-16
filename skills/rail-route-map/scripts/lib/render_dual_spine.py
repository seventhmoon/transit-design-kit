"""Taoyuan Airport MRT-inspired Badge-Centered Dual/Multi-Track Spine (`dual_spine`) layout engine.

Signature cartographic grammar:
  - Dark header banner + light-grey outer poster frame + rounded white inner route card
  - Top legend bar with slanted service-tier ribbons (e.g. Commuter vs Express stopping rules) & facility icons
  - Central parallel vertical tracks (e.g. Commuter Blue on left + Express Purple on right):
      * Express + Local stop: wide colored stadium badge (`[  A1  ]`) spanning ACROSS all stopping tracks
      * Local-only stop: compact whitecolored-ring pill (`(A2)`) sitting ONLY on the Local track while the
        Express track runs past cleanly unobstructed beside it!
      * Under-construction / future station (`under_construction: true`): muted grey pill, grey text, construction icon,
        and muted grey extension track where active services haven't opened yet
  - Split multilingual typography flanking the spine:
      * Left of spine: English / Latin station name + optional station facility chips (`Check-in`, `TAX`, `Lost & Found`, `Nursing`)
      * Right of spine: Primary CJK / local name + optional multilingual subtitle (e.g. Japanese + Korean)
  - Dotted horizontal leader lines extending out of the white card into the right-hand transfer column with
    styled mode icons (`TRA`, `HSR`, `Metro`, `✈ T1`, `✈ T2`) and colored line badges (`R`, `BL`, `G`, `O`, `Y`)
"""

from __future__ import annotations
from typing import Any, Dict, List, Optional, Set, Tuple

from .render_corridor import _normalize_stops
from .svg_primitives import (
    SvgCanvas,
    contrast_text_color,
    esc,
    estimate_text_width,
    fmt,
)

FACILITY_DEFS: Dict[str, Tuple[str, str]] = {
    "checkin": ("✈✓", "In-Town Check-in / 預辦登機"),
    "tax_refund": ("TAX", "Tax Refund / 退稅"),
    "lost_found": ("？", "Lost & Found / 遺失物處理"),
    "nursing": ("🤱", "Breastfeeding Rm. / 哺集乳室"),
    "accessible": ("♿", "Accessible / 無障礙"),
    "parking": ("P", "Park & Ride / 停車場"),
    "info": ("i", "Information / 服務台"),
}


def _draw_facility_chip(canvas: SvgCanvas, x: float, cy: float, fkey: str, layer: str = "stations") -> float:
    """Draw a compact rounded square facility icon chip (right-aligned from x going left or centered at x) and return width."""
    short, _ = FACILITY_DEFS.get(fkey, (fkey[:3].upper(), fkey))
    is_tax = short == "TAX"
    w = 22.0 if is_tax else 17.5
    h = 16.5
    fs = 6.8 if is_tax else 8.4
    canvas.add(
        layer,
        f'<rect x="{fmt(x - w / 2)}" y="{fmt(cy - h / 2)}" width="{fmt(w)}" height="{fmt(h)}" '
        f'rx="3.2" fill="#FFFFFF" stroke="#334155" stroke-width="1.3"/>'
        f'<text x="{fmt(x)}" y="{fmt(cy + fs * 0.36)}" text-anchor="middle" '
        f'font-size="{fmt(fs)}" font-weight="800" fill="#1E293B">{esc(short)}</text>',
    )
    return w


def _draw_construction_diamond(canvas: SvgCanvas, cx: float, cy: float, layer: str = "stations") -> None:
    r = 7.6
    canvas.add(
        layer,
        f'<polygon points="{fmt(cx)},{fmt(cy - r)} {fmt(cx + r)},{fmt(cy)} '
        f'{fmt(cx)},{fmt(cy + r)} {fmt(cx - r)},{fmt(cy)}" '
        f'fill="#FFFFFF" stroke="#94A3B8" stroke-width="1.4"/>'
        f'<path d="M {fmt(cx - 2.6)} {fmt(cy + 2.6)} L {fmt(cx)} {fmt(cy - 3.2)} L {fmt(cx + 2.6)} {fmt(cy + 2.6)} Z '
        f'M {fmt(cx - 3.6)} {fmt(cy + 3.0)} L {fmt(cx + 3.6)} {fmt(cy + 3.0)}" '
        f'fill="none" stroke="#64748B" stroke-width="1.2" stroke-linejoin="round"/>',
    )


def render_dual_spine(spec: Dict[str, Any], style: Dict[str, Any]) -> SvgCanvas:
    """Render a Taoyuan Airport MRT-style badge-centered dual/multi-track corridor poster."""
    meta = spec.get("meta") or {}
    title = meta.get("title", "Airport Express & Commuter Route Map")
    subtitle = meta.get("subtitle", "")
    operator_footer = meta.get("operator", "")
    legend_note = meta.get("footnote", meta.get("conditional_note", ""))

    stations: List[Dict[str, Any]] = spec.get("stations") or []
    services: List[Dict[str, Any]] = spec.get("services") or []
    if not services:
        services = [
            {
                "id": "commuter",
                "name": "Commuter",
                "sublabel": "普通車",
                "color": style.get("accent_color", "#0072CE"),
                "stops": [s["id"] for s in stations if not s.get("under_construction")],
            }
        ]

    # Separate physical track services (default: every service gets a track unless `virtual: true`,
    # which allows listing an extra legend row like "Airport-bound short-turn A1->A13" without a 3rd physical rail!)
    track_services = [sv for sv in services if not sv.get("virtual")]
    if not track_services:
        track_services = services[:1]
    svc_stops = {sv["id"]: _normalize_stops(sv) for sv in services}

    n_tracks = len(track_services)
    st_pitch = float(style.get("station_pitch", 40.0))
    track_w = float(style.get("track_width", 10.5))
    track_pitch = float(style.get("band_pitch", 18.0))
    header_bg = style.get("header_bg", "#4B4F54")
    header_text = style.get("header_text", "#FFFFFF")
    outer_bg = style.get("background", "#ECEFF1")
    card_bg = style.get("card_bg", "#FFFFFF")
    text_primary = style.get("text_primary", "#1E293B")
    text_secondary = style.get("text_secondary", "#475569")
    muted_color = style.get("muted_color", "#94A3B8")
    express_fill = style.get("express_badge_fill", "#D8C4EB")

    # Measure left (English + facilities) and right (CJK + multilingual + transfers) widths
    used_facilities: List[str] = []
    has_construction = False
    max_left_w = 155.0
    max_right_inner_w = 135.0
    max_transfer_col_w = 0.0

    for st in stations:
        if st.get("under_construction"):
            has_construction = True
        facs = st.get("facilities") or []
        for fk in facs:
            if fk not in used_facilities:
                used_facilities.append(fk)

        en_name = st.get("name_en") or (st.get("name_secondary") if not st.get("name_multilingual") else "") or ""
        cjk_name = st.get("name", st["id"])
        multi_sub = st.get("name_multilingual") or (st.get("name_secondary") if st.get("name_en") else "") or ""

        # If user supplied standard `name` (English) + `name_secondary` (CJK) without `name_en`, place `name` left & `name_secondary` right
        if not st.get("name_en") and st.get("name_secondary"):
            en_name = st.get("name", "")
            cjk_name = st.get("name_secondary", "")
            multi_sub = st.get("name_tertiary", "")

        fac_px = len(facs) * 21.0 + (8.0 if facs else 0.0) + (20.0 if st.get("under_construction") else 0.0)
        lw = estimate_text_width(en_name, 11.4, bold=True) + fac_px + 22.0
        max_left_w = max(max_left_w, lw)

        rw = max(
            estimate_text_width(cjk_name, 13.5, bold=True),
            estimate_text_width(multi_sub, 8.2),
        ) + 26.0
        max_right_inner_w = max(max_right_inner_w, rw)

        trs = st.get("transfers") or []
        if trs:
            row_w = 0.0
            max_row_w = 0.0
            for idx_t, t in enumerate(trs):
                if isinstance(t, dict):
                    sw_t = max(19.0, estimate_text_width(str(t.get("symbol", "")), 8.6, bold=True) + 8.0) if t.get("symbol") else 0.0
                    nw_t = max(
                        estimate_text_width(str(t.get("name", "")), 9.0, bold=True),
                        estimate_text_width(str(t.get("sublabel", "")), 7.2),
                    )
                    item_w = sw_t + nw_t + 18.0
                else:
                    item_w = estimate_text_width(str(t), 9.0, bold=True) + 20.0
                if idx_t > 0 and row_w + item_w > 305.0:
                    max_row_w = max(max_row_w, row_w)
                    row_w = item_w
                else:
                    row_w += item_w
            max_row_w = max(max_row_w, row_w)
            max_transfer_col_w = max(max_transfer_col_w, max_row_w + 16.0)

    spine_span = (n_tracks - 1) * track_pitch + track_w
    wide_pill_w = max(46.0, spine_span + 24.0)

    card_x = 24.0
    spine_cx = card_x + 18.0 + max_left_w + wide_pill_w * 0.5
    card_w = (spine_cx - card_x) + wide_pill_w * 0.5 + max_right_inner_w + 14.0

    transfer_col_x = card_x + card_w + 22.0
    right_outer_w = (max_transfer_col_w + 34.0) if max_transfer_col_w > 0 else 28.0
    canvas_w = max(640.0, card_x + card_w + right_outer_w)

    # Top header + legend heights
    banner_h = 74.0
    legend_rows = max(len(services), (len(used_facilities) + (1 if has_construction else 0) + 2) // 3, 2)
    legend_h = 28.0 + legend_rows * 24.0 + (16.0 if legend_note else 6.0)
    card_y = banner_h + legend_h + 10.0

    first_st_y = card_y + 34.0
    station_y: Dict[str, float] = {}
    y_acc = first_st_y
    for idx, st in enumerate(stations):
        station_y[st["id"]] = y_acc
        # Add extra vertical spacing after stations whose transfers wrap onto 2 rows
        n_trs = len(st.get("transfers") or [])
        y_acc += st_pitch + (14.0 if n_trs >= 4 else 0.0)

    last_st_y = station_y[stations[-1]["id"]] if stations else (first_st_y + 40.0)
    card_h = (last_st_y - card_y) + 36.0
    footer_brand_h = 34.0 if operator_footer else 18.0
    canvas_h = card_y + card_h + footer_brand_h

    style_with_bg = dict(style)
    style_with_bg["background"] = outer_bg
    canvas = SvgCanvas(canvas_w, canvas_h, style_with_bg, title=title)

    # ------------------------------------------------------------------
    # 1. DARK POSTER HEADER BANNER
    # ------------------------------------------------------------------
    canvas.add(
        "backdrop",
        f'<rect x="0" y="0" width="{fmt(canvas_w)}" height="{fmt(banner_h)}" fill="{esc(header_bg)}"/>',
    )
    canvas.add(
        "legend",
        f'<text x="{fmt(canvas_w * 0.5)}" y="34" text-anchor="middle" '
        f'font-size="22" font-weight="800" fill="{esc(header_text)}">{esc(title)}</text>',
    )
    if subtitle:
        canvas.add(
            "legend",
            f'<text x="{fmt(canvas_w * 0.5)}" y="56" text-anchor="middle" '
            f'font-size="13" font-weight="700" fill="#E2E8F0">{esc(subtitle)}</text>',
        )

    # ------------------------------------------------------------------
    # 2. TOP LEGEND BAR (Service Ribbons on Left + Facility Icons on Right)
    # ------------------------------------------------------------------
    leg_y0 = banner_h + 12.0
    canvas.add(
        "legend",
        f'<rect x="{fmt(card_x)}" y="{fmt(leg_y0)}" width="13" height="13" rx="2" fill="#334155"/>'
        f'<text x="{fmt(card_x + 6.5)}" y="{fmt(leg_y0 + 10)}" text-anchor="middle" font-size="9" font-weight="800" fill="#FFFFFF">?</text>'
        f'<text x="{fmt(card_x + 18)}" y="{fmt(leg_y0 + 10.5)}" font-size="10.5" font-weight="800" fill="{esc(text_primary)}">圖例 Legend</text>',
    )

    for si, sv in enumerate(services):
        ry = leg_y0 + 20.0 + si * 23.0
        scol = sv.get("color", "#0072CE")
        sname = sv.get("name", sv["id"])
        ssub = sv.get("sublabel", "")
        rule = sv.get("rule", sv.get("summary", ""))
        badge_txt = f"{ssub} {sname}".strip()
        bw = max(92.0, estimate_text_width(badge_txt, 8.8, bold=True) + 20.0)
        # Slanted speed-ribbon polygon (Taoyuan Metro style!)
        canvas.add(
            "legend",
            f'<g data-service-id="{esc(sv["id"])}">'
            f'<polygon points="{fmt(card_x)},{fmt(ry)} {fmt(card_x + bw - 8)},{fmt(ry)} '
            f'{fmt(card_x + bw)},{fmt(ry + 17)} {fmt(card_x)},{fmt(ry + 17)}" fill="{esc(scol)}"/>'
            f'<text x="{fmt(card_x + 6)}" y="{fmt(ry + 12)}" font-size="8.8" font-weight="800" '
            f'fill="{contrast_text_color(scol)}">{esc(badge_txt)}</text>'
            + (
                f'<text x="{fmt(card_x + bw + 8)}" y="{fmt(ry + 12.2)}" font-size="9.2" font-weight="700" '
                f'fill="{esc(text_primary)}">{esc(rule)}</text>'
                if rule
                else ""
            )
            + f'<line x1="{fmt(card_x)}" y1="{fmt(ry + 18.5)}" x2="{fmt(min(canvas_w * 0.54, card_x + bw + 210))}" '
            f'y2="{fmt(ry + 18.5)}" stroke="{esc(scol)}" stroke-width="1.2" opacity="0.65"/>'
            f"</g>",
        )

    if legend_note:
        ny = leg_y0 + 20.0 + len(services) * 23.0 + 9.0
        canvas.add(
            "legend",
            f'<text x="{fmt(card_x + 4)}" y="{fmt(ny)}" font-size="7.8" font-weight="600" fill="{esc(text_secondary)}">{esc(legend_note)}</text>',
        )

    # Right half of Top Legend: Facility & Under-Construction Icons
    fac_items: List[Tuple[str, str]] = [(fk, FACILITY_DEFS.get(fk, (fk, fk))[1]) for fk in used_facilities]
    if has_construction:
        fac_items.append(("__construction__", "Under Construction / 興建中車站"))

    fx0 = max(canvas_w * 0.55, card_x + 325.0)
    f_cols = 2 if (canvas_w - fx0) < 340 else 3
    f_col_w = max(115.0, (canvas_w - fx0 - 20.0) / f_cols)
    for fi, (fk, flbl) in enumerate(fac_items):
        fcx = fx0 + (fi % f_cols) * f_col_w + 11.0
        fcy = leg_y0 + 26.0 + (fi // f_cols) * 25.0
        if fk == "__construction__":
            _draw_construction_diamond(canvas, fcx, fcy, layer="legend")
        else:
            _draw_facility_chip(canvas, fcx, fcy, fk, layer="legend")
        # Split bilingual facility label onto 2 compact lines if '/' present
        if " / " in flbl:
            en_f, zh_f = flbl.split(" / ", 1)
            canvas.add(
                "legend",
                f'<text x="{fmt(fcx + 15)}" y="{fmt(fcy - 1)}" font-size="8.0" font-weight="700" fill="{esc(text_primary)}">{esc(zh_f)}</text>'
                f'<text x="{fmt(fcx + 15)}" y="{fmt(fcy + 8.5)}" font-size="7.2" fill="{esc(text_secondary)}">{esc(en_f)}</text>',
            )
        else:
            canvas.add(
                "legend",
                f'<text x="{fmt(fcx + 15)}" y="{fmt(fcy + 3)}" font-size="8.0" font-weight="700" fill="{esc(text_primary)}">{esc(flbl)}</text>',
            )

    # ------------------------------------------------------------------
    # 3. WHITE ROUNDED INNER CORRIDOR CARD
    # ------------------------------------------------------------------
    canvas.add(
        "backdrop",
        f'<rect x="{fmt(card_x)}" y="{fmt(card_y)}" width="{fmt(card_w)}" height="{fmt(card_h)}" '
        f'rx="18" fill="{esc(card_bg)}" stroke="#E2E8F0" stroke-width="1.2"/>',
    )

    # ------------------------------------------------------------------
    # 4. VERTICAL TRACK SPINE (Muted Construction Spine + Active Service Tracks)
    # ------------------------------------------------------------------
    track_x: Dict[str, float] = {}
    for ti, sv in enumerate(track_services):
        track_x[sv["id"]] = spine_cx - (n_tracks - 1) * track_pitch * 0.5 + ti * track_pitch

    st_index = {st["id"]: idx for idx, st in enumerate(stations)}

    # If leading or trailing stations are under construction, draw muted grey future track along primary track X
    if has_construction and stations:
        primary_tx = track_x[track_services[0]["id"]]
        canvas.add(
            "context",
            f'<line x1="{fmt(primary_tx)}" y1="{fmt(station_y[stations[0]["id"]])}" '
            f'x2="{fmt(primary_tx)}" y2="{fmt(station_y[stations[-1]["id"]])}" '
            f'stroke="#CBD5E1" stroke-width="{fmt(track_w)}" stroke-linecap="round"/>',
        )

    for sv in track_services:
        sv_id = sv["id"]
        scol = sv.get("color", "#0072CE")
        tx = track_x[sv_id]
        smap = svc_stops[sv_id]
        active_idxs = [
            st_index[sid]
            for sid in smap
            if sid in st_index and not stations[st_index[sid]].get("under_construction")
        ]
        if not active_idxs:
            continue
        y_start = station_y[stations[min(active_idxs)]["id"]]
        y_end = station_y[stations[max(active_idxs)]["id"]]
        canvas.add(
            "tracks",
            f'<line class="route-track" data-service-id="{esc(sv_id)}" '
            f'x1="{fmt(tx)}" y1="{fmt(y_start)}" x2="{fmt(tx)}" y2="{fmt(y_end)}" '
            f'stroke="{esc(scol)}" stroke-width="{fmt(track_w)}" stroke-linecap="round"/>',
        )

    # ------------------------------------------------------------------
    # 5. STATION BADGES, SPLIT MULTILINGUAL LABELS, FACILITIES & TRANSFERS
    # ------------------------------------------------------------------
    for st in stations:
        sid = st["id"]
        sy = station_y[sid]
        code = st.get("code", sid.upper())
        is_uc = bool(st.get("under_construction"))

        # Resolve left (English) vs right (Primary CJK + multilingual subtitle)
        if st.get("name_en"):
            left_name = st.get("name_en", "")
            right_name = st.get("name", sid)
            right_sub = st.get("name_multilingual", st.get("name_secondary", ""))
        elif st.get("name_secondary"):
            left_name = st.get("name", sid)
            right_name = st.get("name_secondary", "")
            right_sub = st.get("name_multilingual", st.get("name_tertiary", ""))
        else:
            left_name = st.get("name", sid)
            right_name = ""
            right_sub = ""

        stopping_track_svcs = [sv for sv in track_services if sid in svc_stops[sv["id"]]]

        # Determine badge geometry:
        #   - Express / multi-service stop -> WIDE stadium pill spanning across all stopping tracks!
        #   - Single-service (Commuter-only) stop -> COMPACT pill centered strictly on that service's track!
        if is_uc:
            bx_center = track_x[track_services[0]["id"]]
            bw = max(32.0, estimate_text_width(code, 9.8, bold=True) + 14.0)
            bh = 20.0
            canvas.add(
                "stations",
                f'<g class="station-node" data-station-id="{esc(sid)}">'
                f'<rect x="{fmt(bx_center - bw / 2)}" y="{fmt(sy - bh / 2)}" width="{fmt(bw)}" height="{fmt(bh)}" '
                f'rx="{fmt(bh / 2)}" fill="#CBD5E1" stroke="#FFFFFF" stroke-width="1.4"/>'
                f'<text x="{fmt(bx_center)}" y="{fmt(sy + 3.5)}" text-anchor="middle" '
                f'font-size="9.8" font-weight="800" fill="#FFFFFF">{esc(code)}</text>'
                f"</g>",
            )
            pill_left = bx_center - bw / 2
            pill_right = bx_center + bw / 2
        elif len(stopping_track_svcs) >= 2 or (len(stopping_track_svcs) == 1 and n_tracks == 1 and st.get("express")):
            xs_stop = [track_x[sv["id"]] for sv in stopping_track_svcs]
            bx_center = 0.5 * (min(xs_stop) + max(xs_stop))
            bw = max(wide_pill_w, (max(xs_stop) - min(xs_stop)) + track_w + 18.0, estimate_text_width(code, 12.0, bold=True) + 22.0)
            bh = 25.0
            exp_sv = stopping_track_svcs[-1]
            exp_col = exp_sv.get("color", "#8246AF")
            fill_c = st.get("badge_fill", express_fill)
            canvas.add(
                "stations",
                f'<g class="station-node" data-station-id="{esc(sid)}">'
                f'<rect x="{fmt(bx_center - bw / 2)}" y="{fmt(sy - bh / 2)}" width="{fmt(bw)}" height="{fmt(bh)}" '
                f'rx="{fmt(bh / 2)}" fill="{esc(fill_c)}" stroke="{esc(exp_col)}" stroke-width="2.4"/>'
                f'<text x="{fmt(bx_center)}" y="{fmt(sy + 4.3)}" text-anchor="middle" '
                f'font-size="12.2" font-weight="800" fill="#111827">{esc(code)}</text>'
                f"</g>",
            )
            pill_left = bx_center - bw / 2
            pill_right = bx_center + bw / 2
        else:
            sv0 = stopping_track_svcs[0] if stopping_track_svcs else track_services[0]
            bx_center = track_x[sv0["id"]]
            scol = sv0.get("color", "#0072CE")
            fs_c = 10.2 if len(code) <= 3 else 8.6
            bw = max(29.0, estimate_text_width(code, fs_c, bold=True) + 11.0)
            bh = 20.5
            # Keep compact pill clear of adjacent bypassing Express track!
            if n_tracks >= 2:
                max_bw = (track_pitch - track_w * 0.5 + bx_center - (bx_center - bw / 2))
                bw = min(bw, track_pitch * 1.75)
            canvas.add(
                "stations",
                f'<g class="station-node" data-station-id="{esc(sid)}">'
                f'<rect x="{fmt(bx_center - bw / 2)}" y="{fmt(sy - bh / 2)}" width="{fmt(bw)}" height="{fmt(bh)}" '
                f'rx="{fmt(bh / 2)}" fill="#FFFFFF" stroke="{esc(scol)}" stroke-width="2.2"/>'
                f'<text x="{fmt(bx_center)}" y="{fmt(sy + fs_c * 0.36)}" text-anchor="middle" '
                f'font-size="{fmt(fs_c)}" font-weight="800" fill="#111827">{esc(code)}</text>'
                f"</g>",
            )
            pill_left = bx_center - bw / 2
            pill_right = max(track_x.values()) + track_w * 0.5

        is_major = len(stopping_track_svcs) >= 2 and not is_uc
        lbl_col = muted_color if is_uc else text_primary
        sub_col = muted_color if is_uc else text_secondary

        # Left English station name + Facility icons
        lx_text = min(pill_left, min(track_x.values()) - track_w * 0.5) - 10.0
        en_fs = 11.6 if is_major else 10.8
        canvas.add(
            "labels",
            f'<text data-station-id="{esc(sid)}" x="{fmt(lx_text)}" y="{fmt(sy + 4.0)}" '
            f'text-anchor="end" font-size="{fmt(en_fs)}" font-weight="{"800" if is_major else "600"}" '
            f'fill="{esc(lbl_col)}">{esc(left_name)}</text>',
        )
        cur_fx = lx_text - estimate_text_width(left_name, en_fs, bold=is_major) - 14.0
        if is_uc:
            _draw_construction_diamond(canvas, cur_fx, sy)
            cur_fx -= 18.0
        for fk in reversed(st.get("facilities") or []):
            w_chip = _draw_facility_chip(canvas, cur_fx, sy, fk)
            cur_fx -= w_chip + 4.0

        # Right Primary CJK name + Multilingual subtitle
        rx_text = max(pill_right, max(track_x.values()) + track_w * 0.5) + 10.0
        if right_name:
            zh_fs = 14.0 if is_major else 12.6
            if right_sub:
                canvas.add(
                    "labels",
                    f'<g data-station-id="{esc(sid)}">'
                    f'<text x="{fmt(rx_text)}" y="{fmt(sy + 0.5)}" text-anchor="start" '
                    f'font-size="{fmt(zh_fs)}" font-weight="{"800" if is_major else "700"}" fill="{esc(lbl_col)}">{esc(right_name)}</text>'
                    f'<text x="{fmt(rx_text)}" y="{fmt(sy + 11.2)}" text-anchor="start" '
                    f'font-size="7.8" font-weight="600" fill="{esc(sub_col)}">{esc(right_sub)}</text>'
                    f"</g>",
                )
            else:
                canvas.add(
                    "labels",
                    f'<text data-station-id="{esc(sid)}" x="{fmt(rx_text)}" y="{fmt(sy + 4.5)}" '
                    f'text-anchor="start" font-size="{fmt(zh_fs)}" font-weight="{"800" if is_major else "700"}" '
                    f'fill="{esc(lbl_col)}">{esc(right_name)}</text>',
                )

        # Dotted horizontal transfer leader extending into right-hand external transfer column!
        trs = st.get("transfers") or []
        if trs:
            right_lbl_w = max(
                estimate_text_width(right_name, 14.0 if is_major else 12.6, bold=True),
                estimate_text_width(right_sub, 7.8),
            )
            dot_x1 = rx_text + right_lbl_w + 10.0
            dot_x2 = transfer_col_x - 6.0
            if dot_x2 > dot_x1 + 6.0:
                canvas.add(
                    "context",
                    f'<line x1="{fmt(dot_x1)}" y1="{fmt(sy)}" x2="{fmt(dot_x2)}" y2="{fmt(sy)}" '
                    f'stroke="#64748B" stroke-width="1.3" stroke-dasharray="2,3"/>',
                )
            tx_cur = transfer_col_x
            ty_cur = sy
            row_limit_x = canvas_w - 18.0
            for idx_tr, tr in enumerate(trs):
                if isinstance(tr, str):
                    tr = {"name": tr, "color": "#475569"}
                tsym = str(tr.get("symbol", "")).strip()
                tname = str(tr.get("name", "")).strip()
                tsub = str(tr.get("sublabel", "")).strip()
                tcol = tr.get("color", "#475569")
                tmode = str(tr.get("mode", "")).lower()

                est_item_w = (
                    (max(20.0, estimate_text_width(tsym, 9.0, bold=True) + 10.0) if tsym else 0.0)
                    + max(estimate_text_width(tname, 9.0, bold=True), estimate_text_width(tsub, 7.2))
                    + 16.0
                )
                if idx_tr > 0 and tx_cur + est_item_w > row_limit_x:
                    tx_cur = transfer_col_x
                    ty_cur += 21.0
                    # Draw subtle diagonal dotted branch from primary leader to wrapped transfer row
                    if dot_x2 > dot_x1 + 6.0:
                        mid_dx = 0.5 * (dot_x1 + dot_x2)
                        canvas.add(
                            "context",
                            f'<polyline points="{fmt(mid_dx)},{fmt(sy)} {fmt(mid_dx + 10)},{fmt(ty_cur)} {fmt(dot_x2)},{fmt(ty_cur)}" '
                            f'fill="none" stroke="#64748B" stroke-width="1.2" stroke-dasharray="2,3"/>',
                        )

                if tmode == "airport" or tsym.startswith("✈"):
                    disp_sym = tsym if tsym else "✈"
                    bw_t = max(36.0, estimate_text_width(disp_sym, 10.2, bold=True) + 12.0)
                    canvas.add(
                        "callouts",
                        f'<rect x="{fmt(tx_cur)}" y="{fmt(ty_cur - 12)}" width="{fmt(bw_t)}" height="24" rx="4.5" fill="#4B5563"/>'
                        f'<text x="{fmt(tx_cur + bw_t / 2)}" y="{fmt(ty_cur + 3.8)}" text-anchor="middle" '
                        f'font-size="10.2" font-weight="800" fill="#FFFFFF">{esc(disp_sym)}</text>',
                    )
                    tx_cur += bw_t + 6.0
                    if tname:
                        canvas.add(
                            "callouts",
                            f'<text x="{fmt(tx_cur)}" y="{fmt(ty_cur - 1)}" font-size="9.2" font-weight="800" fill="#334155">{esc(tname)}</text>'
                            + (
                                f'<text x="{fmt(tx_cur)}" y="{fmt(ty_cur + 9)}" font-size="7.4" fill="#64748B">{esc(tsub)}</text>'
                                if tsub
                                else ""
                            ),
                        )
                        tx_cur += max(estimate_text_width(tname, 9.2, bold=True), estimate_text_width(tsub, 7.4)) + 12.0
                else:
                    if tsym:
                        bw_t = max(19.0, estimate_text_width(tsym, 8.6, bold=True) + 8.0)
                        canvas.add(
                            "callouts",
                            f'<rect x="{fmt(tx_cur)}" y="{fmt(ty_cur - 9)}" width="{fmt(bw_t)}" height="18" rx="3.2" fill="{esc(tcol)}"/>'
                            f'<text x="{fmt(tx_cur + bw_t / 2)}" y="{fmt(ty_cur + 3.1)}" text-anchor="middle" '
                            f'font-size="8.6" font-weight="800" fill="{contrast_text_color(tcol)}">{esc(tsym)}</text>',
                        )
                        tx_cur += bw_t + 4.5
                    if tname:
                        canvas.add(
                            "callouts",
                            f'<text x="{fmt(tx_cur)}" y="{fmt(ty_cur - (1.0 if tsub else -3.2))}" '
                            f'font-size="8.6" font-weight="700" fill="#334155">{esc(tname)}</text>'
                            + (
                                f'<text x="{fmt(tx_cur)}" y="{fmt(ty_cur + 8.2)}" font-size="7.0" fill="#64748B">{esc(tsub)}</text>'
                                if tsub
                                else ""
                            ),
                        )
                        tx_cur += max(estimate_text_width(tname, 8.6, bold=True), estimate_text_width(tsub, 7.0)) + 10.0

    # Bottom-right operator signature
    if operator_footer:
        canvas.add(
            "legend",
            f'<text x="{fmt(canvas_w - 22)}" y="{fmt(canvas_h - 11)}" text-anchor="end" '
            f'font-size="9.6" font-weight="800" fill="#334155">{esc(operator_footer)}</text>',
        )

    return canvas
