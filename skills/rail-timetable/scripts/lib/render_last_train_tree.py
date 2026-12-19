"""Japanese concourse Last-Train Reachability Tree renderer (`終電案内図`)."""

from __future__ import annotations
import math
from typing import Any, Dict, List

from .svg_primitives import SvgCanvas, esc, sanitize_color


def render_last_train_tree(spec: Dict[str, Any], style: Dict[str, Any]) -> SvgCanvas:
    """Render a dark-mode Japanese concourse Last-Train Reachability poster (`終電案内図`)."""
    meta = spec.get("meta") or {}
    station = spec.get("station") or {}
    branches: List[Dict[str, Any]] = spec.get("branches") or []
    notes: List[str] = spec.get("notes") or []

    bg = sanitize_color(style.get("background"), "#0F172A")
    header_bg = sanitize_color(style.get("header_bg"), "#1E293B")
    header_text = sanitize_color(style.get("header_text"), "#FFFFFF")
    accent = sanitize_color(style.get("accent_color"), "#F59E0B")
    grid_border = sanitize_color(style.get("grid_border"), "#334155")
    text_primary = sanitize_color(style.get("text_primary"), "#F8FAFC")
    text_secondary = sanitize_color(style.get("text_secondary"), "#94A3B8")

    # Layout grid: 2 or 3 columns of branch cards depending on branch count
    n_branches = len(branches)
    cols = int(style.get("columns", 3 if n_branches >= 3 else max(1, n_branches)))
    cols = max(1, min(4, cols))
    rows_of_cards = max(1, math.ceil(n_branches / cols))

    pad_x = 34.0
    col_gap = 22.0
    row_gap = 24.0
    card_w = 340.0
    header_h = 104.0
    origin_bar_h = 54.0
    stop_row_h = 52.0
    card_header_h = 56.0
    card_pad_b = 18.0

    # Calculate per-row height so cards in the same grid row align neatly
    row_heights: List[float] = []
    for r in range(rows_of_cards):
        chunk = branches[r * cols : (r + 1) * cols]
        max_stops = max((len(b.get("stops") or b.get("stations") or []) for b in chunk), default=1)
        row_heights.append(card_header_h + max_stops * stop_row_h + card_pad_b)

    total_w = pad_x * 2 + cols * card_w + (cols - 1) * col_gap
    body_h = sum(row_heights) + (rows_of_cards - 1) * row_gap
    legend_h = 46.0
    notes_h = (len(notes) * 18.0 + 18.0) if notes else 0.0
    total_h = header_h + 18.0 + origin_bar_h + 22.0 + body_h + 20.0 + legend_h + notes_h + 24.0

    canvas = SvgCanvas(total_w, total_h, style)
    canvas.rect(0, 0, total_w, total_h, fill=bg)

    # ---- Header ----
    canvas.rect(0, 0, total_w, header_h, fill=header_bg)
    canvas.rect(0, header_h - 4, total_w, 4, fill=accent)

    # Top-left badge
    canvas.rect(pad_x, 18, 136, 26, rx=4, fill=accent)
    canvas.text(
        pad_x + 68, 35, "終電案内 · LAST TRAIN",
        size=11.0, weight="800", fill="#0F172A", anchor="middle",
    )

    title = meta.get("title") or f"{station.get('name', 'Origin')} 最終電車案内図"
    subtitle = meta.get("subtitle") or "Latest departure times from this station to reach major destinations"
    canvas.text(pad_x + 148, 37, title, size=22.0, weight="800", fill=header_text)
    canvas.text(pad_x, 68, subtitle, size=12.5, weight="500", fill=text_secondary)

    # Right metadata
    operator = meta.get("operator", "")
    day_type = meta.get("day_type", "平日 / Weekdays")
    rev = meta.get("revision_date", "")
    if operator:
        canvas.text(total_w - pad_x, 34, operator, size=13.5, weight="700", fill=header_text, anchor="end")
    canvas.text(total_w - pad_x, 56, day_type, size=12.0, weight="700", fill=accent, anchor="end")
    if rev:
        canvas.text(total_w - pad_x, 76, f"改正 {rev}", size=10.5, weight="500", fill=text_secondary, anchor="end")

    # ---- Origin Station Anchor Bar ----
    oy = header_h + 18.0
    canvas.rect(pad_x, oy, total_w - pad_x * 2, origin_bar_h, rx=8, fill="#1E293B", stroke=grid_border, stroke_width=1.2)
    origin_code = station.get("code", "")
    ox = pad_x + 16.0
    if origin_code:
        canvas.rect(ox, oy + 11, 56, 32, rx=6, fill=accent)
        canvas.text(ox + 28, oy + 32, origin_code, size=13.0, weight="800", fill="#0F172A", anchor="middle")
        ox += 68.0
    origin_name = station.get("name", "当駅")
    origin_en = station.get("name_en", "")
    canvas.text(ox, oy + 26, f"当駅発：{origin_name}", size=16.5, weight="800", fill=text_primary)
    if origin_en:
        canvas.text(ox, oy + 43, f"Departing from {origin_en}", size=11.0, weight="500", fill=text_secondary)

    canvas.text(
        total_w - pad_x - 16, oy + 31,
        "表示時刻はすべて当駅の発車時刻です / All times are departures from this station",
        size=10.5, weight="600", fill="#FCD34D", anchor="end",
    )

    # ---- Branch Cards ----
    cur_y = oy + origin_bar_h + 22.0
    for r in range(rows_of_cards):
        ch = row_heights[r]
        chunk = branches[r * cols : (r + 1) * cols]
        for c, br in enumerate(chunk):
            cx = pad_x + c * (card_w + col_gap)
            br_color = sanitize_color(br.get("color"), accent)
            br_name = str(br.get("line_name") or br.get("name") or f"Corridor {r * cols + c + 1}")
            br_en = str(br.get("line_name_en") or br.get("direction") or "")
            br_code = str(br.get("line_code") or "")
            stops: List[Dict[str, Any]] = br.get("stops") or br.get("stations") or []

            # Card container
            canvas.rect(cx, cur_y, card_w, ch, rx=10, fill="#162033", stroke=grid_border, stroke_width=1.1)
            # Top colored accent bar
            canvas.rect(cx, cur_y, card_w, 6, rx=3, fill=br_color)

            # Card header
            hx = cx + 14.0
            if br_code:
                canvas.rect(hx, cur_y + 15, 34, 24, rx=5, fill=br_color)
                canvas.text(hx + 17, cur_y + 31, br_code, size=11.0, weight="800", fill="#FFFFFF", anchor="middle")
                hx += 42.0
            canvas.text(hx, cur_y + 27, br_name, size=14.0, weight="800", fill=text_primary)
            if br_en:
                canvas.text(hx, cur_y + 44, br_en, size=10.0, weight="500", fill=text_secondary)
            canvas.line(cx + 12, cur_y + card_header_h, cx + card_w - 12, cur_y + card_header_h, stroke=grid_border, stroke_width=0.9)

            # Vertical corridor spine inside card
            spine_x = cx + 28.0
            first_node_y = cur_y + card_header_h + stop_row_h * 0.5
            last_node_y = cur_y + card_header_h + (max(1, len(stops)) - 0.5) * stop_row_h
            if len(stops) > 1:
                canvas.line(spine_x, first_node_y, spine_x, last_node_y, stroke=br_color, stroke_width=4.0, linecap="round")

            for si, st in enumerate(stops):
                sy = cur_y + card_header_h + si * stop_row_h
                cy_node = sy + stop_row_h * 0.5

                # Subtle row separator
                if si > 0:
                    canvas.line(cx + 46, sy, cx + card_w - 12, sy, stroke="#1E293B", stroke_width=0.8)

                transfer = str(st.get("transfer") or "")
                is_transfer = bool(transfer) or bool(st.get("requires_transfer", False))

                # Station node on spine
                if is_transfer:
                    canvas.circle(spine_x, cy_node, 7.0, fill="#0F172A", stroke=accent, stroke_width=2.5)
                    canvas.circle(spine_x, cy_node, 2.5, fill=accent)
                else:
                    canvas.circle(spine_x, cy_node, 6.0, fill="#FFFFFF", stroke=br_color, stroke_width=2.5)

                # Station name + English / transfer subtitle
                st_name = str(st.get("name", ""))
                st_en = str(st.get("name_en", ""))
                st_arr = str(st.get("arr") or st.get("arrival") or "")
                st_type = str(st.get("train_type") or "")
                last_dep = str(st.get("last_dep") or st.get("depart") or st.get("time") or "")

                canvas.text(cx + 48, cy_node - 4, st_name, size=13.5, weight="700", fill=text_primary)
                sub_parts = []
                if st_en:
                    sub_parts.append(st_en)
                if transfer:
                    sub_parts.append(f"乗換:{transfer}")
                if st_arr:
                    sub_parts.append(f"着{st_arr}")
                if sub_parts:
                    canvas.text(cx + 48, cy_node + 13, " · ".join(sub_parts), size=9.5, weight="500", fill=text_secondary)

                # Right side: Last Departure Time Pill
                pill_w = 72.0
                pill_h = 26.0
                pill_x = cx + card_w - 14.0 - pill_w
                pill_y = cy_node - pill_h * 0.5 - (4.0 if st_type else 0.0)
                pill_fill = accent if is_transfer else "#2563EB"
                pill_txt = "#0F172A" if is_transfer else "#FFFFFF"
                canvas.rect(pill_x, pill_y, pill_w, pill_h, rx=5, fill=pill_fill)
                canvas.text(
                    pill_x + pill_w * 0.5, pill_y + 18.0, last_dep,
                    size=14.0, weight="800", fill=pill_txt, anchor="middle", cls="tt-min",
                )
                if st_type:
                    canvas.text(
                        pill_x + pill_w * 0.5, pill_y + pill_h + 11.5, st_type,
                        size=8.8, weight="600", fill=text_secondary, anchor="middle",
                    )

        cur_y += ch + row_gap

    # ---- Legend Bar ----
    ly = cur_y - row_gap + 20.0
    canvas.rect(pad_x, ly, total_w - pad_x * 2, legend_h, rx=6, fill="#1E293B", stroke=grid_border, stroke_width=0.9)
    lx = pad_x + 18.0
    lcy = ly + legend_h * 0.5
    canvas.circle(lx, lcy, 5.5, fill="#FFFFFF", stroke="#38BDF8", stroke_width=2.2)
    canvas.rect(lx + 14, lcy - 9, 44, 18, rx=4, fill="#2563EB")
    canvas.text(lx + 36, lcy + 3.5, "0:12", size=10.0, weight="800", fill="#FFFFFF", anchor="middle", cls="tt-min")
    canvas.text(lx + 66, lcy + 4, "直通最終 / Direct Last Train", size=11.0, weight="600", fill=text_primary)

    lx2 = lx + 255.0
    canvas.circle(lx2, lcy, 6.0, fill="#0F172A", stroke=accent, stroke_width=2.2)
    canvas.circle(lx2, lcy, 2.2, fill=accent)
    canvas.rect(lx2 + 14, lcy - 9, 44, 18, rx=4, fill=accent)
    canvas.text(lx2 + 36, lcy + 3.5, "23:48", size=10.0, weight="800", fill="#0F172A", anchor="middle", cls="tt-min")
    canvas.text(lx2 + 66, lcy + 4, "乗換接続最終 / Last Train with Transfer", size=11.0, weight="600", fill=text_primary)

    # ---- Notes ----
    if notes:
        ny = ly + legend_h + 20.0
        for note in notes:
            canvas.text(pad_x, ny, f"※ {note}", size=10.0, weight="500", fill=text_secondary)
            ny += 18.0

    return canvas
