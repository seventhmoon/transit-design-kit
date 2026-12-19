"""Japanese Line Train-by-Station Timetable (`列車時刻表` / *Jikokuhyo* — `line_jikokuhyo`) layout engine.

Features:
  - Classic JTB / JR / Shinkansen book-style Train (columns) × Station (rows) matrix
  - Distance (`営業キロ km`) column, bilingual station names, and automatic `着` (arr) / `発` (dep) sub-rows
  - Colored train-type badges, train numbers (`3021M`), named liner titles (*Odoriko 1*), and car/seat notes
  - Authentic vector `ﾚ` non-stop pass marks, `||` different-route marks, and `・・` out-of-range markers
"""

from __future__ import annotations
from typing import Any, Dict, List, Optional, Tuple

from .svg_primitives import (
    SvgCanvas,
    contrast_text_color,
    esc,
    estimate_text_width,
    fmt,
    parse_time_to_minutes,
    sanitize_color,
)


def _extract_arr_dep(entry: Any) -> Tuple[Optional[str], Optional[str]]:
    """Return (arr_str, dep_str) for a station entry in `train.times`."""
    if entry is None:
        return (None, None)
    if isinstance(entry, str):
        s = entry.strip()
        return (None, s)
    if isinstance(entry, dict):
        a = entry.get("arr")
        d = entry.get("dep")
        return (str(a).strip() if a else None, str(d).strip() if d else None)
    return (None, str(entry))


def _is_real_stop(val: Optional[str]) -> bool:
    if not val:
        return False
    return val not in ("ﾚ", "レ", "pass", "skip", "||", "＝", "..", "・・", "—", "-")


def render_line_jikokuhyo(spec: Dict[str, Any], style: Dict[str, Any]) -> SvgCanvas:
    """Compile a full-line Japanese *Jikokuhyo* (`列車時刻表`) Train × Station SVG."""
    meta = spec.get("meta") or {}
    title = meta.get("title", f"{meta.get('line', 'Railway Line')} Timetable")
    subtitle = meta.get("subtitle", meta.get("direction", ""))
    day_type = meta.get("day_type", "平日 / Weekdays")
    effective_date = meta.get("effective_date", "")
    footnotes: List[str] = meta.get("footnotes") or ([] if not meta.get("footnote") else [str(meta["footnote"])])

    stations: List[Dict[str, Any]] = spec.get("stations") or []
    trains: List[Dict[str, Any]] = spec.get("trains") or []
    train_types: Dict[str, Any] = spec.get("train_types") or {}

    has_km = any(st.get("km") is not None for st in stations)
    has_train_names = any(tr.get("name") for tr in trains)
    has_train_notes = any(tr.get("notes") or tr.get("cars") for tr in trains)

    # Determine which stations need a 2-row (着 arr + 発 dep) split
    station_rows: List[Dict[str, Any]] = []
    for si, st in enumerate(stations):
        sid = st["id"]
        needs_arr = bool(st.get("show_arrival"))
        if not needs_arr:
            for tr in trains:
                arr_s, _ = _extract_arr_dep((tr.get("times") or tr.get("stops") or {}).get(sid))
                if arr_s:
                    needs_arr = True
                    break
        is_last = si == len(stations) - 1
        if is_last and not needs_arr:
            station_rows.append({"station": st, "mode": "arr_only", "is_hub": bool(st.get("hub", True))})
        elif needs_arr and si > 0:
            station_rows.append({"station": st, "mode": "arr", "is_hub": bool(st.get("hub"))})
            station_rows.append({"station": st, "mode": "dep", "is_hub": bool(st.get("hub"))})
        else:
            station_rows.append({"station": st, "mode": "dep", "is_hub": bool(st.get("hub"))})

    # Precompute active station index range [first_stop_idx, last_stop_idx] for each train
    st_id_to_idx = {st["id"]: i for i, st in enumerate(stations)}
    train_ranges: List[Tuple[int, int]] = []
    for tr in trains:
        tmap = tr.get("times") or tr.get("stops") or {}
        active_idxs = []
        for sid, val in tmap.items():
            if sid in st_id_to_idx:
                a_s, d_s = _extract_arr_dep(val)
                if _is_real_stop(a_s) or _is_real_stop(d_s):
                    active_idxs.append(st_id_to_idx[sid])
        if active_idxs:
            train_ranges.append((min(active_idxs), max(active_idxs)))
        else:
            train_ranges.append((0, len(stations) - 1))

    # Column & row geometry
    outer_pad = 22.0
    km_col_w = 46.0 if has_km else 0.0
    max_st_w = max(
        [
            estimate_text_width(st.get("name", ""), 11.5, bold=True)
            + (estimate_text_width(st.get("name_secondary", ""), 8.8) + 10.0 if st.get("name_secondary") else 0.0)
            for st in stations
        ]
        + [115.0]
    )
    st_col_w = min(230.0, max(135.0, max_st_w + 22.0))
    ad_col_w = 28.0
    left_cols_w = km_col_w + st_col_w + ad_col_w

    col_w = float(style.get("train_col_width", 62.0))
    row_h = float(style.get("station_row_height", 26.0))

    top_banner_h = 74.0
    th_num_h = 22.0
    th_type_h = 24.0
    th_name_h = 34.0 if has_train_names else 0.0
    th_note_h = 20.0 if has_train_notes else 0.0
    table_hdr_h = th_num_h + th_type_h + th_name_h + th_note_h

    table_w = left_cols_w + max(1, len(trains)) * col_w
    canvas_w = max(640.0, outer_pad * 2 + table_w)
    if outer_pad * 2 + table_w < canvas_w and len(trains) > 0:
        col_w = (canvas_w - outer_pad * 2 - left_cols_w) / len(trains)
        table_w = left_cols_w + len(trains) * col_w

    body_h = len(station_rows) * row_h
    footer_h = 42.0 + (len(footnotes) * 15.0 if footnotes else 0.0)
    table_y0 = outer_pad + top_banner_h
    canvas_h = table_y0 + table_hdr_h + body_h + footer_h + outer_pad

    canvas = SvgCanvas(canvas_w, canvas_h, style, title=title)

    header_bg = style.get("header_bg", "#1E293B")
    header_text = style.get("header_text", "#FFFFFF")
    accent_color = style.get("accent_color", "#991B1B")
    border_col = style.get("grid_border", "#CBD5E1")
    even_bg = style.get("row_even_bg", "#FFFFFF")
    odd_bg = style.get("row_odd_bg", "#F8FAFC")
    text_primary = style.get("text_primary", "#111827")
    text_secondary = style.get("text_secondary", "#475569")

    # ------------------------------------------------------------------
    # 1. TOP TITLE BANNER
    # ------------------------------------------------------------------
    canvas.add(
        "header",
        f'<rect x="{fmt(outer_pad)}" y="{fmt(outer_pad)}" width="{fmt(table_w)}" height="{fmt(top_banner_h - 10)}" '
        f'rx="6" fill="{esc(header_bg)}"/>'
        f'<rect x="{fmt(outer_pad)}" y="{fmt(outer_pad)}" width="{fmt(table_w)}" height="5.5" rx="2.5" fill="{esc(accent_color)}"/>'
        f'<text x="{fmt(outer_pad + 18)}" y="{fmt(outer_pad + 30)}" font-size="19.5" font-weight="800" fill="{esc(header_text)}">{esc(title)}</text>',
    )
    sub_str = "  ·  ".join([x for x in (subtitle, day_type, effective_date) if x])
    if sub_str:
        canvas.add(
            "header",
            f'<text x="{fmt(outer_pad + 18)}" y="{fmt(outer_pad + 50)}" font-size="11.0" font-weight="600" '
            f'fill="{esc(header_text)}" fill-opacity="0.86">{esc(sub_str)}</text>',
        )

    # ------------------------------------------------------------------
    # 2. TRAIN HEADER BLOCK (Train Number · Type Badge · Train Name · Notes)
    # ------------------------------------------------------------------
    tx0 = outer_pad
    ty0 = table_y0
    canvas.add(
        "grid",
        f'<rect x="{fmt(tx0)}" y="{fmt(ty0)}" width="{fmt(left_cols_w)}" height="{fmt(table_hdr_h)}" '
        f'fill="{esc(style.get("hour_bg", "#EFE9D5") if style.get("hour_bg") != "transparent" else "#F1F5F9")}" '
        f'stroke="{esc(border_col)}" stroke-width="1"/>',
    )

    # Left header labels
    cur_hy = ty0
    canvas.add(
        "labels",
        f'<text x="{fmt(tx0 + left_cols_w - 8)}" y="{fmt(cur_hy + 15)}" text-anchor="end" '
        f'font-size="9.2" font-weight="700" fill="{esc(text_secondary)}">列車番号 / Train No.</text>',
    )
    cur_hy += th_num_h
    canvas.add(
        "labels",
        f'<line x1="{fmt(tx0)}" y1="{fmt(cur_hy)}" x2="{fmt(tx0 + table_w)}" y2="{fmt(cur_hy)}" stroke="{esc(border_col)}" stroke-width="0.9"/>'
        f'<text x="{fmt(tx0 + left_cols_w - 8)}" y="{fmt(cur_hy + 16)}" text-anchor="end" '
        f'font-size="9.2" font-weight="700" fill="{esc(text_secondary)}">種別 / Type</text>',
    )
    cur_hy += th_type_h
    if has_train_names:
        canvas.add(
            "labels",
            f'<line x1="{fmt(tx0)}" y1="{fmt(cur_hy)}" x2="{fmt(tx0 + table_w)}" y2="{fmt(cur_hy)}" stroke="{esc(border_col)}" stroke-width="0.9"/>'
            f'<text x="{fmt(tx0 + left_cols_w - 8)}" y="{fmt(cur_hy + 21)}" text-anchor="end" '
            f'font-size="9.2" font-weight="700" fill="{esc(text_secondary)}">列車名 / Name</text>',
        )
        cur_hy += th_name_h
    if has_train_notes:
        canvas.add(
            "labels",
            f'<line x1="{fmt(tx0)}" y1="{fmt(cur_hy)}" x2="{fmt(tx0 + table_w)}" y2="{fmt(cur_hy)}" stroke="{esc(border_col)}" stroke-width="0.9"/>'
            f'<text x="{fmt(tx0 + left_cols_w - 8)}" y="{fmt(cur_hy + 14)}" text-anchor="end" '
            f'font-size="8.8" font-weight="700" fill="{esc(text_secondary)}">設備 / Cars</text>',
        )

    if has_km:
        canvas.add(
            "labels",
            f'<text x="{fmt(tx0 + km_col_w / 2)}" y="{fmt(ty0 + table_hdr_h - 7)}" text-anchor="middle" '
            f'font-size="8.5" font-weight="800" fill="{esc(text_secondary)}">km</text>',
        )

    # Train header columns
    for ti, tr in enumerate(trains):
        cx0 = tx0 + left_cols_w + ti * col_w
        ccx = cx0 + col_w * 0.5
        tid = str(tr.get("id") or tr.get("number") or f"tr_{ti}")
        ttype = str(tr.get("type", "local"))
        tcfg = train_types.get(ttype) or {}
        tcol = sanitize_color(tr.get("color") or tcfg.get("color"), "#111827")
        bstyle = str(tcfg.get("box_style", "filled" if ttype != "local" else "none")).lower()
        tlabel = str(tr.get("type_label") or tcfg.get("short") or tcfg.get("name") or ttype)
        # Keep badge text compact
        if "/" in tlabel:
            tlabel = tlabel.split("/")[0].strip()

        canvas.add(
            "grid",
            f'<line x1="{fmt(cx0)}" y1="{fmt(ty0)}" x2="{fmt(cx0)}" y2="{fmt(ty0 + table_hdr_h + body_h)}" '
            f'stroke="{esc(border_col)}" stroke-width="0.9"/>',
        )

        hy = ty0
        tnum = str(tr.get("number", ""))
        canvas.add(
            "header",
            f'<text class="tt-min" x="{fmt(ccx)}" y="{fmt(hy + 15)}" text-anchor="middle" '
            f'font-size="9.5" font-weight="700" fill="{esc(text_secondary)}">{esc(tnum)}</text>',
        )
        hy += th_num_h

        # Type pill
        pw = min(col_w - 6.0, max(36.0, estimate_text_width(tlabel, 9.2, bold=True) + 10.0))
        if bstyle == "filled" or ttype not in ("local", "普通"):
            canvas.add(
                "header",
                f'<rect x="{fmt(ccx - pw / 2)}" y="{fmt(hy + 3.5)}" width="{fmt(pw)}" height="17" rx="3" fill="{esc(tcol)}"/>'
                f'<text x="{fmt(ccx)}" y="{fmt(hy + 15.2)}" text-anchor="middle" '
                f'font-size="9.0" font-weight="800" fill="{contrast_text_color(tcol)}">{esc(tlabel[:6])}</text>',
            )
        else:
            canvas.add(
                "header",
                f'<rect x="{fmt(ccx - pw / 2)}" y="{fmt(hy + 3.5)}" width="{fmt(pw)}" height="17" rx="3" '
                f'fill="#FFFFFF" stroke="#94A3B8" stroke-width="1"/>'
                f'<text x="{fmt(ccx)}" y="{fmt(hy + 15.2)}" text-anchor="middle" '
                f'font-size="9.0" font-weight="700" fill="{esc(text_primary)}">{esc(tlabel[:6])}</text>',
            )
        hy += th_type_h

        if has_train_names:
            tname = str(tr.get("name", ""))
            tsub = str(tr.get("name_secondary", ""))
            if tname:
                canvas.add(
                    "header",
                    f'<text x="{fmt(ccx)}" y="{fmt(hy + (14 if tsub else 20))}" text-anchor="middle" '
                    f'font-size="9.0" font-weight="800" fill="{esc(tcol)}">{esc(tname[:11])}</text>',
                )
                if tsub:
                    canvas.add(
                        "header",
                        f'<text x="{fmt(ccx)}" y="{fmt(hy + 26.5)}" text-anchor="middle" '
                        f'font-size="7.1" font-weight="600" fill="{esc(text_secondary)}">{esc(tsub[:17])}</text>',
                    )
            hy += th_name_h

        if has_train_notes:
            tnote = str(tr.get("notes") or tr.get("cars") or "")
            if tnote:
                canvas.add(
                    "header",
                    f'<text x="{fmt(ccx)}" y="{fmt(hy + 14)}" text-anchor="middle" '
                    f'font-size="8.2" font-weight="700" fill="{esc(text_secondary)}">{esc(tnote[:8])}</text>',
                )

    # ------------------------------------------------------------------
    # 3. STATION ROWS & TRAIN TIMESTAMP / `ﾚ` PASS MATRIX
    # ------------------------------------------------------------------
    by0 = ty0 + table_hdr_h
    canvas.add(
        "grid",
        f'<line x1="{fmt(tx0)}" y1="{fmt(by0)}" x2="{fmt(tx0 + table_w)}" y2="{fmt(by0)}" '
        f'stroke="#475569" stroke-width="1.5"/>',
    )

    for ri, srow in enumerate(station_rows):
        st = srow["station"]
        sid = st["id"]
        st_idx = st_id_to_idx[sid]
        rmode = srow["mode"]  # 'arr', 'dep', 'arr_only'
        is_hub = srow["is_hub"]
        ry = by0 + ri * row_h

        # Alternating background by station index so arr+dep pair shares the same tint
        rbg = "#F1F5F9" if is_hub and style.get("preset") != "jtb_jikokuhyo" else (even_bg if st_idx % 2 == 0 else odd_bg)
        canvas.add(
            "grid",
            f'<rect x="{fmt(tx0)}" y="{fmt(ry)}" width="{fmt(table_w)}" height="{fmt(row_h)}" fill="{esc(rbg)}"/>',
        )

        # Draw bottom horizontal border (dashed light rule between arr and dep of same station!)
        next_same = (ri + 1 < len(station_rows)) and (station_rows[ri + 1]["station"]["id"] == sid)
        if next_same:
            canvas.add(
                "grid",
                f'<line x1="{fmt(tx0 + km_col_w + st_col_w)}" y1="{fmt(ry + row_h)}" '
                f'x2="{fmt(tx0 + table_w)}" y2="{fmt(ry + row_h)}" '
                f'stroke="{esc(border_col)}" stroke-width="0.8" stroke-dasharray="3,2"/>',
            )
        else:
            sw_line = "1.3" if is_hub else "0.9"
            canvas.add(
                "grid",
                f'<line x1="{fmt(tx0)}" y1="{fmt(ry + row_h)}" x2="{fmt(tx0 + table_w)}" y2="{fmt(ry + row_h)}" '
                f'stroke="{esc(border_col)}" stroke-width="{sw_line}"/>',
            )

        # Station Name & km (rendered once for arr+dep pair, vertically centered across the pair!)
        prev_same = (ri > 0) and (station_rows[ri - 1]["station"]["id"] == sid)
        if not prev_same:
            span_h = row_h * 2.0 if next_same else row_h
            scy = ry + span_h * 0.5
            if has_km and st.get("km") is not None:
                canvas.add(
                    "labels",
                    f'<text class="tt-min" x="{fmt(tx0 + km_col_w - 7)}" y="{fmt(scy + 3.8)}" text-anchor="end" '
                    f'font-size="9.5" font-weight="600" fill="{esc(text_secondary)}">{fmt(float(st["km"]))}</text>',
                )
            sname = st.get("name", sid)
            ssub = st.get("name_secondary", "")
            fw = "800" if is_hub else "600"
            fs = "11.5" if is_hub else "10.6"
            sx_lbl = tx0 + km_col_w + 10.0
            canvas.add(
                "labels",
                f'<text x="{fmt(sx_lbl)}" y="{fmt(scy + 4.0)}" font-size="{fs}" font-weight="{fw}" '
                f'fill="{esc(text_primary)}">{esc(sname)}'
                + (
                    f'<tspan dx="6" font-size="8.6" font-weight="500" fill="{esc(text_secondary)}">{esc(ssub)}</tspan>'
                    if ssub
                    else ""
                )
                + "</text>",
            )

        # Arr / Dep indicator (`着` / `発`)
        ad_txt = "着" if rmode in ("arr", "arr_only") else "発"
        canvas.add(
            "labels",
            f'<text x="{fmt(tx0 + left_cols_w - ad_col_w / 2)}" y="{fmt(ry + row_h * 0.5 + 3.5)}" '
            f'text-anchor="middle" font-size="8.8" font-weight="700" fill="{esc(text_secondary)}">{ad_txt}</text>',
        )

        # Plot each train's cell for this station row
        for ti, tr in enumerate(trains):
            cx0 = tx0 + left_cols_w + ti * col_w
            ccx = cx0 + col_w * 0.5
            ccy = ry + row_h * 0.5
            tid = str(tr.get("id") or tr.get("number") or f"tr_{ti}")
            ttype = str(tr.get("type", "local"))
            tcfg = train_types.get(ttype) or {}
            tcol = sanitize_color(tr.get("color") or tcfg.get("color"), text_primary)
            is_express = ttype not in ("local", "普通")

            tmap = tr.get("times") or tr.get("stops") or {}
            raw_entry = tmap.get(sid)
            arr_s, dep_s = _extract_arr_dep(raw_entry)
            first_i, last_i = train_ranges[ti]

            cell_val: Optional[str] = None
            if rmode == "arr":
                cell_val = arr_s if arr_s else ("pass" if (first_i < st_idx <= last_i and not dep_s) else (".." if (st_idx <= first_i or st_idx > last_i) else "—"))
            elif rmode == "arr_only":
                cell_val = arr_s or dep_s
            else:
                cell_val = dep_s if dep_s else (arr_s if st_idx == last_i else None)

            if cell_val is None:
                if first_i < st_idx < last_i:
                    cell_val = "ﾚ"
                else:
                    cell_val = ".."

            v = cell_val.strip()
            g_attr = f'class="tt-train-col" data-train-id="{esc(tid)}" data-type="{esc(ttype)}" data-station-id="{esc(sid)}"'

            if v in ("ﾚ", "レ", "pass", "skip"):
                # Authentic crisp vector Jikokuhyo `ﾚ` check-hook pass glyph!
                pcol = tcol if is_express else "#64748B"
                canvas.add(
                    "cells",
                    f'<g {g_attr}>'
                    f'<path d="M {fmt(ccx - 1.5)} {fmt(ccy - 6.0)} L {fmt(ccx - 1.5)} {fmt(ccy + 4.8)} '
                    f'L {fmt(ccx + 4.2)} {fmt(ccy + 0.4)}" fill="none" stroke="{esc(pcol)}" '
                    f'stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"/>'
                    f"</g>",
                )
            elif v in ("||", "＝"):
                canvas.add(
                    "cells",
                    f'<g {g_attr}>'
                    f'<line x1="{fmt(ccx - 2.2)}" y1="{fmt(ccy - 5.5)}" x2="{fmt(ccx - 2.2)}" y2="{fmt(ccy + 5.5)}" stroke="#94A3B8" stroke-width="1.3"/>'
                    f'<line x1="{fmt(ccx + 2.2)}" y1="{fmt(ccy - 5.5)}" x2="{fmt(ccx + 2.2)}" y2="{fmt(ccy + 5.5)}" stroke="#94A3B8" stroke-width="1.3"/>'
                    f"</g>",
                )
            elif v in ("..", "・・", "—", "-"):
                canvas.add(
                    "cells",
                    f'<text {g_attr} x="{fmt(ccx)}" y="{fmt(ccy + 3.5)}" text-anchor="middle" '
                    f'font-size="10.0" fill="#CBD5E1">・・</text>',
                )
            else:
                fw_c = "800" if (is_express or is_hub) else "600"
                fc_c = tcol if is_express else text_primary
                canvas.add(
                    "cells",
                    f'<text class="tt-min tt-train-col" data-train-id="{esc(tid)}" data-type="{esc(ttype)}" data-station-id="{esc(sid)}" '
                    f'x="{fmt(ccx)}" y="{fmt(ccy + 4.2)}" text-anchor="middle" '
                    f'font-size="11.6" font-weight="{fw_c}" fill="{esc(fc_c)}">{esc(v)}</text>',
                )

    # Vertical column dividers & outer table frame
    if has_km:
        canvas.add(
            "grid",
            f'<line x1="{fmt(tx0 + km_col_w)}" y1="{fmt(ty0)}" x2="{fmt(tx0 + km_col_w)}" '
            f'y2="{fmt(by0 + body_h)}" stroke="{esc(border_col)}" stroke-width="0.9"/>',
        )
    canvas.add(
        "grid",
        f'<line x1="{fmt(tx0 + km_col_w + st_col_w)}" y1="{fmt(ty0 + table_hdr_h)}" '
        f'x2="{fmt(tx0 + km_col_w + st_col_w)}" y2="{fmt(by0 + body_h)}" stroke="{esc(border_col)}" stroke-width="0.9"/>'
        f'<line x1="{fmt(tx0 + left_cols_w)}" y1="{fmt(ty0)}" x2="{fmt(tx0 + left_cols_w)}" '
        f'y2="{fmt(by0 + body_h)}" stroke="#475569" stroke-width="1.4"/>'
        f'<rect x="{fmt(tx0)}" y="{fmt(ty0)}" width="{fmt(table_w)}" height="{fmt(table_hdr_h + body_h)}" '
        f'fill="none" stroke="#475569" stroke-width="1.5"/>',
    )

    # ------------------------------------------------------------------
    # 4. JIKOKUHYO FOOTER KEY
    # ------------------------------------------------------------------
    fy = by0 + body_h + 18.0
    canvas.add(
        "legend",
        f'<path d="M {fmt(tx0 + 6)} {fmt(fy - 8)} L {fmt(tx0 + 6)} {fmt(fy + 2)} L {fmt(tx0 + 11.5)} {fmt(fy - 2)}" '
        f'fill="none" stroke="#475569" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<text x="{fmt(tx0 + 18)}" y="{fmt(fy)}" font-size="9.2" font-weight="700" fill="{esc(text_secondary)}">'
        f'通過 (Passes non-stop)    || : 別線経由 (Via alternate route)    ・・ : 運転区間外 (Does not operate)</text>',
    )
    for fi, fn in enumerate(footnotes):
        canvas.add(
            "legend",
            f'<text x="{fmt(tx0 + 4)}" y="{fmt(fy + 16 + fi * 15)}" font-size="8.6" fill="{esc(text_secondary)}">{esc(fn)}</text>',
        )

    return canvas
