"""European Station Departure / Arrival Poster (`abfahrtsplan`) — DB / SBB / ÖBB / SNCF style.

Iconic yellow paper (`Abfahrt` = Departures) or crisp white (`Ankunft` = Arrivals) chronological
multi-column poster showing: Time | Train Badge | Intermediate Stops & Arrival Times | Final Destination | Platform & Sector.
"""

from __future__ import annotations
import math
from typing import Any, Dict, List

from .svg_primitives import (
    SvgCanvas,
    contrast_text_color,
    esc,
    estimate_text_width,
    fmt,
    sanitize_color,
)


def render_abfahrtsplan(spec: Dict[str, Any], style: Dict[str, Any]) -> SvgCanvas:
    meta = spec.get("meta") or {}
    station = meta.get("station", meta.get("title", "Hauptbahnhof"))
    poster_kind = meta.get("poster_kind", "Abfahrt / Departures")
    subtitle = meta.get("subtitle", "")
    effective_date = meta.get("effective_date", "")
    operator = meta.get("operator", "")
    footnotes: List[str] = meta.get("footnotes") or ([] if not meta.get("footnote") else [str(meta["footnote"])])

    train_types = spec.get("train_types") or {}
    departures: List[Dict[str, Any]] = spec.get("departures") or []

    num_cols = max(1, min(3, int(style.get("columns", 2 if len(departures) >= 10 else 1))))
    rows_per_col = int(math.ceil(len(departures) / num_cols))

    outer_pad = 22.0
    col_gap = 18.0
    col_w = float(style.get("column_width", 520.0))
    row_h = float(style.get("row_height", 44.0))

    header_h = 84.0
    col_hdr_h = 26.0
    body_h = max(1, rows_per_col) * row_h
    footer_h = 44.0 + len(footnotes) * 15.0

    inner_w = num_cols * col_w + (num_cols - 1) * col_gap
    canvas_w = outer_pad * 2 + inner_w
    canvas_h = outer_pad + header_h + col_hdr_h + body_h + 16.0 + footer_h + outer_pad

    canvas = SvgCanvas(canvas_w, canvas_h, style, title=f"{station} — {poster_kind}")

    header_bg = sanitize_color(style.get("header_bg"), "#111827")
    header_text = sanitize_color(style.get("header_text"), "#FFFFFF")
    accent = sanitize_color(style.get("accent_color"), "#EC0016")
    even_bg = sanitize_color(style.get("row_even_bg"), "#FEF9C3")
    odd_bg = sanitize_color(style.get("row_odd_bg"), "#FEF08A")
    border_col = sanitize_color(style.get("grid_border"), "#CA8A04")
    text_primary = sanitize_color(style.get("text_primary"), "#111827")
    text_secondary = sanitize_color(style.get("text_secondary"), "#374151")

    # 1. Header Banner (Iconic European Yellow/Red/Black Station Masthead)
    canvas.add(
        "header",
        f'<rect x="{fmt(outer_pad)}" y="{fmt(outer_pad)}" width="{fmt(inner_w)}" height="{fmt(header_h - 10)}" '
        f'rx="5" fill="{esc(header_bg)}"/>'
        f'<rect x="{fmt(outer_pad)}" y="{fmt(outer_pad)}" width="{fmt(inner_w)}" height="6" rx="2.5" fill="{esc(accent)}"/>'
        f'<text x="{fmt(outer_pad + 18)}" y="{fmt(outer_pad + 36)}" font-size="24" font-weight="900" '
        f'fill="{esc(header_text)}">{esc(poster_kind)}</text>'
        f'<text x="{fmt(outer_pad + 18)}" y="{fmt(outer_pad + 58)}" font-size="13.5" font-weight="700" '
        f'fill="{esc(header_text)}" fill-opacity="0.90">{esc(station)}'
        + (f'  ·  {esc(subtitle)}' if subtitle else "")
        + "</text>",
    )
    if effective_date:
        canvas.add(
            "header",
            f'<text x="{fmt(outer_pad + inner_w - 16)}" y="{fmt(outer_pad + 33)}" text-anchor="end" '
            f'font-size="10.5" font-weight="700" fill="{esc(header_text)}" fill-opacity="0.88">{esc(effective_date)}</text>',
        )
    if operator:
        canvas.add(
            "header",
            f'<text x="{fmt(outer_pad + inner_w - 16)}" y="{fmt(outer_pad + 53)}" text-anchor="end" '
            f'font-size="9.8" font-weight="600" fill="{esc(header_text)}" fill-opacity="0.72">{esc(operator)}</text>',
        )

    grid_y0 = outer_pad + header_h

    # 2. Multi-column Chronological Departure Tables
    for ci in range(num_cols):
        cx0 = outer_pad + ci * (col_w + col_gap)
        chunk = departures[ci * rows_per_col : (ci + 1) * rows_per_col]

        # Column header bar
        canvas.add(
            "header",
            f'<rect x="{fmt(cx0)}" y="{fmt(grid_y0)}" width="{fmt(col_w)}" height="{fmt(col_hdr_h)}" '
            f'fill="#1F2937"/>'
            f'<text x="{fmt(cx0 + 10)}" y="{fmt(grid_y0 + 17)}" font-size="9.5" font-weight="800" fill="#FFFFFF">Zeit / Time</text>'
            f'<text x="{fmt(cx0 + 68)}" y="{fmt(grid_y0 + 17)}" font-size="9.5" font-weight="800" fill="#FFFFFF">Zug / Train</text>'
            f'<text x="{fmt(cx0 + 148)}" y="{fmt(grid_y0 + 17)}" font-size="9.5" font-weight="800" fill="#FFFFFF">Richtung · Über / Destination &amp; Calling Points</text>'
            f'<text x="{fmt(cx0 + col_w - 10)}" y="{fmt(grid_y0 + 17)}" text-anchor="end" font-size="9.5" font-weight="800" fill="#FFFFFF">Gleis / Pl.</text>',
        )

        for ri, dep in enumerate(chunk):
            ry = grid_y0 + col_hdr_h + ri * row_h
            rbg = even_bg if ri % 2 == 0 else odd_bg
            t_str = str(dep.get("time", ""))
            ttype = str(dep.get("type", "local"))
            tcfg = train_types.get(ttype) or {}
            tcol = sanitize_color(dep.get("color") or tcfg.get("color"), "#111827")
            train_num = str(dep.get("train", dep.get("number", "")))
            dest = str(dep.get("destination", ""))
            via = dep.get("via") or dep.get("stops") or []
            via_str = " – ".join(str(v) for v in via) if isinstance(via, list) else str(via)
            plat = str(dep.get("platform", ""))
            sector = str(dep.get("sector", ""))
            notes = str(dep.get("notes", ""))

            # Row background & divider
            canvas.add(
                "grid",
                f'<rect x="{fmt(cx0)}" y="{fmt(ry)}" width="{fmt(col_w)}" height="{fmt(row_h)}" fill="{esc(rbg)}"/>'
                f'<line x1="{fmt(cx0)}" y1="{fmt(ry + row_h)}" x2="{fmt(cx0 + col_w)}" y2="{fmt(ry + row_h)}" '
                f'stroke="{esc(border_col)}" stroke-width="0.85" stroke-opacity="0.55"/>',
            )

            # Time (bold condensed HH:MM)
            parts = [f'<g class="tt-cell" data-type="{esc(ttype)}" data-hour="{esc(t_str[:2])}" data-minute="{esc(t_str[3:5])}" data-dest="{esc(dest)}">']
            parts.append(
                f'<text class="tt-min" x="{fmt(cx0 + 10)}" y="{fmt(ry + 25)}" '
                f'font-size="16.5" font-weight="900" fill="{esc(text_primary)}">{esc(t_str)}</text>'
            )

            # Train badge pill (ICE 612 / IC 8 / S3 / RE 1)
            bw = min(72.0, max(54.0, estimate_text_width(train_num, 9.6, bold=True) + 12.0))
            parts.append(
                f'<rect x="{fmt(cx0 + 66)}" y="{fmt(ry + 11)}" width="{fmt(bw)}" height="19" rx="3" fill="{esc(tcol)}"/>'
                f'<text x="{fmt(cx0 + 66 + bw / 2)}" y="{fmt(ry + 24)}" text-anchor="middle" '
                f'font-size="9.6" font-weight="800" fill="{contrast_text_color(tcol)}">{esc(train_num)}</text>'
            )
            if notes:
                parts.append(
                    f'<text x="{fmt(cx0 + 66)}" y="{fmt(ry + 39)}" font-size="7.8" font-weight="700" '
                    f'fill="{esc(text_secondary)}">{esc(notes[:16])}</text>'
                )

            # Final Destination (bold top line) + Calling points / via stops (compact second line)
            dx_txt = cx0 + 148.0
            parts.append(
                f'<text x="{fmt(dx_txt)}" y="{fmt(ry + 19.5)}" font-size="12.5" font-weight="800" '
                f'fill="{esc(text_primary)}">{esc(dest)}</text>'
            )
            if via_str:
                max_chars = int((col_w - 220.0) / 5.2)
                trimmed_via = via_str if len(via_str) <= max_chars else (via_str[: max(10, max_chars - 1)] + "…")
                parts.append(
                    f'<text x="{fmt(dx_txt)}" y="{fmt(ry + 34.5)}" font-size="8.6" font-weight="500" '
                    f'fill="{esc(text_secondary)}">{esc(trimmed_via)}</text>'
                )

            # Platform & Coach Sector box on right
            if plat:
                px_r = cx0 + col_w - 10.0
                parts.append(
                    f'<text class="tt-min" x="{fmt(px_r)}" y="{fmt(ry + 22)}" text-anchor="end" '
                    f'font-size="14.0" font-weight="900" fill="{esc(text_primary)}">{esc(plat)}</text>'
                )
                if sector:
                    parts.append(
                        f'<text x="{fmt(px_r)}" y="{fmt(ry + 34.5)}" text-anchor="end" '
                        f'font-size="8.0" font-weight="700" fill="{esc(text_secondary)}">{esc(sector)}</text>'
                    )

            parts.append("</g>")
            canvas.add("cells", "".join(parts))

        # Outer column frame
        canvas.add(
            "grid",
            f'<rect x="{fmt(cx0)}" y="{fmt(grid_y0)}" width="{fmt(col_w)}" height="{fmt(col_hdr_h + body_h)}" '
            f'fill="none" stroke="{esc(border_col)}" stroke-width="1.3"/>',
        )

    # 3. Footer Legend & Notes
    fy = grid_y0 + col_hdr_h + body_h + 22.0
    lx = outer_pad + 6.0
    for tid, tcfg in train_types.items():
        if not isinstance(tcfg, dict):
            continue
        tcol = sanitize_color(tcfg.get("color"), "#111827")
        tname = str(tcfg.get("name", tid))
        canvas.add(
            "legend",
            f'<rect x="{fmt(lx)}" y="{fmt(fy - 10)}" width="24" height="14" rx="2.5" fill="{esc(tcol)}"/>'
            f'<text x="{fmt(lx + 12)}" y="{fmt(fy)}" text-anchor="middle" font-size="8.0" font-weight="800" '
            f'fill="{contrast_text_color(tcol)}">{esc(tcfg.get("short", tid[:3].upper()))}</text>'
            f'<text x="{fmt(lx + 30)}" y="{fmt(fy)}" font-size="9.2" font-weight="700" fill="{esc(text_primary)}">{esc(tname)}</text>',
        )
        lx += estimate_text_width(tname, 9.2, bold=True) + 52.0

    for fi, fn in enumerate(footnotes):
        canvas.add(
            "legend",
            f'<text x="{fmt(outer_pad + 6)}" y="{fmt(fy + 18 + fi * 15)}" font-size="8.6" fill="{esc(text_secondary)}">{esc(fn)}</text>',
        )

    return canvas
