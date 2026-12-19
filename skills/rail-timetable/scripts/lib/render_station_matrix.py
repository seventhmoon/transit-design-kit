"""Japanese Station Departure Matrix (`駅時刻表` — `station_matrix`) layout engine.

Supports:
  1. Single-panel departure matrices (JR East web/poster, Minatomirai/Tokyu condensed F-Liner grid,
     Subway ring-badge boards, Kansai private rail posters).
  2. Dual / multi-panel side-by-side wall posters (`panels: [Weekday, Holiday]`), including shared
     center-hour Kansai/Hankyu layout (`shared_center_hours: true`) or independent hour columns.
"""

from __future__ import annotations
import math
from typing import Any, Dict, List, Optional, Tuple

from .svg_primitives import (
    SvgCanvas,
    contrast_text_color,
    draw_station_header_badge,
    esc,
    estimate_text_width,
    fmt,
    sanitize_color,
)


def _normalize_departure(dep: Any) -> Dict[str, Any]:
    if isinstance(dep, int):
        return {"minute": f"{dep:02d}", "type": "local", "pass": False}
    if isinstance(dep, str):
        s = dep.strip()
        if s in ("—", "-", "pass"):
            return {"minute": "—", "type": "pass", "pass": True}
        if s.isdigit():
            return {"minute": f"{int(s):02d}", "type": "local", "pass": False}
        return {"minute": s, "type": "local", "pass": False}
    if isinstance(dep, dict):
        is_pass = bool(dep.get("pass")) or str(dep.get("minute", "")).strip() in ("—", "-")
        if is_pass:
            out = dict(dep)
            out["minute"] = "—"
            out["pass"] = True
            out.setdefault("type", "pass")
            return out
        mv = dep.get("minute", 0)
        m_str = f"{int(mv):02d}" if isinstance(mv, int) or str(mv).isdigit() else str(mv)
        out = dict(dep)
        out["minute"] = m_str
        out["pass"] = False
        out.setdefault("type", "local")
        return out
    return {"minute": "00", "type": "local", "pass": False}


def _resolve_type_cfg(t_id: str, train_types: Dict[str, Any], cell_layout: str) -> Dict[str, Any]:
    raw = dict(train_types.get(t_id) or {})
    defaults = {
        "local": {"name": "普通 / Local", "color": "#111827", "box_style": "none", "short": ""},
        "rapid": {"name": "快速 / Rapid", "color": "#2563EB", "box_style": "none", "short": "快"},
        "express": {"name": "急行 / Express", "color": "#DC2626", "box_style": "none", "short": "急"},
        "sub_express": {"name": "準急 / Semi-Exp.", "color": "#16A34A", "box_style": "outlined", "short": "準"},
        "ltd_exp": {
            "name": "特急 / Ltd. Exp.",
            "color": "#EA580C" if cell_layout == "tokyu_mm" else "#DC2626",
            "box_style": "outlined" if cell_layout == "tokyu_mm" else ("filled" if cell_layout == "kansai_filled" else "none"),
            "short": "特",
        },
        "pass": {"name": "通過 / Non-stop Pass", "color": "#EA580C", "box_style": "none", "short": ""},
    }
    base = dict(defaults.get(t_id, {"name": t_id, "color": "#111827", "box_style": "none", "short": ""}))
    base.update({k: v for k, v in raw.items() if v is not None})
    return base


def _draw_departure_cell(
    canvas: SvgCanvas,
    cx: float,
    row_y: float,
    row_h: float,
    dep: Dict[str, Any],
    tcfg: Dict[str, Any],
    cell_layout: str,
    style: Dict[str, Any],
    hour_val: int,
    panel_id: str,
) -> None:
    minute_str = dep["minute"]
    t_id = str(dep.get("type", "local"))
    dest = str(dep.get("dest", "") or "")
    train_lbl = str(dep.get("label") or dep.get("train_label") or tcfg.get("short") or "")
    mark = str(dep.get("mark", "") or "")
    mark_color = sanitize_color(dep.get("mark_color"), "") if dep.get("mark_color") else ""
    prefix = str(dep.get("prefix", "") or "")
    prefix_color = sanitize_color(dep.get("prefix_color"), "#DC2626")
    note_bottom = str(dep.get("bottom", "") or "")
    color = sanitize_color(dep.get("color") or tcfg.get("color"), "#111827")
    box_style = str(dep.get("box_style") or tcfg.get("box_style") or "none").lower()
    is_italic = bool(dep.get("italic") or dep.get("non_daily"))
    underline = bool(dep.get("underline", style.get("underline_minutes", False))) and box_style == "none"

    cy = row_y + row_h * 0.5
    data_attrs = (
        f'class="tt-cell" data-panel="{esc(panel_id)}" data-hour="{hour_val}" '
        f'data-minute="{esc(minute_str)}" data-type="{esc(t_id)}" data-dest="{esc(dest)}"'
    )

    # Non-stop passing dash (e.g. Minatomirai Bashamichi F-Liner passing mark `—`)
    if dep.get("pass"):
        pcol = sanitize_color(dep.get("color") or tcfg.get("color"), "#EA580C")
        canvas.add(
            "cells",
            f'<g {data_attrs}>'
            f'<line x1="{fmt(cx - 7.5)}" y1="{fmt(cy + 4.0)}" x2="{fmt(cx + 7.5)}" y2="{fmt(cy + 4.0)}" '
            f'stroke="{esc(pcol)}" stroke-width="2.3" stroke-linecap="round"/>'
            f"</g>",
        )
        return

    parts = [f"<g {data_attrs}>"]
    fstyle_attr = ' font-style="italic"' if is_italic else ""

    if cell_layout == "jr_east":
        # Top superscript: train type / named liner abbreviation (特踊, 特湘, 快)
        if train_lbl:
            parts.append(
                f'<text x="{fmt(cx)}" y="{fmt(cy - 11.5)}" text-anchor="middle" '
                f'font-size="7.8" font-weight="700" fill="{esc(color)}">{esc(train_lbl)}</text>'
            )
        # Main minute + optional attention mark (●, ◆, ■)
        full_min = f"{minute_str}{mark}"
        min_x = cx - (3.8 if mark else 0.0)
        parts.append(
            f'<text class="tt-min" x="{fmt(min_x)}" y="{fmt(cy + 3.6)}" text-anchor="middle" '
            f'font-size="14.2" font-weight="800"{fstyle_attr} fill="{esc(color)}">{esc(minute_str)}</text>'
        )
        if underline:
            uw = 17.5 + (8.0 if mark else 0.0)
            parts.append(
                f'<line x1="{fmt(cx - uw * 0.5)}" y1="{fmt(cy + 5.8)}" '
                f'x2="{fmt(cx + uw * 0.5)}" y2="{fmt(cy + 5.8)}" '
                f'stroke="{esc(color)}" stroke-width="1.2"/>'
            )
        if mark:
            mc = mark_color or color
            parts.append(
                f'<text x="{fmt(min_x + 12.2)}" y="{fmt(cy + 2.8)}" text-anchor="start" '
                f'font-size="9.6" font-weight="800" fill="{esc(mc)}">{esc(mark)}</text>'
            )
        # Bottom subscript: destination code (小, 平, 国, 下·修)
        sub_txt = note_bottom or dest
        if sub_txt:
            sub_col = color if color != "#111827" else "#374151"
            parts.append(
                f'<text x="{fmt(cx)}" y="{fmt(cy + 15.6)}" text-anchor="middle" '
                f'font-size="8.4" font-weight="600" fill="{esc(sub_col)}">{esc(sub_txt)}</text>'
            )

    elif cell_layout == "tokyu_mm":
        # Top row above minute: [prefix][dest][mark] (e.g. `渋`, `Q渋`, `武■`, `■`)
        top_y = cy - 9.8
        if prefix or dest or mark:
            # Render multi-colored segments centered cleanly around cx
            segs: List[Tuple[str, str]] = []
            if prefix:
                segs.append((prefix, prefix_color))
            if dest:
                segs.append((dest, "#111827"))
            if mark:
                segs.append((mark, mark_color or "#DC2626"))
            tot_w = sum(estimate_text_width(t, 8.8, bold=True) for t, _ in segs)
            cur_x = cx - tot_w * 0.5
            for seg_txt, seg_col in segs:
                sw = estimate_text_width(seg_txt, 8.8, bold=True)
                parts.append(
                    f'<text x="{fmt(cur_x + sw * 0.5)}" y="{fmt(top_y)}" text-anchor="middle" '
                    f'font-size="8.8" font-weight="800" fill="{esc(seg_col)}">{esc(seg_txt)}</text>'
                )
                cur_x += sw + 0.5

        # Main condensed minute (`00`..`59`) with optional orange/colored box frame
        box_cy = cy + 4.4
        bw, bh = 25.0, 20.5
        if box_style == "outlined":
            parts.append(
                f'<rect x="{fmt(cx - bw / 2)}" y="{fmt(box_cy - bh / 2 - 0.5)}" '
                f'width="{fmt(bw)}" height="{fmt(bh)}" rx="1.5" '
                f'fill="#FFFFFF" stroke="{esc(color)}" stroke-width="1.6"/>'
            )
            num_fill = color
        elif box_style == "filled":
            parts.append(
                f'<rect x="{fmt(cx - bw / 2)}" y="{fmt(box_cy - bh / 2 - 0.5)}" '
                f'width="{fmt(bw)}" height="{fmt(bh)}" rx="2.5" fill="{esc(color)}"/>'
            )
            num_fill = contrast_text_color(color)
        else:
            num_fill = color

        parts.append(
            f'<text class="tt-min" x="{fmt(cx)}" y="{fmt(box_cy + 6.2)}" text-anchor="middle" '
            f'font-size="18.2" font-weight="800" textLength="18.5" lengthAdjust="spacingAndGlyphs"'
            f'{fstyle_attr} fill="{esc(num_fill)}">{esc(minute_str)}</text>'
        )
        if note_bottom:
            parts.append(
                f'<text x="{fmt(cx)}" y="{fmt(cy + 20.0)}" text-anchor="middle" '
                f'font-size="7.4" font-weight="700" fill="#4B5563">{esc(note_bottom)}</text>'
            )

    else:
        # kansai_filled & subway_ring (JR West, Hankyu, Hanshin, Kintetsu, Tokyo Metro, Osaka Metro)
        top_str = "".join([x for x in (prefix, dest, mark) if x])
        if top_str:
            parts.append(
                f'<text x="{fmt(cx)}" y="{fmt(cy - 10.6)}" text-anchor="middle" '
                f'font-size="8.2" font-weight="700" fill="#1F2937">{esc(top_str)}</text>'
            )
        box_cy = cy + 2.8
        bw, bh = 25.0, 18.5
        if box_style == "filled":
            parts.append(
                f'<rect x="{fmt(cx - bw / 2)}" y="{fmt(box_cy - bh / 2)}" '
                f'width="{fmt(bw)}" height="{fmt(bh)}" rx="3.5" fill="{esc(color)}"/>'
            )
            num_fill = contrast_text_color(color)
        elif box_style == "outlined":
            parts.append(
                f'<rect x="{fmt(cx - bw / 2)}" y="{fmt(box_cy - bh / 2)}" '
                f'width="{fmt(bw)}" height="{fmt(bh)}" rx="3.5" fill="#FFFFFF" '
                f'stroke="{esc(color)}" stroke-width="1.6"/>'
            )
            num_fill = color
        else:
            num_fill = color

        parts.append(
            f'<text class="tt-min" x="{fmt(cx)}" y="{fmt(box_cy + 5.2)}" text-anchor="middle" '
            f'font-size="15.4" font-weight="800"{fstyle_attr} fill="{esc(num_fill)}">{esc(minute_str)}</text>'
        )
        sub_txt = note_bottom or (train_lbl if box_style == "none" and train_lbl else "")
        if sub_txt:
            parts.append(
                f'<text x="{fmt(cx)}" y="{fmt(cy + 17.5)}" text-anchor="middle" '
                f'font-size="7.4" font-weight="700" fill="{esc(color)}">{esc(sub_txt)}</text>'
            )

    parts.append("</g>")
    canvas.add("cells", "".join(parts))


def render_station_matrix(spec: Dict[str, Any], style: Dict[str, Any]) -> SvgCanvas:
    """Compile a single-panel or multi-panel Japanese station departure timetable (`駅時刻表`)."""
    meta = spec.get("meta") or {}
    station = meta.get("station", meta.get("title", "Station Timetable"))
    station_sub = meta.get("station_secondary", "")
    station_code = meta.get("station_code", "")
    line_name = meta.get("line", "")
    direction = meta.get("direction", "")
    platform = str(meta.get("platform", "")).strip()
    effective_date = meta.get("effective_date", "")

    cell_layout = str(style.get("cell_layout", "jr_east")).lower()
    train_types = spec.get("train_types") or {}
    destinations: Dict[str, Any] = spec.get("destinations") or {}
    symbols_legend: Dict[str, str] = spec.get("symbols") or {}
    footnotes: List[str] = meta.get("footnotes") or ([] if not meta.get("footnote") else [str(meta["footnote"])])

    # Normalize panels (single panel or side-by-side Weekday + Holiday)
    raw_panels = spec.get("panels")
    if not raw_panels:
        raw_panels = [
            {
                "id": "main",
                "day_type": meta.get("day_type", "平日 / Weekdays"),
                "is_holiday": bool(meta.get("is_holiday", False)),
                "hours": spec.get("hours") or [],
            }
        ]

    panels: List[Dict[str, Any]] = []
    all_hours_ordered: List[int] = []
    seen_hr = set()
    for pi, rp in enumerate(raw_panels):
        pid = str(rp.get("id") or f"panel_{pi}")
        hmap: Dict[int, List[Dict[str, Any]]] = {}
        for hrow in rp.get("hours") or []:
            hr = int(hrow["hour"])
            if hr not in seen_hr:
                seen_hr.add(hr)
                all_hours_ordered.append(hr)
            hmap[hr] = [_normalize_departure(d) for d in (hrow.get("departures") or [])]
        if "is_holiday" in rp and rp["is_holiday"] is not None:
            is_hol = bool(rp["is_holiday"])
        else:
            is_hol = any(
                k in str(rp.get("day_type", "")).lower()
                for k in ("休", "日曜", "holiday", "saturday", "weekend")
            )
        panels.append(
            {
                "id": pid,
                "title": rp.get("day_type", rp.get("title", "平日 / Weekdays" if pi == 0 else "土・休日 / Holidays")),
                "is_holiday": is_hol,
                "hours_map": hmap,
                "max_deps": max([len(v) for v in hmap.values()] + [6]),
            }
        )

    num_panels = len(panels)
    shared_center_hours = bool(style.get("shared_center_hours", False)) and num_panels == 2

    # Sizing metrics
    cell_w = float(style.get("cell_width", 35.0 if cell_layout == "tokyu_mm" else 42.0))
    row_h = float(style.get("row_height", 43.0 if cell_layout == "tokyu_mm" else 46.0))
    hour_col_w = 46.0 if style.get("hour_box_style") == "solid_square" else 44.0
    outer_pad = 22.0
    panel_gap = 18.0

    panel_body_widths = [max(260.0, pnl["max_deps"] * cell_w + 20.0) for pnl in panels]
    if shared_center_hours:
        grid_total_w = panel_body_widths[0] + hour_col_w + panel_body_widths[1]
    else:
        grid_total_w = sum(hour_col_w + w for w in panel_body_widths) + max(0, num_panels - 1) * panel_gap

    canvas_w = max(620.0, outer_pad * 2 + grid_total_w)
    # Expand single panel right edge cleanly if canvas_w minimum kicked in
    if num_panels == 1:
        panel_body_widths[0] = canvas_w - outer_pad * 2 - hour_col_w

    header_h = 94.0
    tab_h = 34.0
    rows_h = len(all_hours_ordered) * row_h

    # Pre-layout bottom legend rows to determine exact footer height
    inner_w = canvas_w - outer_pad * 2
    used_types: List[str] = []
    for tid in train_types:
        used_types.append(tid)
    for pnl in panels:
        for deps in pnl["hours_map"].values():
            for d in deps:
                tp = "pass" if d.get("pass") else str(d.get("type", "local"))
                if tp not in used_types:
                    used_types.append(tp)

    # Calculate legend sections
    type_items = [(tid, _resolve_type_cfg(tid, train_types, cell_layout)) for tid in used_types]
    dest_items = list(destinations.items())
    sym_items = list(symbols_legend.items())

    def _count_wrapped_rows(labels: List[str], item_pad: float, avail_w: float) -> int:
        if not labels:
            return 0
        rows = 1
        cx_acc = 0.0
        for lb in labels:
            iw = estimate_text_width(lb, 9.4, bold=True) + item_pad
            if cx_acc > 0 and cx_acc + iw > avail_w:
                rows += 1
                cx_acc = iw
            else:
                cx_acc += iw
        return rows

    avail_leg_w = inner_w - 28.0
    n_type_rows = _count_wrapped_rows([cfg.get("name", tid) for tid, cfg in type_items], 54.0, avail_leg_w)
    n_dest_rows = _count_wrapped_rows([f"{k} = {v}" for k, v in dest_items], 30.0, avail_leg_w)
    n_sym_rows = _count_wrapped_rows([f"{k} = {v}" for k, v in sym_items], 28.0, avail_leg_w)

    legend_h = 18.0
    if n_type_rows:
        legend_h += 18.0 + n_type_rows * 23.0 + 8.0
    if n_dest_rows:
        legend_h += 18.0 + n_dest_rows * 19.0 + 8.0
    if n_sym_rows:
        legend_h += 18.0 + n_sym_rows * 19.0 + 8.0
    if footnotes:
        legend_h += len(footnotes) * 15.5 + 8.0
    if effective_date:
        legend_h += 18.0

    grid_top_y = outer_pad + header_h + tab_h
    canvas_h = grid_top_y + rows_h + 18.0 + legend_h + outer_pad

    canvas = SvgCanvas(canvas_w, canvas_h, style, title=f"{station} — {line_name} Timetable")

    header_bg = style.get("header_bg", "#1E293B")
    header_text = style.get("header_text", "#FFFFFF")
    accent_color = style.get("accent_color", "#008940")
    text_primary = style.get("text_primary", "#111827")
    text_secondary = style.get("text_secondary", "#4B5563")

    # ------------------------------------------------------------------
    # 1. TOP STATION & LINE HEADER BANNER
    # ------------------------------------------------------------------
    hx = outer_pad
    hy = outer_pad
    canvas.add(
        "header",
        f'<rect x="{fmt(hx)}" y="{fmt(hy)}" width="{fmt(inner_w)}" height="{fmt(header_h - 8)}" '
        f'rx="6" fill="{esc(header_bg)}"/>'
        f'<rect x="{fmt(hx)}" y="{fmt(hy)}" width="{fmt(inner_w)}" height="6" rx="3" fill="{esc(accent_color)}"/>',
    )

    cur_hx = hx + 18.0
    if station_code:
        bw = draw_station_header_badge(
            canvas=canvas,
            cx=cur_hx + 17.0,
            cy=hy + 44.0,
            code=station_code,
            color=meta.get("badge_color", accent_color),
            badge_style=style.get("station_badge_style", "circle_ring"),
            scale=1.08,
            layer="header",
        )
        cur_hx += bw + 14.0

    if platform:
        pw = max(42.0, estimate_text_width(platform, 15.0, bold=True) + 18.0)
        canvas.add(
            "header",
            f'<rect x="{fmt(cur_hx)}" y="{fmt(hy + 25)}" width="{fmt(pw)}" height="36" rx="5" '
            f'fill="#FFFFFF" fill-opacity="0.16" stroke="#FFFFFF" stroke-opacity="0.45" stroke-width="1.2"/>'
            f'<text x="{fmt(cur_hx + pw / 2)}" y="{fmt(hy + 48.5)}" text-anchor="middle" '
            f'font-size="15.5" font-weight="800" fill="{esc(header_text)}">{esc(platform)}</text>',
        )
        cur_hx += pw + 14.0

    # Station Name + Secondary + separate Line & Direction rows so right-hand metadata never collides
    st_display = f"{station}  {station_sub}".strip() if station_sub else station
    canvas.add(
        "header",
        f'<text x="{fmt(cur_hx)}" y="{fmt(hy + 33)}" font-size="20.5" font-weight="800" '
        f'fill="{esc(header_text)}">{esc(st_display)}</text>',
    )
    if line_name and direction:
        canvas.add(
            "header",
            f'<text x="{fmt(cur_hx)}" y="{fmt(hy + 53)}" font-size="11.6" font-weight="700" '
            f'fill="{esc(header_text)}" fill-opacity="0.92">{esc(line_name)}</text>'
            f'<text x="{fmt(cur_hx)}" y="{fmt(hy + 71)}" font-size="10.8" font-weight="600" '
            f'fill="{esc(header_text)}" fill-opacity="0.80">{esc(direction)}</text>',
        )
    else:
        only_sub = line_name or direction
        if only_sub:
            canvas.add(
                "header",
                f'<text x="{fmt(cur_hx)}" y="{fmt(hy + 56)}" font-size="11.6" font-weight="600" '
                f'fill="{esc(header_text)}" fill-opacity="0.88">{esc(only_sub)}</text>',
            )

    if effective_date:
        canvas.add(
            "header",
            f'<text x="{fmt(hx + inner_w - 16)}" y="{fmt(hy + 32)}" text-anchor="end" '
            f'font-size="10.2" font-weight="700" fill="{esc(header_text)}" fill-opacity="0.86">{esc(effective_date)}</text>',
        )
    if meta.get("operator"):
        canvas.add(
            "header",
            f'<text x="{fmt(hx + inner_w - 16)}" y="{fmt(hy + 51)}" text-anchor="end" '
            f'font-size="9.5" font-weight="600" fill="{esc(header_text)}" fill-opacity="0.72">{esc(meta["operator"])}</text>',
        )

    # ------------------------------------------------------------------
    # 2. DAY-TYPE TABS & HOUR × MINUTE MATRIX (Single or Multi-Panel)
    # ------------------------------------------------------------------
    tab_y = outer_pad + header_h - 2.0

    # Compute X ranges of each panel
    panel_x_specs: List[Tuple[float, float, float, bool]] = []
    # Tuple: (hour_x, body_x, body_w, align_right_to_center)
    if shared_center_hours:
        lx_body = outer_pad
        lw_body = panel_body_widths[0]
        cx_hour = lx_body + lw_body
        rx_body = cx_hour + hour_col_w
        rw_body = panel_body_widths[1]
        panel_x_specs.append((cx_hour, lx_body, lw_body, False))
        panel_x_specs.append((cx_hour, rx_body, rw_body, False))
    else:
        px = outer_pad
        for pi in range(num_panels):
            bw = panel_body_widths[pi]
            panel_x_specs.append((px, px + hour_col_w, bw, False))
            px += hour_col_w + bw + panel_gap

    # Draw Day-Type Subheaders
    if shared_center_hours:
        # Left Weekday Banner | Center "時 Hour" | Right Holiday Banner
        for pi, pnl in enumerate(panels):
            _, bx, bw, _ = panel_x_specs[pi]
            tbg = style.get("holiday_tab_bg" if pnl["is_holiday"] else "weekday_tab_bg", "#1E293B")
            ttxt = style.get("holiday_tab_text" if pnl["is_holiday"] else "weekday_tab_text", "#FFFFFF")
            canvas.add(
                "header",
                f'<rect x="{fmt(bx)}" y="{fmt(tab_y)}" width="{fmt(bw)}" height="{fmt(tab_h - 4)}" rx="4" fill="{esc(tbg)}"/>'
                f'<text x="{fmt(bx + bw / 2)}" y="{fmt(tab_y + 20)}" text-anchor="middle" '
                f'font-size="12.5" font-weight="800" fill="{esc(ttxt)}">{esc(pnl["title"])}</text>',
            )
        cx_hr = panel_x_specs[0][0]
        canvas.add(
            "header",
            f'<rect x="{fmt(cx_hr)}" y="{fmt(tab_y)}" width="{fmt(hour_col_w)}" height="{fmt(tab_h - 4)}" rx="3" fill="#334155"/>'
            f'<text x="{fmt(cx_hr + hour_col_w / 2)}" y="{fmt(tab_y + 20)}" text-anchor="middle" '
            f'font-size="11.0" font-weight="800" fill="#FFFFFF">時</text>',
        )
    elif num_panels == 1 and cell_layout == "jr_east":
        # Authentic JR East wide Weekday bar + right-hand Holiday reference pill
        pnl = panels[0]
        tbg = style.get("holiday_tab_bg" if pnl["is_holiday"] else "weekday_tab_bg", "#DDF2FD")
        ttxt = style.get("holiday_tab_text" if pnl["is_holiday"] else "weekday_tab_text", "#0F172A")
        canvas.add(
            "header",
            f'<rect x="{fmt(outer_pad)}" y="{fmt(tab_y)}" width="{fmt(inner_w)}" height="{fmt(tab_h - 4)}" '
            f'rx="3" fill="{esc(tbg)}"/>'
            f'<text x="{fmt(outer_pad + inner_w / 2)}" y="{fmt(tab_y + 20)}" text-anchor="middle" '
            f'font-size="12.5" font-weight="800" fill="{esc(ttxt)}">{esc(pnl["title"])}</text>',
        )
    else:
        for pi, pnl in enumerate(panels):
            hx_p, bx, bw, _ = panel_x_specs[pi]
            tot_pw = hour_col_w + bw
            tbg = style.get("holiday_tab_bg" if pnl["is_holiday"] else "weekday_tab_bg", "#2B539B")
            ttxt = style.get("holiday_tab_text" if pnl["is_holiday"] else "weekday_tab_text", "#FFFFFF")
            canvas.add(
                "header",
                f'<rect x="{fmt(hx_p)}" y="{fmt(tab_y)}" width="{fmt(tot_pw)}" height="{fmt(tab_h - 4)}" '
                f'rx="4" fill="{esc(tbg)}"/>'
                f'<text x="{fmt(hx_p + tot_pw / 2)}" y="{fmt(tab_y + 20)}" text-anchor="middle" '
                f'font-size="12.5" font-weight="800" fill="{esc(ttxt)}">{esc(pnl["title"])}</text>',
            )

    # Draw Hour Rows & Departure Cells
    even_bg = style.get("row_even_bg", "#FFFFFF")
    odd_bg = style.get("row_odd_bg", "#F6F7F9")
    border_col = style.get("grid_border", "#E5E7EB")
    solid_hour_sq = style.get("hour_box_style") == "solid_square"

    for r_idx, hr in enumerate(all_hours_ordered):
        ry = grid_top_y + r_idx * row_h
        rbg = even_bg if (r_idx % 2 == 0) else odd_bg

        for pi, pnl in enumerate(panels):
            hx_p, bx, bw, _ = panel_x_specs[pi]

            if solid_hour_sq and not shared_center_hours:
                # Tokyu / Minatomirai / Subway solid colored hour square + row band
                canvas.add(
                    "grid",
                    f'<rect x="{fmt(bx)}" y="{fmt(ry + 1.5)}" width="{fmt(bw)}" height="{fmt(row_h - 3.0)}" '
                    f'fill="{esc(rbg)}"/>',
                )
                sq_col = (
                    style.get("hour_holiday_bg", style.get("holiday_tab_bg", "#C83E37"))
                    if pnl["is_holiday"]
                    else style.get("hour_bg", "#2B539B")
                )
                canvas.add(
                    "grid",
                    f'<rect x="{fmt(hx_p)}" y="{fmt(ry + 1.5)}" width="{fmt(hour_col_w - 5.0)}" '
                    f'height="{fmt(row_h - 3.0)}" rx="2" fill="{esc(sq_col)}"/>'
                    f'<text class="tt-min" x="{fmt(hx_p + (hour_col_w - 5.0) / 2)}" y="{fmt(ry + row_h * 0.5 + 7.2)}" '
                    f'text-anchor="middle" font-size="21" font-weight="800" fill="{esc(style.get("hour_text", "#FFFFFF"))}">{hr}</text>',
                )
            else:
                # Full row background + thin horizontal rule
                row_x = bx if shared_center_hours else hx_p
                row_w = bw if shared_center_hours else (hour_col_w + bw)
                canvas.add(
                    "grid",
                    f'<rect x="{fmt(row_x)}" y="{fmt(ry)}" width="{fmt(row_w)}" height="{fmt(row_h)}" fill="{esc(rbg)}"/>'
                    f'<line x1="{fmt(row_x)}" y1="{fmt(ry + row_h)}" x2="{fmt(row_x + row_w)}" y2="{fmt(ry + row_h)}" '
                    f'stroke="{esc(border_col)}" stroke-width="1"/>',
                )
                if not shared_center_hours:
                    h_bg = style.get("hour_bg", "transparent")
                    if h_bg and h_bg != "transparent":
                        canvas.add(
                            "grid",
                            f'<rect x="{fmt(hx_p)}" y="{fmt(ry)}" width="{fmt(hour_col_w)}" height="{fmt(row_h)}" fill="{esc(h_bg)}"/>'
                            f'<line x1="{fmt(hx_p)}" y1="{fmt(ry + row_h)}" x2="{fmt(hx_p + hour_col_w)}" y2="{fmt(ry + row_h)}" '
                            f'stroke="{esc(border_col)}" stroke-width="1"/>',
                        )
                    canvas.add(
                        "labels",
                        f'<text class="tt-min" x="{fmt(hx_p + hour_col_w / 2)}" y="{fmt(ry + row_h * 0.5 + 5.2)}" '
                        f'text-anchor="middle" font-size="14.5" font-weight="800" '
                        f'fill="{esc(style.get("hour_text", text_primary))}">{hr}</text>',
                    )

            # Plot departures in this panel's hour row
            deps = pnl["hours_map"].get(hr) or []
            for di, dep in enumerate(deps):
                cx = bx + 12.0 + (di + 0.5) * cell_w
                t_key = "pass" if dep.get("pass") else str(dep.get("type", "local"))
                tcfg = _resolve_type_cfg(t_key, train_types, cell_layout)
                _draw_departure_cell(
                    canvas=canvas,
                    cx=cx,
                    row_y=ry,
                    row_h=row_h,
                    dep=dep,
                    tcfg=tcfg,
                    cell_layout=cell_layout,
                    style=style,
                    hour_val=hr,
                    panel_id=pnl["id"],
                )

        if shared_center_hours:
            cx_hr = panel_x_specs[0][0]
            h_bg = style.get("hour_bg", "#E2E8F0")
            if h_bg == "transparent":
                h_bg = "#E2E8F0"
            canvas.add(
                "grid",
                f'<rect x="{fmt(cx_hr)}" y="{fmt(ry)}" width="{fmt(hour_col_w)}" height="{fmt(row_h)}" fill="{esc(h_bg)}"/>'
                f'<line x1="{fmt(cx_hr)}" y1="{fmt(ry + row_h)}" x2="{fmt(cx_hr + hour_col_w)}" y2="{fmt(ry + row_h)}" '
                f'stroke="{esc(border_col)}" stroke-width="1"/>'
                f'<line x1="{fmt(cx_hr)}" y1="{fmt(ry)}" x2="{fmt(cx_hr)}" y2="{fmt(ry + row_h)}" stroke="#94A3B8" stroke-width="1"/>'
                f'<line x1="{fmt(cx_hr + hour_col_w)}" y1="{fmt(ry)}" x2="{fmt(cx_hr + hour_col_w)}" y2="{fmt(ry + row_h)}" stroke="#94A3B8" stroke-width="1"/>',
            )
            canvas.add(
                "labels",
                f'<text class="tt-min" x="{fmt(cx_hr + hour_col_w / 2)}" y="{fmt(ry + row_h * 0.5 + 5.5)}" '
                f'text-anchor="middle" font-size="15.5" font-weight="800" '
                f'fill="{esc(style.get("hour_text", "#0F172A"))}">{hr}</text>',
            )

    # Outer border around non-solid-square table panels
    if not solid_hour_sq:
        if shared_center_hours:
            canvas.add(
                "grid",
                f'<rect x="{fmt(outer_pad)}" y="{fmt(grid_top_y)}" width="{fmt(grid_total_w)}" height="{fmt(rows_h)}" '
                f'fill="none" stroke="#CBD5E1" stroke-width="1.2"/>',
            )
        else:
            for hx_p, _, bw, _ in panel_x_specs:
                canvas.add(
                    "grid",
                    f'<rect x="{fmt(hx_p)}" y="{fmt(grid_top_y)}" width="{fmt(hour_col_w + bw)}" height="{fmt(rows_h)}" '
                    f'fill="none" stroke="#CBD5E1" stroke-width="1.2"/>',
                )

    # ------------------------------------------------------------------
    # 3. STRUCTURED 3-SECTION LEGEND FOOTER (Train Types · Destinations · Marks)
    # ------------------------------------------------------------------
    leg_y0 = grid_top_y + rows_h + 14.0
    canvas.add(
        "legend",
        f'<rect x="{fmt(outer_pad)}" y="{fmt(leg_y0)}" width="{fmt(inner_w)}" height="{fmt(legend_h)}" '
        f'rx="6" fill="#F8FAFC" stroke="#E2E8F0" stroke-width="1.2"/>',
    )

    cur_ly = leg_y0 + 18.0
    lx0 = outer_pad + 14.0

    # Section A: Train Types
    if type_items:
        canvas.add(
            "legend",
            f'<text x="{fmt(lx0)}" y="{fmt(cur_ly)}" font-size="10.2" font-weight="800" '
            f'fill="{esc(text_primary)}">種別・列車名 / Train Types</text>',
        )
        cur_ly += 18.0
        cx_acc = 0.0
        for tid, cfg in type_items:
            tname = cfg.get("name", tid)
            tcol = sanitize_color(cfg.get("color"), "#111827")
            bstyle = str(cfg.get("box_style", "none")).lower()
            iw = estimate_text_width(tname, 9.4, bold=True) + 54.0
            if cx_acc > 0 and cx_acc + iw > avail_leg_w:
                cur_ly += 23.0
                cx_acc = 0.0
            ix = lx0 + cx_acc
            # Mini visual swatch matching the actual cell style!
            if tid == "pass":
                canvas.add(
                    "legend",
                    f'<line x1="{fmt(ix + 3)}" y1="{fmt(cur_ly - 3.5)}" x2="{fmt(ix + 19)}" y2="{fmt(cur_ly - 3.5)}" '
                    f'stroke="{esc(tcol)}" stroke-width="2.4" stroke-linecap="round"/>',
                )
            elif bstyle == "filled":
                canvas.add(
                    "legend",
                    f'<rect x="{fmt(ix)}" y="{fmt(cur_ly - 12.5)}" width="24" height="16" rx="3" fill="{esc(tcol)}"/>'
                    f'<text class="tt-min" x="{fmt(ix + 12)}" y="{fmt(cur_ly - 0.8)}" text-anchor="middle" '
                    f'font-size="11" font-weight="800" fill="{contrast_text_color(tcol)}">00</text>',
                )
            elif bstyle == "outlined":
                canvas.add(
                    "legend",
                    f'<rect x="{fmt(ix)}" y="{fmt(cur_ly - 12.5)}" width="24" height="16" rx="2" fill="#FFFFFF" '
                    f'stroke="{esc(tcol)}" stroke-width="1.6"/>'
                    f'<text class="tt-min" x="{fmt(ix + 12)}" y="{fmt(cur_ly - 0.8)}" text-anchor="middle" '
                    f'font-size="11" font-weight="800" fill="{esc(tcol)}">00</text>',
                )
            else:
                sh = cfg.get("short", "")
                sample = f"{sh} 00".strip() if (sh and cell_layout == "jr_east") else "00"
                canvas.add(
                    "legend",
                    f'<text class="tt-min" x="{fmt(ix + 12)}" y="{fmt(cur_ly - 0.5)}" text-anchor="middle" '
                    f'font-size="11.5" font-weight="800" fill="{esc(tcol)}">{esc(sample)}</text>',
                )
            canvas.add(
                "legend",
                f'<text x="{fmt(ix + 30)}" y="{fmt(cur_ly - 0.8)}" font-size="9.4" font-weight="700" '
                f'fill="{esc(text_primary)}">{esc(tname)}</text>',
            )
            cx_acc += iw
        cur_ly += 22.0

    # Section B: Destinations
    if dest_items:
        canvas.add(
            "legend",
            f'<text x="{fmt(lx0)}" y="{fmt(cur_ly)}" font-size="10.2" font-weight="800" '
            f'fill="{esc(text_primary)}">行先・経由 / Destinations</text>',
        )
        cur_ly += 16.5
        cx_acc = 0.0
        for dcode, dname in dest_items:
            entry_txt = f"{dcode} = {dname}"
            iw = estimate_text_width(entry_txt, 9.4, bold=True) + 30.0
            if cx_acc > 0 and cx_acc + iw > avail_leg_w:
                cur_ly += 19.0
                cx_acc = 0.0
            ix = lx0 + cx_acc
            canvas.add(
                "legend",
                f'<text x="{fmt(ix)}" y="{fmt(cur_ly)}" font-size="9.4" font-weight="800" fill="{esc(text_primary)}">'
                f'{esc(dcode)}<tspan font-weight="500" fill="{esc(text_secondary)}"> : {esc(dname)}</tspan></text>',
            )
            cx_acc += iw
        cur_ly += 20.0

    # Section C: Attention Symbols
    if sym_items:
        canvas.add(
            "legend",
            f'<text x="{fmt(lx0)}" y="{fmt(cur_ly)}" font-size="10.2" font-weight="800" '
            f'fill="{esc(text_primary)}">記号・ご案内 / Marks &amp; Notes</text>',
        )
        cur_ly += 16.5
        cx_acc = 0.0
        for scode, sdesc in sym_items:
            entry_txt = f"{scode} = {sdesc}"
            iw = estimate_text_width(entry_txt, 9.4, bold=True) + 28.0
            if cx_acc > 0 and cx_acc + iw > avail_leg_w:
                cur_ly += 19.0
                cx_acc = 0.0
            ix = lx0 + cx_acc
            canvas.add(
                "legend",
                f'<text x="{fmt(ix)}" y="{fmt(cur_ly)}" font-size="9.4" font-weight="800" fill="{esc(text_primary)}">'
                f'{esc(scode)}<tspan font-weight="500" fill="{esc(text_secondary)}"> : {esc(sdesc)}</tspan></text>',
            )
            cx_acc += iw
        cur_ly += 18.0

    for fn in footnotes:
        canvas.add(
            "legend",
            f'<text x="{fmt(lx0)}" y="{fmt(cur_ly)}" font-size="8.6" fill="{esc(text_secondary)}">{esc(fn)}</text>',
        )
        cur_ly += 15.0

    if effective_date:
        canvas.add(
            "legend",
            f'<text x="{fmt(outer_pad + inner_w - 14)}" y="{fmt(leg_y0 + legend_h - 8)}" text-anchor="end" '
            f'font-size="8.8" font-weight="700" fill="{esc(text_secondary)}">{esc(effective_date)}</text>',
        )

    return canvas
