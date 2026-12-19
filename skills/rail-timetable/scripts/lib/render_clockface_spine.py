"""UK / TfL Pocket Clockface Summary + Vertical Average Journey-Time Spine renderer."""

from __future__ import annotations
from typing import Any, Dict, List

from .svg_primitives import SvgCanvas, sanitize_color


def _measure_schedule_card(sched: Dict[str, Any]) -> float:
    """Estimate vertical height of a single clockface schedule block."""
    h = 44.0  # card title bar
    early = sched.get("early_rows") or sched.get("first_trains") or []
    clockface = sched.get("clockface") or sched.get("every_hour") or []
    late = sched.get("late_rows") or sched.get("last_trains") or []
    if isinstance(clockface, dict):
        clockface = [clockface]
    h += len(early) * 24.0 + (8.0 if early else 0.0)
    h += len(clockface) * 52.0 + (10.0 if clockface else 0.0)
    h += len(late) * 24.0 + (8.0 if late else 0.0)
    return max(92.0, h + 14.0)


def _measure_spine(spine: Dict[str, Any]) -> float:
    """Estimate vertical height of the right-hand average journey-time spine."""
    trunk: List[Dict[str, Any]] = spine.get("trunk") or spine.get("stops") or []
    branches: List[Dict[str, Any]] = spine.get("branches") or []
    max_branch = max((len(b.get("stops") or []) for b in branches), default=0)
    total_nodes = len(trunk) + max_branch
    return 66.0 + max(3, total_nodes) * 40.0 + (62.0 if branches else 0.0) + 24.0


def render_clockface_spine(spec: Dict[str, Any], style: Dict[str, Any]) -> SvgCanvas:
    """Render a two-column UK/TfL Pocket Timetable with Clockface Schedule + Journey-Time Spine."""
    meta = spec.get("meta") or {}
    station = spec.get("station") or {}
    schedules: List[Dict[str, Any]] = spec.get("schedules") or spec.get("blocks") or []
    spine: Dict[str, Any] = spec.get("spine") or {}
    notes: List[str] = spec.get("notes") or []

    bg = sanitize_color(style.get("background"), "#FFFFFF")
    header_bg = sanitize_color(style.get("header_bg"), "#1E293B")
    header_text = sanitize_color(style.get("header_text"), "#FFFFFF")
    accent = sanitize_color(style.get("accent_color"), "#0019A8")
    row_even = sanitize_color(style.get("row_even_bg"), "#FFFFFF")
    row_odd = sanitize_color(style.get("row_odd_bg"), "#F1F5F9")
    grid_border = sanitize_color(style.get("grid_border"), "#CBD5E1")
    text_primary = sanitize_color(style.get("text_primary"), "#0F172A")
    text_secondary = sanitize_color(style.get("text_secondary"), "#475569")

    pad_x = 32.0
    col_gap = 26.0
    left_w = 560.0
    right_w = 380.0
    total_w = pad_x * 2 + left_w + col_gap + right_w

    header_h = 94.0
    card_gap = 18.0
    left_h = sum(_measure_schedule_card(s) for s in schedules) + max(0, len(schedules) - 1) * card_gap
    right_h = _measure_spine(spine)
    body_h = max(left_h, right_h)
    notes_h = (len(notes) * 18.0 + 22.0) if notes else 0.0
    total_h = header_h + 24.0 + body_h + 22.0 + notes_h + 20.0

    canvas = SvgCanvas(total_w, total_h, style)
    canvas.rect(0, 0, total_w, total_h, fill=bg)

    # ---- Header ----
    canvas.rect(0, 0, total_w, header_h, fill=header_bg)
    canvas.rect(0, header_h - 5, total_w, 5, fill=accent)

    line_color = sanitize_color(station.get("line_color"), accent)
    st_name = station.get("name") or meta.get("title") or "Station Pocket Timetable"
    direction = station.get("direction") or meta.get("subtitle") or ""
    line_name = station.get("line_name") or ""

    # Line color pill
    hx = pad_x
    if line_name:
        pill_w = max(84.0, len(line_name) * 7.8 + 20.0)
        canvas.rect(hx, 18, pill_w, 24, rx=12, fill=line_color)
        canvas.text(hx + pill_w * 0.5, 34, line_name, size=11.0, weight="700", fill="#FFFFFF", anchor="middle")
        hx += pill_w + 12.0

    canvas.text(hx, 37, st_name, size=22.0, weight="800", fill=header_text)
    if direction:
        canvas.text(pad_x, 68, direction, size=12.5, weight="500", fill="#CBD5E1")

    operator = meta.get("operator", "")
    rev = meta.get("revision_date", "")
    if operator:
        canvas.text(total_w - pad_x, 36, operator, size=13.5, weight="700", fill=header_text, anchor="end")
    if rev:
        canvas.text(total_w - pad_x, 62, f"Valid from {rev}", size=11.0, weight="500", fill="#CBD5E1", anchor="end")

    body_y = header_h + 24.0

    # ---- Left Column: Clockface Schedule Cards ----
    cur_y = body_y
    for sched in schedules:
        ch = _measure_schedule_card(sched)
        sc_color = sanitize_color(sched.get("color"), accent)
        sc_title = str(sched.get("title") or sched.get("day_type") or "Service Schedule")
        sc_sub = str(sched.get("subtitle") or "")

        canvas.rect(pad_x, cur_y, left_w, ch, rx=8, fill=row_even, stroke=grid_border, stroke_width=1.1)
        canvas.rect(pad_x, cur_y, left_w, 36, rx=8, fill=sc_color)
        canvas.rect(pad_x, cur_y + 24, left_w, 12, fill=sc_color)
        canvas.text(pad_x + 16, cur_y + 23, sc_title, size=13.5, weight="800", fill="#FFFFFF")
        if sc_sub:
            canvas.text(pad_x + left_w - 16, cur_y + 23, sc_sub, size=10.5, weight="600", fill="#E2E8F0", anchor="end")

        iy = cur_y + 44.0

        # Early / peak rows
        early = sched.get("early_rows") or sched.get("first_trains") or []
        for idx, er in enumerate(early):
            if idx % 2 == 1:
                canvas.rect(pad_x + 1, iy - 4, left_w - 2, 24, fill=row_odd)
            lbl = str(er.get("label", ""))
            times_str = "   ".join(str(t) for t in (er.get("times") or [])) if isinstance(er.get("times"), list) else str(er.get("times", ""))
            canvas.text(pad_x + 16, iy + 13, lbl, size=10.5, weight="700", fill=text_secondary)
            canvas.text(pad_x + 150, iy + 13, times_str, size=12.0, weight="700", fill=text_primary, cls="tt-min")
            iy += 24.0
        if early:
            iy += 8.0

        # Highlighted repeating clockface block(s)
        clockface = sched.get("clockface") or sched.get("every_hour") or []
        if isinstance(clockface, dict):
            clockface = [clockface]
        for cf in clockface:
            cf_span = str(cf.get("span") or cf.get("period") or "Every Hour")
            cf_summary = str(cf.get("summary") or cf.get("pattern") or "")
            cf_mins = cf.get("minutes") or []
            mins_str = "   ".join(f":{m}" if not str(m).startswith(":") else str(m) for m in cf_mins)

            canvas.rect(pad_x + 12, iy, left_w - 24, 44, rx=6, fill="#EFF6FF", stroke=sc_color, stroke_width=1.2)
            canvas.rect(pad_x + 12, iy, 5, 44, rx=2, fill=sc_color)
            canvas.text(pad_x + 26, iy + 17, cf_span, size=11.0, weight="800", fill=sc_color)
            if cf_summary:
                canvas.text(pad_x + 26, iy + 34, cf_summary, size=10.0, weight="500", fill=text_secondary)
            if mins_str:
                canvas.text(
                    pad_x + left_w - 24, iy + 27, mins_str,
                    size=13.5, weight="800", fill=text_primary, anchor="end", cls="tt-min",
                )
            iy += 52.0
        if clockface:
            iy += 10.0

        # Late / last train rows
        late = sched.get("late_rows") or sched.get("last_trains") or []
        for idx, lr in enumerate(late):
            if idx % 2 == 1:
                canvas.rect(pad_x + 1, iy - 4, left_w - 2, 24, fill=row_odd)
            lbl = str(lr.get("label", ""))
            times_str = "   ".join(str(t) for t in (lr.get("times") or [])) if isinstance(lr.get("times"), list) else str(lr.get("times", ""))
            canvas.text(pad_x + 16, iy + 13, lbl, size=10.5, weight="700", fill=text_secondary)
            canvas.text(pad_x + 150, iy + 13, times_str, size=12.0, weight="700", fill=text_primary, cls="tt-min")
            iy += 24.0

        cur_y += ch + card_gap

    # ---- Right Column: Vertical Average Journey-Time Spine ----
    rx = pad_x + left_w + col_gap
    canvas.rect(rx, body_y, right_w, body_h, rx=8, fill="#F8FAFC", stroke=grid_border, stroke_width=1.1)
    canvas.rect(rx, body_y, right_w, 38, rx=8, fill="#0F172A")
    canvas.rect(rx, body_y + 26, right_w, 12, fill="#0F172A")
    spine_title = str(spine.get("title") or "Average Journey Times")
    spine_unit = str(spine.get("unit") or "mins")
    canvas.text(rx + 16, body_y + 24, spine_title, size=13.5, weight="800", fill="#FFFFFF")
    canvas.text(rx + right_w - 16, body_y + 24, f"({spine_unit})", size=10.5, weight="600", fill="#94A3B8", anchor="end")

    trunk: List[Dict[str, Any]] = spine.get("trunk") or spine.get("stops") or []
    branches: List[Dict[str, Any]] = spine.get("branches") or []
    trunk_color = sanitize_color(spine.get("color"), line_color)

    node_step = 40.0
    trunk_x = rx + (right_w * 0.5 if branches else 76.0)
    ny = body_y + 68.0

    # Draw trunk vertical line
    if len(trunk) > 1:
        canvas.line(
            trunk_x, ny, trunk_x, ny + (len(trunk) - 1) * node_step,
            stroke=trunk_color, stroke_width=5.0, linecap="round",
        )

    last_trunk_y = ny
    for ti, stop in enumerate(trunk):
        cy = ny + ti * node_step
        last_trunk_y = cy
        mins = stop.get("minutes", stop.get("mins", ""))
        name = str(stop.get("name", ""))
        note = str(stop.get("note") or stop.get("interchange") or "")
        is_origin = (ti == 0)
        is_junction = (ti == len(trunk) - 1 and bool(branches))

        # Minutes badge to the left of trunk
        if mins != "":
            m_label = f"{mins}m" if str(mins).isdigit() else str(mins)
            badge_fill = trunk_color if is_origin else "#E2E8F0"
            badge_txt = "#FFFFFF" if is_origin else text_primary
            canvas.rect(trunk_x - 62, cy - 11, 44, 22, rx=11, fill=badge_fill)
            canvas.text(trunk_x - 40, cy + 4, m_label, size=10.5, weight="800", fill=badge_txt, anchor="middle", cls="tt-min")

        # Station node
        r_node = 7.5 if (is_origin or is_junction) else 5.5
        canvas.circle(trunk_x, cy, r_node, fill="#FFFFFF", stroke=trunk_color, stroke_width=3.0)

        # Station label to the right
        canvas.text(trunk_x + 16, cy + (1 if note else 4.5), name, size=12.5, weight="800" if (is_origin or is_junction) else "600", fill=text_primary)
        if note:
            canvas.text(trunk_x + 16, cy + 14.5, note, size=9.2, weight="500", fill=text_secondary)

    # Draw split branches (supports 2 branches side-by-side cleanly)
    if branches:
        pill_y = last_trunk_y + 42.0
        pill_h = 22.0
        first_stop_y = pill_y + pill_h + 26.0
        n_br = min(2, len(branches))
        branch_xs = [rx + 66.0, rx + right_w * 0.5 + 48.0] if n_br == 2 else [trunk_x]

        for bi, br in enumerate(branches[:n_br]):
            bx = branch_xs[bi]
            b_color = sanitize_color(br.get("color"), trunk_color)
            b_label = str(br.get("name", ""))
            b_stops: List[Dict[str, Any]] = br.get("stops") or []

            # Smooth connector path from junction to top of branch pill
            mid_y = (last_trunk_y + 8.0 + pill_y) * 0.5
            d_path = f"M {trunk_x:.1f} {last_trunk_y + 8:.1f} C {trunk_x:.1f} {mid_y:.1f}, {bx:.1f} {mid_y:.1f}, {bx:.1f} {pill_y:.1f}"
            canvas.path(d_path, stroke=b_color, stroke_width=4.0, fill="none")

            # Vertical track from bottom of pill through all branch stops
            if b_stops:
                canvas.line(
                    bx, pill_y + pill_h, bx, first_stop_y + (len(b_stops) - 1) * node_step,
                    stroke=b_color, stroke_width=4.5, linecap="round",
                )

            # Crisp branch header pill badge (zero line overlap!)
            if b_label:
                pw = max(84.0, len(b_label) * 6.8 + 18.0)
                canvas.rect(bx - pw * 0.5, pill_y, pw, pill_h, rx=11, fill=b_color)
                canvas.text(bx, pill_y + 14.5, b_label, size=9.8, weight="800", fill="#FFFFFF", anchor="middle")

            for si, st in enumerate(b_stops):
                cy = first_stop_y + si * node_step
                mins = st.get("minutes", st.get("mins", ""))
                name = str(st.get("name", ""))
                canvas.circle(bx, cy, 5.5, fill="#FFFFFF", stroke=b_color, stroke_width=2.5)
                if mins != "":
                    m_label = f"{mins}m" if str(mins).isdigit() else str(mins)
                    canvas.rect(bx - 50, cy - 10, 38, 20, rx=10, fill="#E2E8F0")
                    canvas.text(bx - 31, cy + 3.5, m_label, size=9.8, weight="800", fill=text_primary, anchor="middle", cls="tt-min")
                canvas.text(bx + 12, cy + 4, name, size=11.0, weight="700" if si == len(b_stops) - 1 else "600", fill=text_primary)

    # ---- Footnotes ----
    if notes:
        fy = body_y + body_h + 26.0
        for note in notes:
            canvas.text(pad_x, fy, f"• {note}", size=10.0, weight="500", fill=text_secondary)
            fy += 18.0

    return canvas
