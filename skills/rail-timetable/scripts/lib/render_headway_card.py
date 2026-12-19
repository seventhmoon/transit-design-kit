"""High-Frequency Metro Headway Band & First/Last Train Card (`headway_card`) layout engine.

Ideal for turn-up-and-go urban metros (London Underground, HK MTR, Paris Métro, Singapore MRT,
Yamanote Line) where riders want visual headway interval bars (e.g. 'every 2–3 min') plus a
structured First & Last Train (始発・終電) table per branch/direction.
"""

from __future__ import annotations
from typing import Any, Dict, List

from .svg_primitives import (
    SvgCanvas,
    contrast_text_color,
    draw_station_header_badge,
    esc,
    fmt,
    parse_time_to_minutes,
    sanitize_color,
)


def render_headway_card(spec: Dict[str, Any], style: Dict[str, Any]) -> SvgCanvas:
    meta = spec.get("meta") or {}
    station = meta.get("station", meta.get("title", "Metro Line Service Guide"))
    station_sub = meta.get("station_secondary", "")
    station_code = meta.get("station_code", "")
    line_name = meta.get("line", "")
    operator = meta.get("operator", "")
    effective_date = meta.get("effective_date", "")
    footnotes: List[str] = meta.get("footnotes") or ([] if not meta.get("footnote") else [str(meta["footnote"])])

    headway_bands: List[Dict[str, Any]] = spec.get("headway_bands") or []
    first_last: List[Dict[str, Any]] = spec.get("first_last") or []

    outer_pad = 24.0
    canvas_w = float(style.get("canvas_width", 980.0))
    inner_w = canvas_w - outer_pad * 2

    header_h = 88.0
    band_row_h = 46.0
    bands_sec_h = (56.0 + len(headway_bands) * band_row_h + 24.0) if headway_bands else 0.0
    fl_row_h = 34.0
    fl_sec_h = (58.0 + len(first_last) * fl_row_h + 16.0) if first_last else 0.0
    footer_h = 26.0 + len(footnotes) * 15.0

    canvas_h = outer_pad + header_h + bands_sec_h + fl_sec_h + footer_h + outer_pad
    canvas = SvgCanvas(canvas_w, canvas_h, style, title=f"{station} — {line_name} Frequency & First/Last Trains")

    header_bg = sanitize_color(style.get("header_bg"), "#0019A8")
    header_text = sanitize_color(style.get("header_text"), "#FFFFFF")
    accent = sanitize_color(style.get("accent_color"), "#DC2626")
    text_primary = sanitize_color(style.get("text_primary"), "#0F172A")
    text_secondary = sanitize_color(style.get("text_secondary"), "#475569")
    border_col = sanitize_color(style.get("grid_border"), "#CBD5E1")

    # 1. Header Banner
    canvas.add(
        "header",
        f'<rect x="{fmt(outer_pad)}" y="{fmt(outer_pad)}" width="{fmt(inner_w)}" height="{fmt(header_h - 10)}" '
        f'rx="6" fill="{esc(header_bg)}"/>'
        f'<rect x="{fmt(outer_pad)}" y="{fmt(outer_pad)}" width="{fmt(inner_w)}" height="6" rx="3" fill="{esc(accent)}"/>',
    )
    cur_x = outer_pad + 18.0
    if station_code:
        bw = draw_station_header_badge(
            canvas,
            cur_x + 17.0,
            outer_pad + 42.0,
            station_code,
            sanitize_color(meta.get("badge_color"), accent),
            badge_style=style.get("station_badge_style", "circle_ring"),
            scale=1.08,
            layer="header",
        )
        cur_x += bw + 14.0

    st_title = f"{station}  {station_sub}".strip() if station_sub else station
    canvas.add(
        "header",
        f'<text x="{fmt(cur_x)}" y="{fmt(outer_pad + 36)}" font-size="21" font-weight="800" fill="{esc(header_text)}">{esc(st_title)}</text>'
        f'<text x="{fmt(cur_x)}" y="{fmt(outer_pad + 58)}" font-size="11.8" font-weight="600" fill="{esc(header_text)}" fill-opacity="0.88">{esc(line_name)}</text>',
    )
    if effective_date:
        canvas.add(
            "header",
            f'<text x="{fmt(outer_pad + inner_w - 16)}" y="{fmt(outer_pad + 34)}" text-anchor="end" '
            f'font-size="10.2" font-weight="700" fill="{esc(header_text)}" fill-opacity="0.88">{esc(effective_date)}</text>',
        )
    if operator:
        canvas.add(
            "header",
            f'<text x="{fmt(outer_pad + inner_w - 16)}" y="{fmt(outer_pad + 54)}" text-anchor="end" '
            f'font-size="9.5" font-weight="600" fill="{esc(header_text)}" fill-opacity="0.72">{esc(operator)}</text>',
        )

    y_cur = outer_pad + header_h + 6.0

    # 2. Visual Service Headway Timeline Bars (05:00 -> 25:00)
    if headway_bands:
        canvas.add(
            "labels",
            f'<text x="{fmt(outer_pad)}" y="{fmt(y_cur + 14)}" font-size="13.5" font-weight="800" '
            f'fill="{esc(text_primary)}">Service Intervals / 班次間隔 (Minutes Between Trains)</text>',
        )
        y_cur += 24.0

        t_start = 5 * 60.0   # 05:00
        t_end = 25 * 60.0    # 01:00 (25:00)
        lbl_w = 158.0
        bar_x0 = outer_pad + lbl_w
        bar_w = inner_w - lbl_w - 8.0

        def _tx(m: float) -> float:
            clamped = max(t_start, min(t_end, m))
            return bar_x0 + (clamped - t_start) / (t_end - t_start) * bar_w

        # Hour axis ticks every 2 hours
        for hr in range(5, 26, 2):
            gx = _tx(hr * 60.0)
            lbl = f"{hr - 24:02d}:00" if hr >= 24 else f"{hr:02d}:00"
            canvas.add(
                "grid",
                f'<line x1="{fmt(gx)}" y1="{fmt(y_cur + 16)}" x2="{fmt(gx)}" y2="{fmt(y_cur + 22 + len(headway_bands) * band_row_h)}" '
                f'stroke="#E2E8F0" stroke-width="1"/>'
                f'<text class="tt-min" x="{fmt(gx)}" y="{fmt(y_cur + 12)}" text-anchor="middle" '
                f'font-size="9.0" font-weight="700" fill="{esc(text_secondary)}">{lbl}</text>',
            )
        y_cur += 22.0

        for bi, band in enumerate(headway_bands):
            ry = y_cur + bi * band_row_h
            day_lbl = str(band.get("day_type", f"Schedule {bi + 1}"))
            sub_lbl = str(band.get("subtitle", ""))
            canvas.add(
                "labels",
                f'<text x="{fmt(outer_pad + 4)}" y="{fmt(ry + (18 if sub_lbl else 24))}" font-size="11.2" font-weight="800" fill="{esc(text_primary)}">{esc(day_lbl)}</text>'
                + (
                    f'<text x="{fmt(outer_pad + 4)}" y="{fmt(ry + 32)}" font-size="8.6" font-weight="600" fill="{esc(text_secondary)}">{esc(sub_lbl)}</text>'
                    if sub_lbl
                    else ""
                ),
            )
            # Base track trough
            canvas.add(
                "grid",
                f'<rect x="{fmt(bar_x0)}" y="{fmt(ry + 6)}" width="{fmt(bar_w)}" height="30" rx="5" fill="#F1F5F9" stroke="#E2E8F0" stroke-width="1"/>',
            )
            for seg in band.get("intervals") or []:
                sm = parse_time_to_minutes(str(seg.get("start", "05:00")))
                em = parse_time_to_minutes(str(seg.get("end", "24:00")))
                if sm is None or em is None or em <= sm:
                    continue
                x1, x2 = _tx(sm), _tx(em)
                sw = max(2.0, x2 - x1)
                scol = sanitize_color(seg.get("color"), accent)
                lbl = str(seg.get("label", ""))
                tag = str(seg.get("period", ""))
                tc = contrast_text_color(scol)
                canvas.add(
                    "cells",
                    f'<g class="tt-cell" data-type="{esc(seg.get("type", "interval"))}" data-hour="{esc(str(seg.get("start", ""))[:2])}" data-minute="00" data-dest="{esc(tag or lbl)}">'
                    f'<rect x="{fmt(x1 + 1)}" y="{fmt(ry + 7)}" width="{fmt(max(2.0, sw - 2))}" height="28" rx="4" fill="{esc(scol)}"/>'
                    + (
                        f'<text x="{fmt(x1 + sw / 2)}" y="{fmt(ry + (19.5 if tag and sw >= 64 else 24.5))}" text-anchor="middle" '
                        f'font-size="10.2" font-weight="800" fill="{tc}">{esc(lbl)}</text>'
                        if sw >= 38
                        else ""
                    )
                    + (
                        f'<text x="{fmt(x1 + sw / 2)}" y="{fmt(ry + 30.5)}" text-anchor="middle" '
                        f'font-size="7.6" font-weight="600" fill="{tc}" fill-opacity="0.88">{esc(tag)}</text>'
                        if tag and sw >= 64
                        else ""
                    )
                    + "</g>",
                )

        y_cur += len(headway_bands) * band_row_h + 24.0

    # 3. First & Last Train Table (始発・終電案内)
    if first_last:
        canvas.add(
            "labels",
            f'<text x="{fmt(outer_pad)}" y="{fmt(y_cur + 14)}" font-size="13.5" font-weight="800" '
            f'fill="{esc(text_primary)}">First &amp; Last Trains / 始発・終電時刻</text>',
        )
        y_cur += 24.0

        cols = [
            ("Direction / Destination · 方面・行先", 0.34),
            ("Day Type", 0.16),
            ("First Train / 始発", 0.14),
            ("Last Train / 終電", 0.14),
            ("Notes / 備考", 0.22),
        ]
        # Table header
        canvas.add(
            "header",
            f'<rect x="{fmt(outer_pad)}" y="{fmt(y_cur)}" width="{fmt(inner_w)}" height="28" rx="4" fill="#1E293B"/>',
        )
        cx_c = outer_pad
        for cname, frac in cols:
            cw = inner_w * frac
            canvas.add(
                "header",
                f'<text x="{fmt(cx_c + 10)}" y="{fmt(y_cur + 18)}" font-size="9.8" font-weight="800" fill="#FFFFFF">{esc(cname)}</text>',
            )
            cx_c += cw
        y_cur += 28.0

        for fi, row in enumerate(first_last):
            ry = y_cur + fi * fl_row_h
            rbg = "#FFFFFF" if fi % 2 == 0 else "#F8FAFC"
            lcol = sanitize_color(row.get("color"), accent)
            canvas.add(
                "grid",
                f'<rect x="{fmt(outer_pad)}" y="{fmt(ry)}" width="{fmt(inner_w)}" height="{fmt(fl_row_h)}" fill="{rbg}"/>'
                f'<line x1="{fmt(outer_pad)}" y1="{fmt(ry + fl_row_h)}" x2="{fmt(outer_pad + inner_w)}" y2="{fmt(ry + fl_row_h)}" stroke="{esc(border_col)}" stroke-width="0.9"/>',
            )
            vals = [
                str(row.get("direction", "")),
                str(row.get("day_type", "Daily")),
                str(row.get("first", "—")),
                str(row.get("last", "—")),
                str(row.get("notes", "")),
            ]
            cx_c = outer_pad
            for ci, (_, frac) in enumerate(cols):
                cw = inner_w * frac
                if ci == 0:
                    canvas.add(
                        "cells",
                        f'<rect x="{fmt(cx_c + 8)}" y="{fmt(ry + 9)}" width="4.5" height="16" rx="2" fill="{esc(lcol)}"/>'
                        f'<text x="{fmt(cx_c + 19)}" y="{fmt(ry + 21)}" font-size="11.0" font-weight="800" fill="{esc(text_primary)}">{esc(vals[0])}</text>',
                    )
                elif ci in (2, 3):
                    tc_v = "#DC2626" if ci == 3 else "#0284C7"
                    canvas.add(
                        "cells",
                        f'<text class="tt-min" x="{fmt(cx_c + 10)}" y="{fmt(ry + 22)}" font-size="13.5" font-weight="900" fill="{tc_v}">{esc(vals[ci])}</text>',
                    )
                else:
                    canvas.add(
                        "cells",
                        f'<text x="{fmt(cx_c + 10)}" y="{fmt(ry + 21)}" font-size="9.6" font-weight="600" fill="{esc(text_secondary)}">{esc(vals[ci])}</text>',
                    )
                cx_c += cw

        canvas.add(
            "grid",
            f'<rect x="{fmt(outer_pad)}" y="{fmt(y_cur - 28)}" width="{fmt(inner_w)}" height="{fmt(28 + len(first_last) * fl_row_h)}" '
            f'fill="none" stroke="{esc(border_col)}" stroke-width="1.2"/>',
        )
        y_cur += len(first_last) * fl_row_h + 18.0

    # 4. Footnotes
    for fi, fn in enumerate(footnotes):
        canvas.add(
            "legend",
            f'<text x="{fmt(outer_pad)}" y="{fmt(y_cur + 10 + fi * 15)}" font-size="8.6" fill="{esc(text_secondary)}">{esc(fn)}</text>',
        )

    return canvas
