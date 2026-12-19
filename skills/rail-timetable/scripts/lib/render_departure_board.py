"""Digital Station Departure Board renderer (`発車標` JR LED/LCD & European Solari Split-Flap)."""

from __future__ import annotations
from typing import Any, Dict, List

from .svg_primitives import SvgCanvas, sanitize_color


def _render_jr_led_board(spec: Dict[str, Any], style: Dict[str, Any]) -> SvgCanvas:
    """Render a Japanese station concourse LED/LCD `発車標` departure board."""
    meta = spec.get("meta") or {}
    station = spec.get("station") or {}
    departures: List[Dict[str, Any]] = spec.get("departures") or []
    marquee = str(spec.get("stops_marquee") or spec.get("notice") or "")

    bg = sanitize_color(style.get("background"), "#090D16")
    header_bg = sanitize_color(style.get("header_bg"), "#111827")
    accent = sanitize_color(style.get("accent_color"), "#008940")
    grid_border = sanitize_color(style.get("grid_border"), "#1E293B")
    text_primary = sanitize_color(style.get("text_primary"), "#F8FAFC")
    text_secondary = sanitize_color(style.get("text_secondary"), "#94A3B8")

    bezel = 18.0
    pad_x = 32.0
    total_w = 1040.0
    header_h = 84.0
    col_hdr_h = 34.0
    row_h = 66.0
    marquee_h = 44.0 if marquee else 0.0
    total_h = bezel * 2 + header_h + col_hdr_h + len(departures) * row_h + marquee_h + 24.0

    canvas = SvgCanvas(total_w, total_h, style)
    # Outer metallic bezel
    canvas.rect(0, 0, total_w, total_h, rx=14, fill="#1E293B")
    canvas.rect(bezel, bezel, total_w - bezel * 2, total_h - bezel * 2, rx=8, fill=bg, stroke="#334155", stroke_width=1.5)

    # Top station / line header bar
    hy = bezel
    canvas.rect(bezel, hy, total_w - bezel * 2, header_h, rx=8, fill=header_bg)
    canvas.rect(bezel, hy + header_h - 4, total_w - bezel * 2, 4, fill=accent)

    line_color = sanitize_color(station.get("line_color"), accent)
    canvas.rect(pad_x, hy + 18, 8, 48, rx=4, fill=line_color)

    title = meta.get("title") or station.get("name") or "発車標 Departure Board"
    subtitle = meta.get("subtitle") or station.get("direction") or ""
    canvas.text(pad_x + 20, hy + 42, title, size=22.0, weight="800", fill=text_primary)
    if subtitle:
        canvas.text(pad_x + 20, hy + 64, subtitle, size=12.0, weight="500", fill=text_secondary)

    # Right digital clock readout
    clock = str(meta.get("clock") or meta.get("time") or "")
    operator = str(meta.get("operator") or "")
    if clock:
        canvas.rect(total_w - pad_x - 118, hy + 18, 118, 46, rx=6, fill="#05080F", stroke="#334155", stroke_width=1.0)
        canvas.text(total_w - pad_x - 59, hy + 49, clock, size=24.0, weight="800", fill="#4ADE80", anchor="middle", cls="tt-min")
        if operator:
            canvas.text(total_w - pad_x - 132, hy + 46, operator, size=12.5, weight="700", fill=text_secondary, anchor="end")
    elif operator:
        canvas.text(total_w - pad_x, hy + 46, operator, size=13.5, weight="700", fill=text_secondary, anchor="end")

    # Column Headers
    chy = hy + header_h
    canvas.rect(bezel + 2, chy, total_w - bezel * 2 - 4, col_hdr_h, fill="#0F172A")
    cols_x = {
        "order": pad_x + 12,
        "type": pad_x + 88,
        "time": pad_x + 242,
        "dest": pad_x + 365,
        "track": pad_x + 645,
        "info": pad_x + 730,
    }
    canvas.text(cols_x["order"], chy + 22, "順序", size=10.5, weight="700", fill=text_secondary)
    canvas.text(cols_x["type"], chy + 22, "種別 / Type", size=10.5, weight="700", fill=text_secondary)
    canvas.text(cols_x["time"], chy + 22, "時刻 / Dep.", size=10.5, weight="700", fill=text_secondary)
    canvas.text(cols_x["dest"], chy + 22, "行先 / Destination", size=10.5, weight="700", fill=text_secondary)
    canvas.text(cols_x["track"], chy + 22, "のりば", size=10.5, weight="700", fill=text_secondary, anchor="middle")
    canvas.text(cols_x["info"], chy + 22, "両数・備考 / Formation & Status", size=10.5, weight="700", fill=text_secondary)
    canvas.line(bezel + 2, chy + col_hdr_h, total_w - bezel - 2, chy + col_hdr_h, stroke=grid_border, stroke_width=1.2)

    # Departure LED rows
    ry = chy + col_hdr_h
    order_defaults = ["先発", "次発", "次々発"]
    for idx, dep in enumerate(departures):
        row_bg = "#05080F" if idx % 2 == 0 else "#0B1120"
        canvas.rect(bezel + 2, ry, total_w - bezel * 2 - 4, row_h, fill=row_bg)
        canvas.line(bezel + 2, ry + row_h, total_w - bezel - 2, ry + row_h, stroke=grid_border, stroke_width=0.9)

        order_lbl = str(dep.get("order") or (order_defaults[idx] if idx < 3 else f"{idx + 1}番"))
        train_type = str(dep.get("train_type") or dep.get("service") or "普通")
        train_type_en = str(dep.get("train_type_en") or "")
        badge_color = sanitize_color(dep.get("color"), accent)
        time_str = str(dep.get("time") or "")
        dest = str(dep.get("destination") or "")
        dest_en = str(dep.get("destination_en") or "")
        platform = str(dep.get("platform") or "")
        formation = str(dep.get("formation") or dep.get("cars") or "")
        status = str(dep.get("status") or "")

        cy = ry + row_h * 0.5
        # Order tag
        canvas.text(cols_x["order"], cy + 5, order_lbl, size=13.0, weight="700", fill="#FBBF24" if idx == 0 else text_secondary)

        # Service Type LED Pill
        pill_w = 136.0
        canvas.rect(cols_x["type"], ry + 11, pill_w, 44, rx=6, fill=badge_color)
        if train_type_en:
            canvas.text(cols_x["type"] + pill_w * 0.5, ry + 31, train_type, size=15.0, weight="800", fill="#FFFFFF", anchor="middle")
            canvas.text(cols_x["type"] + pill_w * 0.5, ry + 47, train_type_en, size=9.2, weight="700", fill="#F1F5F9", anchor="middle")
        else:
            canvas.text(cols_x["type"] + pill_w * 0.5, cy + 6, train_type, size=16.5, weight="800", fill="#FFFFFF", anchor="middle")

        # Glowing Amber/Green Departure Time
        time_color = "#4ADE80" if idx == 0 else "#FBBF24"
        canvas.text(cols_x["time"], cy + 9, time_str, size=26.0, weight="800", fill=time_color, cls="tt-min")

        # Destination
        if dest_en:
            canvas.text(cols_x["dest"], ry + 31, dest, size=19.0, weight="800", fill=text_primary)
            canvas.text(cols_x["dest"], ry + 51, dest_en, size=11.0, weight="500", fill=text_secondary)
        else:
            canvas.text(cols_x["dest"], cy + 7, dest, size=20.0, weight="800", fill=text_primary)

        # Platform square badge
        if platform:
            canvas.rect(cols_x["track"] - 22, ry + 13, 44, 40, rx=6, fill="#1E293B", stroke="#475569", stroke_width=1.2)
            canvas.text(cols_x["track"], cy + 8, platform, size=20.0, weight="800", fill="#F8FAFC", anchor="middle", cls="tt-min")

        # Formation & Status
        if formation:
            canvas.text(cols_x["info"], ry + (29 if status else 38), formation, size=12.5, weight="700", fill="#E2E8F0")
        if status:
            st_color = "#EF4444" if ("+" in status or "遅" in status or "DELAY" in status.upper()) else "#38BDF8"
            canvas.text(cols_x["info"], ry + 50, status, size=11.5, weight="700", fill=st_color)

        ry += row_h

    # Bottom stopping-station marquee strip
    if marquee:
        my = ry + 10.0
        canvas.rect(bezel + 10, my, total_w - bezel * 2 - 20, marquee_h - 6, rx=5, fill="#020617", stroke="#1E293B", stroke_width=1.0)
        canvas.text(pad_x + 4, my + 24, marquee, size=12.5, weight="700", fill="#F59E0B")

    return canvas


def _draw_flap(canvas: SvgCanvas, x: float, y: float, w: float, h: float, text: str, text_color: str = "#FAFAFA", size: float = 16.0, anchor: str = "start", cls: str = "") -> None:
    """Draw a mechanical Solari split-flap cell with horizontal midpoint hinge."""
    canvas.rect(x, y, w, h, rx=3, fill="#09090B", stroke="#27272A", stroke_width=1.0)
    # Subtle lighter top half
    canvas.rect(x + 1, y + 1, w - 2, h * 0.5 - 1, rx=2, fill="#141417")
    tx = x + 10.0 if anchor == "start" else (x + w * 0.5 if anchor == "middle" else x + w - 10.0)
    canvas.text(tx, y + h * 0.5 + size * 0.36, text, size=size, weight="800", fill=text_color, anchor=anchor, cls=cls)
    # Horizontal mechanical split-hinge line across the middle
    canvas.line(x, y + h * 0.5, x + w, y + h * 0.5, stroke="#000000", stroke_width=1.3)


def _render_solari_flap_board(spec: Dict[str, Any], style: Dict[str, Any]) -> SvgCanvas:
    """Render a classic European Solari di Udine mechanical split-flap departure board."""
    meta = spec.get("meta") or {}
    station = spec.get("station") or {}
    departures: List[Dict[str, Any]] = spec.get("departures") or []

    bg = sanitize_color(style.get("background"), "#18181B")
    header_bg = sanitize_color(style.get("header_bg"), "#09090B")
    accent = sanitize_color(style.get("accent_color"), "#F59E0B")
    text_primary = sanitize_color(style.get("text_primary"), "#FAFAFA")
    text_secondary = sanitize_color(style.get("text_secondary"), "#A1A1AA")

    bezel = 20.0
    pad_x = 34.0
    total_w = 1040.0
    header_h = 82.0
    col_hdr_h = 30.0
    row_h = 56.0
    total_h = bezel * 2 + header_h + col_hdr_h + len(departures) * row_h + 24.0

    canvas = SvgCanvas(total_w, total_h, style)
    canvas.rect(0, 0, total_w, total_h, rx=10, fill="#27272A")
    canvas.rect(bezel, bezel, total_w - bezel * 2, total_h - bezel * 2, rx=6, fill=bg)

    # Header
    hy = bezel
    canvas.rect(bezel, hy, total_w - bezel * 2, header_h, rx=6, fill=header_bg)
    canvas.rect(bezel, hy + header_h - 3, total_w - bezel * 2, 3, fill=accent)

    title = str(meta.get("title") or station.get("name") or "PARTENZE / DEPARTURES").upper()
    subtitle = str(meta.get("subtitle") or meta.get("operator") or "")
    canvas.text(pad_x, hy + 42, title, size=22.0, weight="800", fill=accent)
    if subtitle:
        canvas.text(pad_x, hy + 64, subtitle, size=11.5, weight="600", fill=text_secondary)

    clock = str(meta.get("clock") or "")
    if clock:
        _draw_flap(canvas, total_w - pad_x - 102, hy + 20, 102, 42, clock, text_color=accent, size=22.0, anchor="middle", cls="tt-min")

    # Column Headers
    chy = hy + header_h
    canvas.text(pad_x + 4, chy + 20, "TIME", size=10.5, weight="700", fill=text_secondary)
    canvas.text(pad_x + 114, chy + 20, "TRAIN", size=10.5, weight="700", fill=text_secondary)
    canvas.text(pad_x + 258, chy + 20, "DESTINATION", size=10.5, weight="700", fill=text_secondary)
    canvas.text(pad_x + 586, chy + 20, "VIA / NOTES", size=10.5, weight="700", fill=text_secondary)
    canvas.text(pad_x + 812, chy + 20, "PLAT", size=10.5, weight="700", fill=text_secondary, anchor="middle")
    canvas.text(pad_x + 858, chy + 20, "STATUS", size=10.5, weight="700", fill=text_secondary)

    # Split-flap rows
    ry = chy + col_hdr_h + 4.0
    flap_h = 42.0
    for dep in departures:
        time_str = str(dep.get("time") or "")
        train_no = str(dep.get("train_no") or dep.get("train_type") or "").upper()
        dest = str(dep.get("destination") or "").upper()
        via = str(dep.get("formation") or dep.get("via") or "").upper()
        platform = str(dep.get("platform") or "").upper()
        status = str(dep.get("status") or "ON TIME").upper()

        _draw_flap(canvas, pad_x, ry, 98, flap_h, time_str, text_color=accent, size=19.0, anchor="middle", cls="tt-min")
        _draw_flap(canvas, pad_x + 110, ry, 134, flap_h, train_no, text_color=text_primary, size=15.0, anchor="middle", cls="tt-min")
        _draw_flap(canvas, pad_x + 256, ry, 316, flap_h, dest, text_color=text_primary, size=16.5, anchor="start")
        _draw_flap(canvas, pad_x + 584, ry, 194, flap_h, via, text_color="#D4D4D8", size=12.5, anchor="start")
        _draw_flap(canvas, pad_x + 790, ry, 52, flap_h, platform, text_color=accent, size=18.0, anchor="middle", cls="tt-min")
        st_color = "#EF4444" if ("+" in status or "DELAY" in status or "CANCEL" in status) else "#4ADE80"
        _draw_flap(canvas, pad_x + 854, ry, 118, flap_h, status, text_color=st_color, size=12.5, anchor="middle")

        ry += row_h

    return canvas


def render_departure_board(spec: Dict[str, Any], style: Dict[str, Any]) -> SvgCanvas:
    """Dispatch between JR LED/LCD `発車標` and European Solari split-flap departure boards."""
    board_style = str(style.get("board_style") or "jr_led").lower()
    if board_style == "solari":
        return _render_solari_flap_board(spec, style)
    return _render_jr_led_board(spec, style)
