"""Three deterministic vector railway signage layout engines for `rail-signage`.

1. station_nameplate — Authentic station platform nameplates (駅名標, TfL Roundel, NYC Vignelli, HK MTR)
2. train_formation   — Platform train consist & car-boarding position chart (編成表・乗車位置案内)
3. wayfinding_sign   — Overhead concourse & platform directional signage (案内サイン)
"""

from __future__ import annotations
from typing import Any, Dict, List

from .svg_core import SvgCanvas, contrast_text, esc, estimate_text_width, fmt, sanitize_color

PRESETS: Dict[str, Dict[str, str]] = {
    "jr_east": {"band_color": "#008803", "line_color": "#9ACD32", "bg": "#FFFFFF", "text": "#111827"},
    "jr_west": {"band_color": "#0072BC", "line_color": "#0072BC", "bg": "#FFFFFF", "text": "#111827"},
    "jr_central": {"band_color": "#F97316", "line_color": "#F97316", "bg": "#FFFFFF", "text": "#111827"},
    "tokyo_metro": {"band_color": "#F39700", "line_color": "#F39700", "bg": "#FFFFFF", "text": "#111827"},
    "hankyu": {"band_color": "#7B1E3A", "line_color": "#7B1E3A", "bg": "#FFFDF9", "text": "#3B0A18"},
    "tfl_roundel": {"band_color": "#0019A8", "line_color": "#DC241F", "bg": "#FFFFFF", "text": "#FFFFFF"},
    "nyc_vignelli": {"band_color": "#111827", "line_color": "#0039A6", "bg": "#0F172A", "text": "#FFFFFF"},
    "hk_mtr": {"band_color": "#AC1E2D", "line_color": "#AC1E2D", "bg": "#991B1B", "text": "#FFFFFF"},
    "shinkansen": {"band_color": "#0072BC", "line_color": "#0072BC", "bg": "#FFFFFF", "text": "#0F172A"},
    "dark_wayfinding": {"band_color": "#1E293B", "line_color": "#F59E0B", "bg": "#0F172A", "text": "#F8FAFC"},
}

LAYOUT_TYPES = ("station_nameplate", "train_formation", "wayfinding_sign")

CAR_TYPE_COLORS: Dict[str, tuple[str, str]] = {
    "non_reserved": ("#2563EB", "Non-Res / 自由席"),
    "reserved": ("#059669", "Reserved / 指定席"),
    "green": ("#B45309", "Green Car / グリーン"),
    "gran_class": ("#7C2D12", "GranClass"),
    "women_only": ("#EC4899", "Women Only / 女性専用"),
    "accessible": ("#0284C7", "Wheelchair / ♿"),
    "standard": ("#475569", "Standard / 普通車"),
    "quiet": ("#6D28D9", "Quiet Car"),
}


def resolve_style(spec: Dict[str, Any]) -> Dict[str, str]:
    raw_style = spec.get("style") or {}
    preset_name = str(raw_style.get("preset", "jr_east"))
    base = dict(PRESETS.get(preset_name, PRESETS["jr_east"]))
    base["preset"] = preset_name
    base["layout_type"] = str((spec.get("layout") or {}).get("type", "station_nameplate"))
    for k in ("band_color", "line_color", "bg", "text"):
        if raw_style.get(k):
            base[k] = sanitize_color(raw_style[k], base[k])
    return base


def render_signage(spec: Dict[str, Any], style: Dict[str, str]) -> SvgCanvas:
    ltype = style["layout_type"]
    if ltype == "train_formation":
        return _render_train_formation(spec, style)
    if ltype == "wayfinding_sign":
        return _render_wayfinding_sign(spec, style)
    return _render_station_nameplate(spec, style)


def _render_station_nameplate(spec: Dict[str, Any], style: Dict[str, str]) -> SvgCanvas:
    st = spec.get("station") or {}
    preset = style["preset"]
    name = st.get("name", "Station")
    kana = st.get("kana", "")
    name_en = st.get("name_en", "")
    code = st.get("code", "")
    tlc = st.get("three_letter_code", "")
    prev_st = st.get("prev") or {}
    next_st = st.get("next") or {}

    if preset == "tfl_roundel":
        w, h = 720.0, 420.0
        canvas = SvgCanvas(w, h, bg="#FFFFFF", title=f"{name} Roundel")
        cx, cy = w * 0.5, h * 0.5
        ring_col = style["line_color"]
        bar_col = style["band_color"]
        canvas.add(f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="142" fill="none" stroke="{esc(ring_col)}" stroke-width="50"/>')
        bar_w = max(460.0, estimate_text_width(name.upper(), 44.0, bold=True) + 72.0)
        bar_w = min(w - 40.0, bar_w)
        canvas.add(f'<rect x="{fmt(cx - bar_w * 0.5)}" y="{fmt(cy - 38)}" width="{fmt(bar_w)}" height="76" rx="4" fill="{esc(bar_col)}"/>')
        canvas.add(
            f'<text x="{fmt(cx)}" y="{fmt(cy + 15)}" text-anchor="middle" font-size="42" font-weight="800" letter-spacing="1.5" fill="#FFFFFF">{esc(name.upper())}</text>'
        )
        return canvas

    if preset == "nyc_vignelli":
        w, h = 840.0, 260.0
        canvas = SvgCanvas(w, h, bg="#0B0F19", title=f"{name} Subway Sign")
        canvas.add(f'<rect x="16" y="16" width="{fmt(w - 32)}" height="{fmt(h - 32)}" rx="6" fill="#0B0F19" stroke="#334155" stroke-width="2"/>')
        canvas.add(f'<line x1="36" y1="62" x2="{fmt(w - 36)}" y2="62" stroke="#FFFFFF" stroke-width="3.5"/>')
        canvas.add(f'<text x="40" y="130" font-size="52" font-weight="800" letter-spacing="-0.5" fill="#FFFFFF">{esc(name)}</text>')
        bullets = st.get("lines") or []
        bx = 64.0
        for b in bullets:
            bcol = sanitize_color(b.get("color"), "#0039A6")
            bsym = b.get("symbol", "")
            btx = contrast_text(bcol)
            canvas.add(f'<circle cx="{fmt(bx)}" cy="192" r="24" fill="{esc(bcol)}"/>')
            canvas.add(f'<text x="{fmt(bx)}" y="201" text-anchor="middle" font-size="26" font-weight="800" fill="{btx}">{esc(bsym)}</text>')
            bx += 58.0
        if name_en:
            canvas.add(f'<text x="{fmt(w - 40)}" y="200" text-anchor="end" font-size="18" font-weight="600" fill="#CBD5E1">{esc(name_en)}</text>')
        return canvas

    if preset == "hk_mtr":
        w, h = 820.0, 280.0
        bg_c = style["band_color"]
        canvas = SvgCanvas(w, h, bg=bg_c, title=f"{name} MTR Sign")
        # Subtle mosaic grid texture
        for gx in range(0, int(w), 28):
            canvas.add(f'<line x1="{gx}" y1="0" x2="{gx}" y2="{int(h)}" stroke="#FFFFFF" stroke-opacity="0.08" stroke-width="1"/>')
        for gy in range(0, int(h), 28):
            canvas.add(f'<line x1="0" y1="{gy}" x2="{int(w)}" y2="{gy}" stroke="#FFFFFF" stroke-opacity="0.08" stroke-width="1"/>')
        canvas.add(f'<text x="{fmt(w * 0.5)}" y="132" text-anchor="middle" font-size="68" font-weight="800" letter-spacing="12" fill="#FFFFFF">{esc(name)}</text>')
        if name_en:
            canvas.add(f'<text x="{fmt(w * 0.5)}" y="198" text-anchor="middle" font-size="34" font-weight="700" letter-spacing="1.5" fill="#FFFFFF">{esc(name_en)}</text>')
        return canvas

    # Default: Authentic Japanese Platform Nameplate (JR East / JR West / JR Central / Tokyo Metro / Hankyu)
    w, h = 860.0, 340.0
    canvas = SvgCanvas(w, h, bg=style["bg"], title=f"{name} 駅名標")
    band_col = style["band_color"]
    line_col = style["line_color"]
    tx_col = style["text"]

    # Outer metal frame
    canvas.add(f'<rect x="10" y="10" width="{fmt(w - 20)}" height="{fmt(h - 20)}" rx="12" fill="{esc(style["bg"])}" stroke="#CBD5E1" stroke-width="3"/>')

    # Station code + optional 3-letter code badge (top-left of main station name)
    cx = w * 0.5
    if code:
        bx = 42.0
        by = 36.0
        canvas.add(
            f'<rect x="{fmt(bx)}" y="{fmt(by)}" width="70" height="70" rx="8" fill="#FFFFFF" stroke="{esc(line_col)}" stroke-width="5.5"/>'
        )
        m_pre = "".join(ch for ch in code if ch.isalpha())
        m_num = "".join(ch for ch in code if ch.isdigit() or ch == "-")
        if m_pre and m_num:
            canvas.add(
                f'<text x="{fmt(bx + 35)}" y="{fmt(by + 26)}" text-anchor="middle" font-size="18" font-weight="800" fill="#111827">{esc(m_pre)}</text>'
                f'<text x="{fmt(bx + 35)}" y="{fmt(by + 56)}" text-anchor="middle" font-size="28" font-weight="900" fill="#111827">{esc(m_num)}</text>'
            )
        else:
            canvas.add(
                f'<text x="{fmt(bx + 35)}" y="{fmt(by + 44)}" text-anchor="middle" font-size="22" font-weight="900" fill="#111827">{esc(code)}</text>'
            )
        if tlc:
            canvas.add(
                f'<rect x="{fmt(bx)}" y="{fmt(by + 76)}" width="70" height="24" rx="4" fill="#111827"/>'
                f'<text x="{fmt(bx + 35)}" y="{fmt(by + 93)}" text-anchor="middle" font-size="14" font-weight="800" letter-spacing="1.2" fill="#FFFFFF">{esc(tlc)}</text>'
            )

    # Center Main Station Name (Kanji + Kana + English)
    canvas.add(
        f'<text x="{fmt(cx)}" y="114" text-anchor="middle" font-size="64" font-weight="900" letter-spacing="8" fill="{esc(tx_col)}">{esc(name)}</text>'
    )
    if kana:
        canvas.add(
            f'<text x="{fmt(cx)}" y="150" text-anchor="middle" font-size="21" font-weight="700" letter-spacing="4" fill="#334155">{esc(kana)}</text>'
        )
    if name_en:
        canvas.add(
            f'<text x="{fmt(cx)}" y="182" text-anchor="middle" font-size="20" font-weight="700" fill="#475569">{esc(name_en)}</text>'
        )

    # Bottom operator color band with directional chevrons & center line square
    band_y = 208.0
    band_h = 44.0
    canvas.add(f'<rect x="12" y="{fmt(band_y)}" width="{fmt(w - 24)}" height="{fmt(band_h)}" fill="{esc(band_col)}"/>')
    # Center line-color indicator square
    canvas.add(
        f'<rect x="{fmt(cx - 22)}" y="{fmt(band_y)}" width="44" height="{fmt(band_h)}" fill="{esc(line_col)}" stroke="#FFFFFF" stroke-width="3"/>'
    )
    # Previous / Next stations
    if prev_st.get("name"):
        canvas.add(
            f'<polygon points="34,{fmt(band_y + 22)} 58,{fmt(band_y + 10)} 58,{fmt(band_y + 34)}" fill="#FFFFFF"/>'
            f'<text x="72" y="{fmt(band_y + 29)}" font-size="21" font-weight="800" fill="#FFFFFF">{esc(prev_st["name"])}</text>'
        )
        if prev_st.get("name_en"):
            canvas.add(f'<text x="72" y="{fmt(band_y + 68)}" font-size="14" font-weight="600" fill="#475569">{esc(prev_st["name_en"])}</text>')
    if next_st.get("name"):
        canvas.add(
            f'<polygon points="{fmt(w - 34)},{fmt(band_y + 22)} {fmt(w - 58)},{fmt(band_y + 10)} {fmt(w - 58)},{fmt(band_y + 34)}" fill="#FFFFFF"/>'
            f'<text x="{fmt(w - 72)}" y="{fmt(band_y + 29)}" text-anchor="end" font-size="21" font-weight="800" fill="#FFFFFF">{esc(next_st["name"])}</text>'
        )
        if next_st.get("name_en"):
            canvas.add(f'<text x="{fmt(w - 72)}" y="{fmt(band_y + 68)}" text-anchor="end" font-size="14" font-weight="600" fill="#475569">{esc(next_st["name_en"])}</text>')

    ward = st.get("ward", "")
    if ward:
        canvas.add(f'<text x="{fmt(cx)}" y="{fmt(band_y + 72)}" text-anchor="middle" font-size="13" font-weight="600" fill="#64748B">{esc(ward)}</text>')
    return canvas


def _render_train_formation(spec: Dict[str, Any], style: Dict[str, str]) -> SvgCanvas:
    meta = spec.get("meta") or {}
    cars: List[Dict[str, Any]] = spec.get("cars") or []
    n_cars = max(1, len(cars))
    car_w = 88.0
    car_gap = 6.0
    pad = 28.0
    header_h = 68.0
    train_y = header_h + 44.0
    car_h = 64.0
    has_platform_notes = any(c.get("platform_note") for c in cars)
    width = max(760.0, pad * 2 + n_cars * car_w + (n_cars - 1) * car_gap + 40.0)
    height = train_y + car_h + (84.0 if has_platform_notes else 42.0) + 56.0

    canvas = SvgCanvas(width, height, bg="#FFFFFF", title=meta.get("title", "Train Formation"))
    hbg = style["band_color"]
    htx = contrast_text(hbg)
    canvas.add(f'<rect x="0" y="0" width="{fmt(width)}" height="{fmt(header_h)}" fill="{esc(hbg)}"/>')
    canvas.add(f'<text x="{fmt(pad)}" y="32" font-size="20" font-weight="800" fill="{htx}">{esc(meta.get("title", "Train Formation Guide"))}</text>')
    if meta.get("subtitle"):
        canvas.add(f'<text x="{fmt(pad)}" y="53" font-size="12" font-weight="500" fill="{htx}" opacity="0.88">{esc(meta["subtitle"])}</text>')

    # Direction arrow above train
    dir_txt = meta.get("direction", "← Direction of Travel / 進行方向")
    canvas.add(f'<text x="{fmt(pad)}" y="{fmt(train_y - 14)}" font-size="12.5" font-weight="800" fill="#0F172A">{esc(dir_txt)}</text>')

    start_x = pad + 20.0
    used_types: Dict[str, tuple[str, str]] = {}

    for idx, car in enumerate(cars):
        cx = start_x + idx * (car_w + car_gap)
        ctype = str(car.get("type", "standard")).lower()
        ccol, clabel = CAR_TYPE_COLORS.get(ctype, ("#475569", ctype.title()))
        if car.get("color"):
            ccol = sanitize_color(car["color"], ccol)
        used_types[ctype] = (ccol, car.get("type_label") or clabel)
        ctx_c = contrast_text(ccol)

        # Draw sleek nose on first/last car
        if idx == 0:
            canvas.add(
                f'<path d="M {fmt(cx + 18)} {fmt(train_y)} L {fmt(cx + car_w)} {fmt(train_y)} '
                f'L {fmt(cx + car_w)} {fmt(train_y + car_h)} L {fmt(cx)} {fmt(train_y + car_h)} '
                f'L {fmt(cx)} {fmt(train_y + 24)} Q {fmt(cx + 2)} {fmt(train_y)} {fmt(cx + 18)} {fmt(train_y)} Z" '
                f'fill="{esc(ccol)}" stroke="#0F172A" stroke-width="1.4"/>'
            )
        elif idx == n_cars - 1:
            canvas.add(
                f'<path d="M {fmt(cx)} {fmt(train_y)} L {fmt(cx + car_w - 18)} {fmt(train_y)} '
                f'Q {fmt(cx + car_w - 2)} {fmt(train_y)} {fmt(cx + car_w)} {fmt(train_y + 24)} '
                f'L {fmt(cx + car_w)} {fmt(train_y + car_h)} L {fmt(cx)} {fmt(train_y + car_h)} Z" '
                f'fill="{esc(ccol)}" stroke="#0F172A" stroke-width="1.4"/>'
            )
        else:
            canvas.add(
                f'<rect x="{fmt(cx)}" y="{fmt(train_y)}" width="{fmt(car_w)}" height="{fmt(car_h)}" '
                f'rx="4" fill="{esc(ccol)}" stroke="#0F172A" stroke-width="1.4"/>'
            )

        # Car number + short label + icons
        cnum = car.get("number", idx + 1)
        canvas.add(
            f'<text x="{fmt(cx + car_w * 0.5)}" y="{fmt(train_y + 26)}" text-anchor="middle" '
            f'font-size="18" font-weight="900" fill="{ctx_c}">{esc(cnum)}</text>'
        )
        short = car.get("label") or clabel.split("/")[0].strip()
        canvas.add(
            f'<text x="{fmt(cx + car_w * 0.5)}" y="{fmt(train_y + 44)}" text-anchor="middle" '
            f'font-size="9.5" font-weight="700" fill="{ctx_c}" opacity="0.95">{esc(short)}</text>'
        )
        icons = " ".join(car.get("icons") or [])
        if icons:
            canvas.add(
                f'<text x="{fmt(cx + car_w * 0.5)}" y="{fmt(train_y + 58)}" text-anchor="middle" '
                f'font-size="9.2" font-weight="700" fill="{ctx_c}">{esc(icons)}</text>'
            )

        # Platform facility callout directly beneath car
        pnote = car.get("platform_note")
        if pnote:
            py = train_y + car_h + 24.0
            canvas.add(
                f'<line x1="{fmt(cx + car_w * 0.5)}" y1="{fmt(train_y + car_h + 4)}" '
                f'x2="{fmt(cx + car_w * 0.5)}" y2="{fmt(py - 8)}" stroke="#0F172A" stroke-width="1.5"/>'
                f'<polygon points="{fmt(cx + car_w * 0.5)},{fmt(train_y + car_h + 2)} '
                f'{fmt(cx + car_w * 0.5 - 4)},{fmt(train_y + car_h + 10)} {fmt(cx + car_w * 0.5 + 4)},{fmt(train_y + car_h + 10)}" fill="#0F172A"/>'
                f'<text x="{fmt(cx + car_w * 0.5)}" y="{fmt(py + 6)}" text-anchor="middle" font-size="9.5" font-weight="700" fill="#1E293B">{esc(pnote)}</text>'
            )

    # Bottom Legend
    ly = height - 34.0
    lx = pad
    canvas.add(f'<line x1="{fmt(pad)}" y1="{fmt(ly - 18)}" x2="{fmt(width - pad)}" y2="{fmt(ly - 18)}" stroke="#CBD5E1" stroke-width="1"/>')
    for _tk, (tcol, tlbl) in used_types.items():
        canvas.add(f'<rect x="{fmt(lx)}" y="{fmt(ly - 8)}" width="14" height="14" rx="3" fill="{esc(tcol)}"/>')
        canvas.add(f'<text x="{fmt(lx + 20)}" y="{fmt(ly + 3)}" font-size="11" font-weight="700" fill="#334155">{esc(tlbl)}</text>')
        lx += estimate_text_width(tlbl, 11.0, bold=True) + 40.0

    return canvas


def _render_wayfinding_sign(spec: Dict[str, Any], style: Dict[str, str]) -> SvgCanvas:
    meta = spec.get("meta") or {}
    panels: List[Dict[str, Any]] = spec.get("panels") or []
    n_panels = max(1, len(panels))
    gap = 20.0
    pad = 22.0

    # Compute per-panel required width so titles, subtitles, and platform blocks never clip
    panel_widths: List[float] = []
    for pan in panels:
        plat = str(pan.get("platform", ""))
        plat_fs = 19.0 if len(plat) >= 4 else 26.0
        plat_w = max(56.0, estimate_text_width(plat, plat_fs, bold=True) * 1.25 + 24.0) if plat else 0.0
        text_left = (58.0 + plat_w + 14.0) if plat else 60.0
        tw = estimate_text_width(str(pan.get("title", "")), 22.0, bold=True) * 1.15
        sw = estimate_text_width(str(pan.get("subtitle", "")), 13.0, bold=True) * 1.18
        cw_max = 0.0
        for ch in pan.get("chips") or []:
            csym_w = max(32.0, estimate_text_width(str(ch.get("symbol", "")), 12.0, bold=True) + 14.0)
            clbl_w = estimate_text_width(str(ch.get("label", "")), 13.0, bold=True) * 1.15
            cw_max = max(cw_max, 14.0 + csym_w + 10.0 + clbl_w)
        panel_widths.append(max(360.0, text_left + max(tw, sw) + 24.0, cw_max + 24.0))

    w = max(760.0, pad * 2 + sum(panel_widths) + (n_panels - 1) * gap)
    h = 214.0

    bg = style["bg"]
    tx = style["text"]
    canvas = SvgCanvas(w, h, bg=bg, title=meta.get("title", "Wayfinding Sign"))
    canvas.add(f'<rect x="6" y="6" width="{fmt(w - 12)}" height="{fmt(h - 12)}" rx="10" fill="{esc(bg)}" stroke="#475569" stroke-width="2"/>')

    px = pad
    for pi, pan in enumerate(panels):
        pw = panel_widths[pi]
        if pi > 0:
            canvas.add(f'<line x1="{fmt(px - gap * 0.5)}" y1="22" x2="{fmt(px - gap * 0.5)}" y2="{fmt(h - 22)}" stroke="#475569" stroke-width="1.5"/>')

        arrow = pan.get("arrow", "↑")
        plat = str(pan.get("platform", ""))
        acc = sanitize_color(pan.get("accent"), style["line_color"])
        acc_tx = contrast_text(acc)

        canvas.add(f'<text x="{fmt(px + 24)}" y="78" text-anchor="middle" font-size="44" font-weight="900" fill="{esc(tx)}">{esc(arrow)}</text>')
        if plat:
            plat_fs = 19.0 if len(plat) >= 4 else 26.0
            plat_w = max(56.0, estimate_text_width(plat, plat_fs, bold=True) * 1.25 + 24.0)
            canvas.add(
                f'<rect x="{fmt(px + 54)}" y="34" width="{fmt(plat_w)}" height="54" rx="8" fill="{esc(acc)}"/>'
                f'<text x="{fmt(px + 54 + plat_w * 0.5)}" y="{fmt(68.0 if len(plat) >= 4 else 71.0)}" text-anchor="middle" font-size="{fmt(plat_fs)}" font-weight="900" fill="{acc_tx}">{esc(plat)}</text>'
            )
            text_x = px + 54.0 + plat_w + 14.0
        else:
            text_x = px + 58.0

        canvas.add(f'<text x="{fmt(text_x)}" y="58" font-size="22" font-weight="800" fill="{esc(tx)}">{esc(pan.get("title", ""))}</text>')
        if pan.get("subtitle"):
            canvas.add(f'<text x="{fmt(text_x)}" y="80" font-size="13" font-weight="600" fill="#CBD5E1">{esc(pan["subtitle"])}</text>')

        chips = pan.get("chips") or []
        cx_c = px + 14.0
        cy_c = 128.0
        for ch in chips:
            ccol = sanitize_color(ch.get("color"), "#334155")
            ctx_c = contrast_text(ccol)
            csym = ch.get("symbol", "")
            clbl = ch.get("label", "")
            cw = max(32.0, estimate_text_width(csym, 12.0, bold=True) + 14.0)
            canvas.add(
                f'<rect x="{fmt(cx_c)}" y="{fmt(cy_c - 15)}" width="{fmt(cw)}" height="24" rx="5" fill="{esc(ccol)}"/>'
                f'<text x="{fmt(cx_c + cw * 0.5)}" y="{fmt(cy_c + 1)}" text-anchor="middle" font-size="12" font-weight="800" fill="{ctx_c}">{esc(csym)}</text>'
            )
            if clbl:
                canvas.add(f'<text x="{fmt(cx_c + cw + 8)}" y="{fmt(cy_c + 1)}" font-size="13" font-weight="700" fill="{esc(tx)}">{esc(clbl)}</text>')
                cy_c += 32.0
            else:
                cx_c += cw + 8.0

        px += pw + gap

    return canvas
