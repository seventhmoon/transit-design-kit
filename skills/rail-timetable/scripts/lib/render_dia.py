"""Japanese Graphical Train Operation Diagram (`ダイヤグラム` / *Dia* — `train_diagram`) layout engine.

Plots Time (X-axis) against Stations spaced by distance `km` (Y-axis) on an authentic
Japanese *Sujishi* railway diagram grid, visualizing train speeds, dwell plateaus,
express overtakes (`緩急接続・待避`), and single-track crossings (`列車交換`).
"""

from __future__ import annotations
import math
from typing import Any, Dict, List, Optional, Tuple

from .svg_primitives import (
    SvgCanvas,
    esc,
    estimate_text_width,
    fmt,
    format_minutes_hhmm,
    parse_time_to_minutes,
    sanitize_color,
)


def render_train_diagram(spec: Dict[str, Any], style: Dict[str, Any]) -> SvgCanvas:
    """Compile a graphical Japanese railway *Dia* (`列車運行図表 / ダイヤグラム`) SVG."""
    meta = spec.get("meta") or {}
    title = meta.get("title", f"{meta.get('line', 'Railway Line')} Train Operation Diagram (ダイヤグラム)")
    subtitle = meta.get("subtitle", meta.get("day_type", "平日 / Weekdays"))
    effective_date = meta.get("effective_date", "")

    stations: List[Dict[str, Any]] = spec.get("stations") or []
    trains: List[Dict[str, Any]] = spec.get("trains") or []
    train_types: Dict[str, Any] = spec.get("train_types") or {}

    # 1. Compute Y coordinates of stations proportional to `km` (with minimum readable gap)
    kms: List[float] = []
    has_explicit_km = any(st.get("km") is not None for st in stations)
    cur_km = 0.0
    for idx, st in enumerate(stations):
        if has_explicit_km and st.get("km") is not None:
            cur_km = float(st["km"])
        else:
            cur_km = float(idx) * 2.5
        kms.append(cur_km)

    min_row_gap = float(style.get("min_station_gap", 28.0))
    px_per_km = float(style.get("px_per_km", 14.0))
    rel_y: List[float] = [0.0]
    for i in range(1, len(stations)):
        dkm = abs(kms[i] - kms[i - 1])
        dy = max(min_row_gap, dkm * px_per_km)
        rel_y.append(rel_y[-1] + dy)
    plot_h = max(240.0, rel_y[-1] if rel_y else 240.0)

    # 2. Compute X time window [t_start, t_end] in minutes
    all_mins: List[float] = []
    parsed_train_pts: List[Tuple[Dict[str, Any], List[Tuple[float, int, str]]]] = []
    st_id_to_idx = {st["id"]: i for i, st in enumerate(stations)}

    for tr in trains:
        tmap = tr.get("times") or tr.get("stops") or {}
        pts_raw: List[Tuple[int, float, float]] = []
        # Maintain station order matching train's travel direction (downbound vs upbound!)
        entries_with_idx: List[Tuple[int, Optional[float], Optional[float]]] = []
        for sid, val in tmap.items():
            if sid not in st_id_to_idx:
                continue
            s_idx = st_id_to_idx[sid]
            if isinstance(val, dict):
                am = parse_time_to_minutes(str(val["arr"])) if val.get("arr") else None
                dm = parse_time_to_minutes(str(val["dep"])) if val.get("dep") else None
            elif isinstance(val, str):
                am = None
                dm = parse_time_to_minutes(val)
            else:
                am, dm = None, None
            if am is not None or dm is not None:
                entries_with_idx.append((s_idx, am, dm))
                if am is not None:
                    all_mins.append(am)
                if dm is not None:
                    all_mins.append(dm)

        # Sort points chronologically by earliest timestamp at each station
        entries_with_idx.sort(key=lambda item: item[1] if item[1] is not None else (item[2] or 0.0))
        poly: List[Tuple[float, int, str]] = []
        for s_idx, am, dm in entries_with_idx:
            if am is not None:
                poly.append((am, s_idx, "arr"))
            if dm is not None and dm != am:
                poly.append((dm, s_idx, "dep"))
        if len(poly) >= 2:
            parsed_train_pts.append((tr, poly))

    t_min_raw = min(all_mins) if all_mins else 420.0
    t_max_raw = max(all_mins) if all_mins else 540.0

    if meta.get("time_start"):
        ts = parse_time_to_minutes(str(meta["time_start"]))
        if ts is not None:
            t_min_raw = ts
    if meta.get("time_end"):
        te = parse_time_to_minutes(str(meta["time_end"]))
        if te is not None:
            t_max_raw = te

    # Snap time window cleanly to 10-minute boundaries
    t_start = math.floor((t_min_raw - 4.0) / 10.0) * 10.0
    t_end = math.ceil((t_max_raw + 4.0) / 10.0) * 10.0
    if t_end <= t_start:
        t_end = t_start + 60.0

    px_per_min = float(style.get("px_per_minute", 7.2))
    plot_w = max(560.0, (t_end - t_start) * px_per_min)

    # Margins & canvas size
    outer_pad = 22.0
    max_st_lbl = max(
        [
            estimate_text_width(
                f"{st.get('name', '')} {st.get('name_secondary', '')}".strip(),
                10.8,
                bold=True,
            )
            for st in stations
        ]
        + [110.0]
    )
    left_label_w = max(140.0, max_st_lbl + (56.0 if has_explicit_km else 18.0))
    right_label_w = 56.0

    top_banner_h = 74.0
    time_axis_h = 26.0
    footer_h = 54.0

    plot_x0 = outer_pad + left_label_w
    plot_y0 = outer_pad + top_banner_h + time_axis_h
    canvas_w = plot_x0 + plot_w + right_label_w + outer_pad
    canvas_h = plot_y0 + plot_h + time_axis_h + footer_h + outer_pad

    canvas = SvgCanvas(canvas_w, canvas_h, style, title=title)

    header_bg = style.get("header_bg", "#0F172A")
    header_text = style.get("header_text", "#FFFFFF")
    accent_color = style.get("accent_color", "#15803D")
    grid_hour = style.get("dia_grid_hour", "#16A34A")
    grid_major = style.get("dia_grid_major", "#86EFAC")
    grid_minor = style.get("dia_grid_minor", "#DCFCE7")
    text_primary = style.get("text_primary", "#0F172A")
    text_secondary = style.get("text_secondary", "#475569")

    def _tx(m: float) -> float:
        return plot_x0 + (m - t_start) * px_per_min

    def _sy(idx: int) -> float:
        return plot_y0 + rel_y[idx]

    # ------------------------------------------------------------------
    # 1. HEADER BANNER
    # ------------------------------------------------------------------
    tot_inner_w = canvas_w - outer_pad * 2
    canvas.add(
        "header",
        f'<rect x="{fmt(outer_pad)}" y="{fmt(outer_pad)}" width="{fmt(tot_inner_w)}" height="{fmt(top_banner_h - 10)}" '
        f'rx="6" fill="{esc(header_bg)}"/>'
        f'<rect x="{fmt(outer_pad)}" y="{fmt(outer_pad)}" width="{fmt(tot_inner_w)}" height="5.5" rx="2.5" fill="{esc(accent_color)}"/>'
        f'<text x="{fmt(outer_pad + 18)}" y="{fmt(outer_pad + 30)}" font-size="19" font-weight="800" fill="{esc(header_text)}">{esc(title)}</text>',
    )
    sub_str = "  ·  ".join([x for x in (subtitle, effective_date) if x])
    if sub_str:
        canvas.add(
            "header",
            f'<text x="{fmt(outer_pad + 18)}" y="{fmt(outer_pad + 50)}" font-size="11" font-weight="600" '
            f'fill="{esc(header_text)}" fill-opacity="0.86">{esc(sub_str)}</text>',
        )

    # ------------------------------------------------------------------
    # 2. AUTHENTIC JAPANESE DIA TIME × DISTANCE RULING GRID
    # ------------------------------------------------------------------
    canvas.add(
        "backdrop",
        f'<rect x="{fmt(plot_x0)}" y="{fmt(plot_y0)}" width="{fmt(plot_w)}" height="{fmt(plot_h)}" fill="#FFFFFF"/>',
    )

    minor_step = 2 if px_per_min >= 5.0 else 5
    m_cur = int(round(t_start))
    m_end = int(round(t_end))
    for m in range(m_cur, m_end + 1):
        x = _tx(float(m))
        if m % 60 == 0:
            canvas.add(
                "grid",
                f'<line x1="{fmt(x)}" y1="{fmt(plot_y0)}" x2="{fmt(x)}" y2="{fmt(plot_y0 + plot_h)}" '
                f'stroke="{esc(grid_hour)}" stroke-width="1.6"/>',
            )
            lbl = format_minutes_hhmm(float(m))
            canvas.add(
                "labels",
                f'<text class="tt-min" x="{fmt(x)}" y="{fmt(plot_y0 - 8)}" text-anchor="middle" '
                f'font-size="11.0" font-weight="800" fill="{esc(text_primary)}">{esc(lbl)}</text>'
                f'<text class="tt-min" x="{fmt(x)}" y="{fmt(plot_y0 + plot_h + 16)}" text-anchor="middle" '
                f'font-size="11.0" font-weight="800" fill="{esc(text_primary)}">{esc(lbl)}</text>',
            )
        elif m % 10 == 0:
            sw = "1.1" if m % 30 == 0 else "0.85"
            canvas.add(
                "grid",
                f'<line x1="{fmt(x)}" y1="{fmt(plot_y0)}" x2="{fmt(x)}" y2="{fmt(plot_y0 + plot_h)}" '
                f'stroke="{esc(grid_major)}" stroke-width="{sw}"/>',
            )
            mm_only = f":{m % 60:02d}"
            canvas.add(
                "labels",
                f'<text class="tt-min" x="{fmt(x)}" y="{fmt(plot_y0 - 8)}" text-anchor="middle" '
                f'font-size="8.8" font-weight="600" fill="{esc(text_secondary)}">{mm_only}</text>'
                f'<text class="tt-min" x="{fmt(x)}" y="{fmt(plot_y0 + plot_h + 15)}" text-anchor="middle" '
                f'font-size="8.8" font-weight="600" fill="{esc(text_secondary)}">{mm_only}</text>',
            )
        elif m % minor_step == 0:
            canvas.add(
                "grid",
                f'<line x1="{fmt(x)}" y1="{fmt(plot_y0)}" x2="{fmt(x)}" y2="{fmt(plot_y0 + plot_h)}" '
                f'stroke="{esc(grid_minor)}" stroke-width="0.6"/>',
            )

    # Horizontal Station Lines & Labels
    for idx, st in enumerate(stations):
        y = _sy(idx)
        is_hub = bool(st.get("hub") or idx in (0, len(stations) - 1))
        scol = grid_hour if is_hub else grid_major
        sw = "1.3" if is_hub else "0.8"
        canvas.add(
            "grid",
            f'<line x1="{fmt(plot_x0)}" y1="{fmt(y)}" x2="{fmt(plot_x0 + plot_w)}" y2="{fmt(y)}" '
            f'stroke="{esc(scol)}" stroke-width="{sw}"/>',
        )

        sname = st.get("name", st["id"])
        ssub = st.get("name_secondary", "")
        fw = "800" if is_hub else "600"
        fs = "10.8" if is_hub else "9.6"
        km_str = f"{kms[idx]:.1f}" if has_explicit_km else ""

        if km_str:
            canvas.add(
                "labels",
                f'<text class="tt-min" x="{fmt(outer_pad + 32)}" y="{fmt(y + 3.6)}" text-anchor="end" '
                f'font-size="8.6" font-weight="600" fill="{esc(text_secondary)}">{km_str}</text>',
            )
        lbl_str = f"{sname} {ssub}".strip() if ssub else sname
        canvas.add(
            "labels",
            f'<text x="{fmt(plot_x0 - 8)}" y="{fmt(y + 3.8)}" text-anchor="end" '
            f'font-size="{fs}" font-weight="{fw}" fill="{esc(text_primary)}">{esc(lbl_str)}</text>',
        )
        # Compact right-axis station reminder
        canvas.add(
            "labels",
            f'<text x="{fmt(plot_x0 + plot_w + 6)}" y="{fmt(y + 3.5)}" text-anchor="start" '
            f'font-size="8.6" font-weight="{fw}" fill="{esc(text_secondary)}">{esc(sname[:6])}</text>',
        )

    canvas.add(
        "grid",
        f'<rect x="{fmt(plot_x0)}" y="{fmt(plot_y0)}" width="{fmt(plot_w)}" height="{fmt(plot_h)}" '
        f'fill="none" stroke="#334155" stroke-width="1.5"/>',
    )

    # ------------------------------------------------------------------
    # 3. TRAIN STRINGLINES (`スジ`) & ANGLED TRAIN NUMBER CALLOUTS
    # ------------------------------------------------------------------
    placed_tag_pts: List[Tuple[float, float]] = []
    for ti, (tr, poly) in enumerate(parsed_train_pts):
        tid = str(tr.get("id") or tr.get("number") or f"tr_{ti}")
        ttype = str(tr.get("type", "local"))
        tcfg = train_types.get(ttype) or {}
        tcol = sanitize_color(tr.get("color") or tcfg.get("color"), "#111827")
        is_ltd = "ltd" in ttype or "特急" in str(tcfg.get("name", ""))
        is_exp = ttype not in ("local", "普通")
        sw = float(tr.get("stroke_width") or tcfg.get("stroke_width") or (2.8 if is_ltd else (2.2 if is_exp else 1.55)))
        dash = str(tr.get("dasharray") or tcfg.get("dasharray") or "")
        dash_attr = f' stroke-dasharray="{esc(dash)}"' if dash else ""

        xy_pts = [(_tx(m), _sy(s_idx)) for m, s_idx, _ in poly]
        d_str = "M " + " L ".join(f"{fmt(px)} {fmt(py)}" for px, py in xy_pts)

        canvas.add(
            "lines",
            f'<g class="tt-dia-line" data-train-id="{esc(tid)}" data-type="{esc(ttype)}">'
            f'<path d="{d_str}" fill="none" stroke="{esc(tcol)}" stroke-width="{fmt(sw)}" '
            f'stroke-linecap="round" stroke-linejoin="round"{dash_attr}/>'
            + "".join(
                f'<circle cx="{fmt(px)}" cy="{fmt(py)}" r="{fmt(2.3 if is_exp else 1.8)}" fill="{esc(tcol)}"/>'
                for px, py in xy_pts
            )
            + "</g>",
        )

        # Pick best diagonal segment along this stringline for train number/name tag
        tag_txt = " ".join([x for x in (str(tr.get("number", "")), str(tr.get("name", ""))) if x]).strip()
        if tag_txt:
            best_seg = None
            best_score = -1e9
            for si in range(len(xy_pts) - 1):
                x1, y1 = xy_pts[si]
                x2, y2 = xy_pts[si + 1]
                seg_len = math.hypot(x2 - x1, y2 - y1)
                if seg_len < 34.0 or abs(y2 - y1) < 8.0:
                    continue
                for frac in (0.26, 0.48, 0.72):
                    mx = x1 + (x2 - x1) * frac
                    my = y1 + (y2 - y1) * frac
                    min_dist = min([math.hypot(mx - ox, my - oy) for ox, oy in placed_tag_pts] + [999.0])
                    score = seg_len * 0.35 + min(min_dist, 140.0) * 1.4
                    if score > best_score:
                        best_score = score
                        ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
                        if ang > 90:
                            ang -= 180
                        elif ang < -90:
                            ang += 180
                        best_seg = (mx, my, ang)

            if best_seg:
                mx, my, ang = best_seg
                placed_tag_pts.append((mx, my))
                tw = estimate_text_width(tag_txt[:14], 7.8, bold=True) + 8.0
                canvas.add(
                    "annotations",
                    f'<g class="tt-dia-line" data-train-id="{esc(tid)}" '
                    f'transform="translate({fmt(mx)},{fmt(my)}) rotate({fmt(ang)})">'
                    f'<rect x="{fmt(-tw / 2)}" y="-10.5" width="{fmt(tw)}" height="10" rx="2" '
                    f'fill="#FFFFFF" fill-opacity="0.88"/>'
                    f'<text x="0" y="-3.0" text-anchor="middle" font-size="7.8" font-weight="800" '
                    f'fill="{esc(tcol)}">{esc(tag_txt[:14])}</text>'
                    f"</g>",
                )

    # ------------------------------------------------------------------
    # 4. BOTTOM LEGEND BAR
    # ------------------------------------------------------------------
    ly = plot_y0 + plot_h + time_axis_h + 18.0
    lx = outer_pad + 8.0
    used_types: List[str] = list(train_types.keys())
    for tr, _ in parsed_train_pts:
        tp = str(tr.get("type", "local"))
        if tp not in used_types:
            used_types.append(tp)

    for tid in used_types:
        tcfg = train_types.get(tid) or {}
        tname = tcfg.get("name", tid)
        tcol = sanitize_color(tcfg.get("color"), "#111827")
        is_ltd = "ltd" in tid or "特急" in str(tname)
        sw = 3.0 if is_ltd else (2.3 if tid != "local" else 1.6)
        dash = tcfg.get("dasharray", "")
        da = f' stroke-dasharray="{esc(dash)}"' if dash else ""
        canvas.add(
            "legend",
            f'<line x1="{fmt(lx)}" y1="{fmt(ly - 3.5)}" x2="{fmt(lx + 24)}" y2="{fmt(ly - 3.5)}" '
            f'stroke="{esc(tcol)}" stroke-width="{fmt(sw)}" stroke-linecap="round"{da}/>'
            f'<circle cx="{fmt(lx + 12)}" cy="{fmt(ly - 3.5)}" r="2.4" fill="{esc(tcol)}"/>'
            f'<text x="{fmt(lx + 30)}" y="{fmt(ly)}" font-size="9.5" font-weight="700" fill="{esc(text_primary)}">{esc(tname)}</text>',
        )
        lx += estimate_text_width(tname, 9.5, bold=True) + 52.0

    if meta.get("footnote"):
        canvas.add(
            "legend",
            f'<text x="{fmt(outer_pad + 8)}" y="{fmt(ly + 18)}" font-size="8.6" fill="{esc(text_secondary)}">{esc(meta["footnote"])}</text>',
        )

    return canvas
