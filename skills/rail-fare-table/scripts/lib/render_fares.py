"""Three deterministic vector fare-table layout engines for `rail-fare-table`.

1. ticket_machine_board   — Japanese overhead ticket-machine fare board (運賃表)
2. zone_matrix            — International zone fare & daily/weekly cap matrix (TfL / VBB / SBB / MTR)
3. distance_surcharge_table — Shinkansen / Limited Express Base + Surcharge + Pass comparison table
"""

from __future__ import annotations
from typing import Any, Dict, List

from .svg_core import SvgCanvas, contrast_text, esc, estimate_text_width, fmt, sanitize_color

PRESETS: Dict[str, Dict[str, str]] = {
    "jr_east": {"header_bg": "#008803", "accent": "#008803", "bg": "#FFFFFF", "band_bg": "#F0FDF4"},
    "jr_west": {"header_bg": "#0072BC", "accent": "#0072BC", "bg": "#FFFFFF", "band_bg": "#EFF6FF"},
    "jr_central": {"header_bg": "#F97316", "accent": "#EA580C", "bg": "#FFFFFF", "band_bg": "#FFF7ED"},
    "tokyo_metro": {"header_bg": "#00A4DB", "accent": "#0072BC", "bg": "#FFFFFF", "band_bg": "#F0F9FF"},
    "osaka_metro": {"header_bg": "#1E293B", "accent": "#E5171F", "bg": "#FFFFFF", "band_bg": "#F8FAFC"},
    "hankyu": {"header_bg": "#7B1E3A", "accent": "#7B1E3A", "bg": "#FFFDF9", "band_bg": "#FDF2F8"},
    "nankai": {"header_bg": "#005BAC", "accent": "#E85A17", "bg": "#FFFFFF", "band_bg": "#EFF6FF"},
    "kintetsu": {"header_bg": "#C8102E", "accent": "#C8102E", "bg": "#FFFFFF", "band_bg": "#FEF2F2"},
    "tfl_london": {"header_bg": "#0019A8", "accent": "#DC241F", "bg": "#FFFFFF", "band_bg": "#F8FAFC"},
    "berlin_vbb": {"header_bg": "#E30613", "accent": "#006F3C", "bg": "#FFFFFF", "band_bg": "#F8FAFC"},
    "sbb_swiss": {"header_bg": "#EB0000", "accent": "#1E293B", "bg": "#FFFFFF", "band_bg": "#F8FAFC"},
    "hk_mtr": {"header_bg": "#AC1E2D", "accent": "#003C71", "bg": "#FFFFFF", "band_bg": "#F8FAFC"},
}

LAYOUT_TYPES = ("ticket_machine_board", "zone_matrix", "distance_surcharge_table")


def resolve_style(spec: Dict[str, Any]) -> Dict[str, str]:
    raw_style = spec.get("style") or {}
    preset_name = str(raw_style.get("preset", "jr_east"))
    base = dict(PRESETS.get(preset_name, PRESETS["jr_east"]))
    base["preset"] = preset_name
    base["layout_type"] = str((spec.get("layout") or {}).get("type", "ticket_machine_board"))
    for k in ("header_bg", "accent", "bg", "band_bg"):
        if raw_style.get(k):
            base[k] = sanitize_color(raw_style[k], base[k])
    return base


def render_fare_table(spec: Dict[str, Any], style: Dict[str, str]) -> SvgCanvas:
    ltype = style["layout_type"]
    if ltype == "zone_matrix":
        return _render_zone_matrix(spec, style)
    if ltype == "distance_surcharge_table":
        return _render_distance_surcharge_table(spec, style)
    return _render_ticket_machine_board(spec, style)


def _draw_header(canvas: SvgCanvas, width: float, header_h: float, meta: Dict[str, Any], style: Dict[str, str]) -> None:
    hbg = style["header_bg"]
    htx = contrast_text(hbg)
    sub_tx = "#E2E8F0" if htx == "#FFFFFF" else "#334155"
    canvas.add(f'<rect x="0" y="0" width="{fmt(width)}" height="{fmt(header_h)}" fill="{esc(hbg)}"/>')
    right_bits = [x for x in (meta.get("origin"), meta.get("effective_date")) if x]
    badge_txt = " · ".join(str(x) for x in right_bits)
    bw = (estimate_text_width(badge_txt, 11.5, bold=True) + 28.0) if badge_txt else 0.0
    title_str = meta.get("title", "Fare Table")
    subtitle = meta.get("subtitle", "")
    avail_title_w = width - bw - 80.0
    title_fs = 21.0
    est_tw = estimate_text_width(title_str, title_fs, bold=True) * 1.24
    if est_tw > avail_title_w and est_tw > 0:
        title_fs = max(13.5, title_fs * (avail_title_w / est_tw))

    canvas.add(
        f'<text x="26" y="{fmt(34.0 if subtitle else 42.0)}" font-size="{fmt(title_fs)}" font-weight="800" fill="{htx}">{esc(title_str)}</text>'
    )
    if subtitle:
        canvas.add(
            f'<text x="26" y="56" font-size="12" font-weight="500" fill="{sub_tx}">{esc(subtitle)}</text>'
        )
    if badge_txt:
        bx = width - bw - 24.0
        canvas.add(
            f'<rect x="{fmt(bx)}" y="20" width="{fmt(bw)}" height="30" rx="15" fill="#FFFFFF" fill-opacity="0.18" stroke="#FFFFFF" stroke-opacity="0.45"/>'
            f'<text x="{fmt(bx + bw * 0.5)}" y="39" text-anchor="middle" font-size="11.5" font-weight="700" fill="{htx}">{esc(badge_txt)}</text>'
        )


def _render_ticket_machine_board(spec: Dict[str, Any], style: Dict[str, str]) -> SvgCanvas:
    meta = spec.get("meta") or {}
    corridors: List[Dict[str, Any]] = spec.get("corridors") or []
    currency = meta.get("currency", "¥")
    notes: List[str] = meta.get("footnotes") or []

    n_cols = max(1, len(corridors))
    col_w = 270.0
    gap = 18.0
    pad = 24.0
    header_h = 72.0
    row_h = 40.0
    max_rows = max((len(c.get("stations") or []) for c in corridors), default=1)
    footer_h = 34.0 + len(notes) * 18.0

    width = max(720.0, pad * 2 + n_cols * col_w + (n_cols - 1) * gap)
    height = header_h + 24.0 + 42.0 + max_rows * row_h + 28.0 + footer_h

    canvas = SvgCanvas(width, height, bg=style["bg"], title=meta.get("title", "Fare Board"))
    _draw_header(canvas, width, header_h, meta, style)

    # Origin banner ("当駅 / Departing From")
    origin_name = meta.get("origin", "Origin Station")
    top_y = header_h + 18.0

    for ci, corr in enumerate(corridors):
        cx = pad + ci * (col_w + gap)
        lcol = sanitize_color(corr.get("color"), style["accent"])
        ltx = contrast_text(lcol)
        st_list: List[Dict[str, Any]] = corr.get("stations") or []
        card_h = 42.0 + len(st_list) * row_h + 10.0

        # Corridor card frame
        canvas.add(
            f'<rect x="{fmt(cx)}" y="{fmt(top_y)}" width="{fmt(col_w)}" height="{fmt(card_h)}" '
            f'rx="8" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.2"/>'
        )
        # Corridor line header bar
        canvas.add(
            f'<path d="M {fmt(cx)} {fmt(top_y + 8)} Q {fmt(cx)} {fmt(top_y)} {fmt(cx + 8)} {fmt(top_y)} '
            f'L {fmt(cx + col_w - 8)} {fmt(top_y)} Q {fmt(cx + col_w)} {fmt(top_y)} {fmt(cx + col_w)} {fmt(top_y + 8)} '
            f'L {fmt(cx + col_w)} {fmt(top_y + 38)} L {fmt(cx)} {fmt(top_y + 38)} Z" fill="{esc(lcol)}"/>'
        )
        cname = corr.get("name", f"Line {ci + 1}")
        cdir = corr.get("direction", "")
        canvas.add(
            f'<text x="{fmt(cx + 12)}" y="{fmt(top_y + 18)}" font-size="12.5" font-weight="800" fill="{ltx}">{esc(cname)}</text>'
        )
        if cdir:
            canvas.add(
                f'<text x="{fmt(cx + 12)}" y="{fmt(top_y + 32)}" font-size="9.5" font-weight="600" fill="{ltx}" opacity="0.88">{esc(cdir)}</text>'
            )

        # Spine track inside corridor card
        spine_x = cx + 18.0
        if st_list:
            y_first = top_y + 42.0 + row_h * 0.5
            y_last = top_y + 42.0 + (len(st_list) - 1) * row_h + row_h * 0.5
            canvas.add(
                f'<line x1="{fmt(spine_x)}" y1="{fmt(y_first)}" x2="{fmt(spine_x)}" y2="{fmt(y_last)}" '
                f'stroke="{esc(lcol)}" stroke-width="4.5" stroke-linecap="round"/>'
            )

        for si, st in enumerate(st_list):
            ry = top_y + 42.0 + si * row_h
            cy = ry + row_h * 0.5
            if si % 2 == 1:
                canvas.add(
                    f'<rect x="{fmt(cx + 1)}" y="{fmt(ry)}" width="{fmt(col_w - 2)}" height="{fmt(row_h)}" fill="#F8FAFC"/>'
                )
            # Station dot on spine
            is_origin = bool(st.get("is_origin"))
            if is_origin:
                canvas.add(
                    f'<circle cx="{fmt(spine_x)}" cy="{fmt(cy)}" r="6.2" fill="#DC2626" stroke="#FFFFFF" stroke-width="2"/>'
                )
            else:
                canvas.add(
                    f'<circle cx="{fmt(spine_x)}" cy="{fmt(cy)}" r="4.5" fill="#FFFFFF" stroke="{esc(lcol)}" stroke-width="2.2"/>'
                )

            sname = st.get("name", "")
            ssec = st.get("name_secondary", "")
            scode = st.get("code", "")
            name_x = cx + 32.0
            if scode:
                canvas.add(
                    f'<rect x="{fmt(name_x)}" y="{fmt(cy - 8.5)}" width="28" height="17" rx="3.5" fill="{esc(lcol)}"/>'
                    f'<text x="{fmt(name_x + 14)}" y="{fmt(cy + 3.2)}" text-anchor="middle" font-size="8.2" font-weight="800" fill="{ltx}">{esc(scode)}</text>'
                )
                name_x += 34.0

            if ssec:
                canvas.add(
                    f'<text x="{fmt(name_x)}" y="{fmt(cy - 1.5)}" font-size="11.5" font-weight="700" fill="#0F172A">{esc(sname)}</text>'
                    f'<text x="{fmt(name_x)}" y="{fmt(cy + 10.5)}" font-size="8.6" font-weight="500" fill="#64748B">{esc(ssec)}</text>'
                )
            else:
                canvas.add(
                    f'<text x="{fmt(name_x)}" y="{fmt(cy + 4.0)}" font-size="11.8" font-weight="700" fill="#0F172A">{esc(sname)}</text>'
                )

            # Fare pill on right side
            if is_origin:
                canvas.add(
                    f'<rect x="{fmt(cx + col_w - 64)}" y="{fmt(cy - 11)}" width="54" height="22" rx="11" fill="#DC2626"/>'
                    f'<text x="{fmt(cx + col_w - 37)}" y="{fmt(cy + 3.5)}" text-anchor="middle" font-size="9.5" font-weight="800" fill="#FFFFFF">HERE</text>'
                )
            else:
                adult = st.get("adult")
                ic = st.get("ic")
                child = st.get("child")
                pill_x = cx + col_w - 76.0
                if adult is not None:
                    canvas.add(
                        f'<rect x="{fmt(pill_x)}" y="{fmt(cy - 13)}" width="66" height="26" rx="5" fill="#1E293B"/>'
                        f'<text x="{fmt(pill_x + 33)}" y="{fmt(cy + (1.0 if (ic is not None or child is not None) else 4.5))}" '
                        f'text-anchor="middle" font-size="12.2" font-weight="800" fill="#FFFFFF">{esc(currency)}{esc(adult)}</text>'
                    )
                    sub_fare = f"IC {currency}{ic}" if ic is not None else (f"Child {currency}{child}" if child is not None else "")
                    if sub_fare:
                        canvas.add(
                            f'<text x="{fmt(pill_x + 33)}" y="{fmt(cy + 10.2)}" text-anchor="middle" font-size="7.6" font-weight="600" fill="#93C5FD">{esc(sub_fare)}</text>'
                        )

    # Footer footnotes
    fy = height - footer_h + 12.0
    canvas.add(f'<line x1="24" y1="{fmt(fy - 10)}" x2="{fmt(width - 24)}" y2="{fmt(fy - 10)}" stroke="#CBD5E1" stroke-width="1"/>')
    for ni, note in enumerate(notes):
        canvas.add(
            f'<text x="26" y="{fmt(fy + 8 + ni * 18)}" font-size="10" font-weight="500" fill="#475569">{esc(note)}</text>'
        )
    return canvas


def _render_zone_matrix(spec: Dict[str, Any], style: Dict[str, str]) -> SvgCanvas:
    meta = spec.get("meta") or {}
    columns: List[Dict[str, Any]] = spec.get("columns") or []
    rows: List[Dict[str, Any]] = spec.get("rows") or []
    notes: List[str] = meta.get("footnotes") or []

    pad = 24.0
    header_h = 72.0
    label_col_w = 210.0
    val_col_w = 128.0
    row_h = 38.0
    tbl_head_h = 44.0
    footer_h = 30.0 + len(notes) * 18.0

    width = max(860.0, pad * 2 + label_col_w + len(columns) * val_col_w)
    if len(columns) > 0:
        val_col_w = (width - 2 * pad - label_col_w) / len(columns)
    height = header_h + 24.0 + tbl_head_h + len(rows) * row_h + 24.0 + footer_h

    canvas = SvgCanvas(width, height, bg=style["bg"], title=meta.get("title", "Zone Fare Matrix"))
    _draw_header(canvas, width, header_h, meta, style)

    ty = header_h + 20.0
    tbl_w = width - 2 * pad
    # Table header row
    canvas.add(f'<rect x="{fmt(pad)}" y="{fmt(ty)}" width="{fmt(tbl_w)}" height="{fmt(tbl_head_h)}" rx="6" fill="#1E293B"/>')
    canvas.add(
        f'<text x="{fmt(pad + 14)}" y="{fmt(ty + 26)}" font-size="12" font-weight="800" fill="#FFFFFF">{esc(meta.get("row_header", "Fare Zone"))}</text>'
    )
    for ci, col in enumerate(columns):
        cx = pad + label_col_w + ci * val_col_w
        if col.get("highlight"):
            canvas.add(f'<rect x="{fmt(cx)}" y="{fmt(ty)}" width="{fmt(val_col_w)}" height="{fmt(tbl_head_h)}" fill="{esc(style["accent"])}"/>')
        cname = col.get("label", col.get("id", ""))
        csub = col.get("sublabel", "")
        canvas.add(
            f'<text x="{fmt(cx + val_col_w * 0.5)}" y="{fmt(ty + (19 if csub else 26))}" text-anchor="middle" font-size="11.5" font-weight="800" fill="#FFFFFF">{esc(cname)}</text>'
        )
        if csub:
            canvas.add(
                f'<text x="{fmt(cx + val_col_w * 0.5)}" y="{fmt(ty + 34)}" text-anchor="middle" font-size="8.8" font-weight="600" fill="#E2E8F0">{esc(csub)}</text>'
            )

    for ri, row in enumerate(rows):
        ry = ty + tbl_head_h + ri * row_h
        bg_row = "#F8FAFC" if ri % 2 == 1 else "#FFFFFF"
        canvas.add(
            f'<rect x="{fmt(pad)}" y="{fmt(ry)}" width="{fmt(tbl_w)}" height="{fmt(row_h)}" fill="{bg_row}" stroke="#E2E8F0" stroke-width="0.9"/>'
        )
        zcol = sanitize_color(row.get("color"), style["accent"])
        canvas.add(f'<rect x="{fmt(pad)}" y="{fmt(ry)}" width="6" height="{fmt(row_h)}" fill="{esc(zcol)}"/>')
        canvas.add(
            f'<text x="{fmt(pad + 16)}" y="{fmt(ry + 23)}" font-size="12" font-weight="700" fill="#0F172A">{esc(row.get("label", ""))}</text>'
        )
        vals = row.get("values") or {}
        for ci, col in enumerate(columns):
            cx = pad + label_col_w + ci * val_col_w
            cid = str(col.get("id", ci))
            v_str = str(vals.get(cid, "—"))
            is_hl = bool(col.get("highlight"))
            if is_hl:
                canvas.add(f'<rect x="{fmt(cx + 1)}" y="{fmt(ry + 1)}" width="{fmt(val_col_w - 2)}" height="{fmt(row_h - 2)}" fill="{esc(style["band_bg"])}"/>')
            canvas.add(
                f'<text x="{fmt(cx + val_col_w * 0.5)}" y="{fmt(ry + 23)}" text-anchor="middle" '
                f'font-size="12.2" font-weight="{"800" if is_hl else "600"}" fill="{"#0F172A" if is_hl else "#334155"}">{esc(v_str)}</text>'
            )

    fy = height - footer_h + 10.0
    for ni, note in enumerate(notes):
        canvas.add(f'<text x="{fmt(pad)}" y="{fmt(fy + 8 + ni * 18)}" font-size="10" fill="#475569">{esc(note)}</text>')
    return canvas


def _render_distance_surcharge_table(spec: Dict[str, Any], style: Dict[str, str]) -> SvgCanvas:
    meta = spec.get("meta") or {}
    destinations: List[Dict[str, Any]] = spec.get("destinations") or []
    currency = meta.get("currency", "¥")
    notes: List[str] = meta.get("footnotes") or []

    # Build normalized columns for Shinkansen / Ltd Exp fare breakdown
    cols = [
        {"id": "km", "label": "Distance", "sublabel": "営業キロ"},
        {"id": "base_fare", "label": "Base Fare", "sublabel": "乗車券"},
        {"id": "non_reserved", "label": "Non-Reserved", "sublabel": "自由席合計"},
        {"id": "reserved", "label": "Reserved", "sublabel": "指定席合計", "highlight": True},
        {"id": "green", "label": "Green Car", "sublabel": "グリーン車"},
        {"id": "time", "label": "Fastest", "sublabel": "所要時間"},
    ]
    rows: List[Dict[str, Any]] = []
    for d in destinations:
        base_f = d.get("base_fare")
        nr_tot = d.get("non_reserved_total")
        res_tot = d.get("reserved_total")
        gr_tot = d.get("green_total")
        label = d.get("name", "")
        if d.get("name_secondary"):
            label = f"{label} ({d['name_secondary']})"
        rows.append(
            {
                "label": label,
                "color": d.get("color", style["accent"]),
                "values": {
                    "km": f"{d['km']} km" if d.get("km") is not None else "—",
                    "base_fare": f"{currency}{base_f:,}" if isinstance(base_f, (int, float)) else str(base_f or "—"),
                    "non_reserved": f"{currency}{nr_tot:,}" if isinstance(nr_tot, (int, float)) else str(nr_tot or "—"),
                    "reserved": f"{currency}{res_tot:,}" if isinstance(res_tot, (int, float)) else str(res_tot or "—"),
                    "green": f"{currency}{gr_tot:,}" if isinstance(gr_tot, (int, float)) else str(gr_tot or "—"),
                    "time": str(d.get("time", "—")),
                },
            }
        )

    adapted_spec = {
        "meta": {**meta, "row_header": meta.get("row_header", "Destination")},
        "columns": cols,
        "rows": rows,
    }
    return _render_zone_matrix(adapted_spec, style)
