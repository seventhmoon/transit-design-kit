"""Core SVG builder, sanitization helpers, typography metrics, railway time math, and badges."""

from __future__ import annotations
import html
import json
import math
import re
from typing import Any, Dict, List, Optional, Tuple

LAYER_ORDER = [
    "backdrop",
    "grid",
    "header",
    "lines",
    "cells",
    "labels",
    "annotations",
    "legend",
]

_HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_UNSAFE_CSS_CHARS_RE = re.compile(r"[<>{};\\@`]|url\s*\(", re.IGNORECASE)


def esc(text: Any) -> str:
    return html.escape(str(text if text is not None else ""), quote=True)


def sanitize_color(val: Any, fallback: str = "#111827") -> str:
    """Strictly allow only #RGB, #RRGGBB, 'transparent', or 'none' to prevent CSS/attribute injection."""
    if not isinstance(val, str):
        return fallback
    s = val.strip()
    if s in ("transparent", "none"):
        return s
    if _HEX_COLOR_RE.match(s):
        return s
    return fallback


def sanitize_font_family(val: Any, fallback: str = "sans-serif") -> str:
    """Sanitize CSS font-family value before embedding in <style> blocks."""
    if not isinstance(val, str) or not val.strip():
        return fallback
    cleaned = _UNSAFE_CSS_CHARS_RE.sub("", val).strip()
    return cleaned or fallback


def safe_json_for_script(data: Any) -> str:
    """Serialize data to JSON safe for embedding directly inside HTML <script> tags (prevents </script> & <!-- XSS)."""
    raw = json.dumps(data, ensure_ascii=False)
    return (
        raw.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def fmt(val: float) -> str:
    if not isinstance(val, (int, float)) or isinstance(val, bool) or not math.isfinite(val):
        return "0"
    s = f"{val:.2f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


def is_cjk_char(ch: str) -> bool:
    cp = ord(ch)
    return (
        0x3000 <= cp <= 0x9FFF
        or 0xF900 <= cp <= 0xFAFF
        or 0xFF00 <= cp <= 0xFF60
        or 0xAC00 <= cp <= 0xD7AF
    )


def estimate_text_width(text: str, font_size: float, bold: bool = False, condensed: bool = False) -> float:
    if not text:
        return 0.0
    total = 0.0
    for ch in str(text):
        if is_cjk_char(ch):
            total += 1.02 * font_size
        elif ch in "iltIj1.,:;!|' ":
            total += 0.34 * font_size
        elif ch in "MW@%QGO":
            total += 0.75 * font_size
        elif ch.isdigit():
            total += (0.50 if condensed else 0.58) * font_size
        elif ch.isupper():
            total += 0.64 * font_size
        else:
            total += 0.55 * font_size
    if bold:
        total *= 1.05
    if condensed:
        total *= 0.90
    return total


def _srgb_channel(c8: int) -> float:
    c = c8 / 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_color: str) -> float:
    """WCAG 2.1 relative luminance (0.0 black .. 1.0 white)."""
    c = sanitize_color(hex_color, "#000000").lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6:
        return 0.0
    r = _srgb_channel(int(c[0:2], 16))
    g = _srgb_channel(int(c[2:4], 16))
    b = _srgb_channel(int(c[4:6], 16))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    """WCAG 2.1 contrast ratio (1.0 .. 21.0) between two hex colors."""
    l1 = relative_luminance(fg_hex)
    l2 = relative_luminance(bg_hex)
    hi, lo = (l1, l2) if l1 >= l2 else (l2, l1)
    return (hi + 0.05) / (lo + 0.05)


def fit_text(
    text: str,
    max_width: float,
    base_size: float,
    *,
    min_size: float = 8.0,
    bold: bool = False,
    condensed: bool = False,
) -> Tuple[str, float]:
    """Fit text within `max_width` by scaling down font size (to `min_size`), then ellipsizing if needed."""
    s = str(text or "")
    if not s or max_width <= 0:
        return s, base_size
    est = estimate_text_width(s, base_size, bold=bold, condensed=condensed)
    if est <= max_width:
        return s, base_size
    scaled = max(min_size, base_size * (max_width / est))
    if estimate_text_width(s, scaled, bold=bold, condensed=condensed) <= max_width:
        return s, round(scaled, 2)
    # Ellipsize at min_size
    trimmed = s
    while len(trimmed) > 1 and estimate_text_width(trimmed + "…", min_size, bold=bold, condensed=condensed) > max_width:
        trimmed = trimmed[:-1]
    return trimmed + "…", min_size


def luminance(hex_color: str) -> float:
    c = sanitize_color(hex_color, "#000000").lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6:
        return 0.0
    r, g, b = int(c[0:2], 16) / 255.0, int(c[2:4], 16) / 255.0, int(c[4:6], 16) / 255.0
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_text_color(bg_hex: str) -> str:
    return "#111827" if luminance(bg_hex) > 0.60 else "#FFFFFF"


def parse_time_to_minutes(t_str: str, rollover_hour: int = 3) -> Optional[float]:
    """Parse 'HH:MM' or 'HH:MM:SS' into minutes from 00:00 (rolling 00:00..02:59 to 24:00..26:59)."""
    if not t_str or not isinstance(t_str, str):
        return None
    s = t_str.strip()
    if s in ("ﾚ", "レ", "—", "-", "||", "＝", "..", "・・", "pass", "skip"):
        return None
    m = re.match(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$", s)
    if not m:
        return None
    hh = int(m.group(1))
    mm = int(m.group(2))
    ss = int(m.group(3) or 0)
    if mm > 59 or ss > 59 or hh > 29:
        return None
    if hh < rollover_hour:
        hh += 24
    return hh * 60.0 + mm + ss / 60.0


def format_minutes_hhmm(mins: float, use_24_plus: bool = False) -> str:
    total = int(round(mins))
    hh = total // 60
    mm = total % 60
    if not use_24_plus and hh >= 24:
        hh -= 24
    return f"{hh}:{mm:02d}"


def split_station_code(code: str) -> Tuple[str, str]:
    code = code.strip()
    m = re.match(r"^([A-Za-z]+)\s*[-_]?\s*([0-9][0-9A-Za-z\-]*)$", code)
    if m:
        return m.group(1), m.group(2)
    parts = code.split()
    if len(parts) == 2:
        return parts[0], parts[1]
    return "", code


class SvgCanvas:
    """Deterministic layered SVG document builder for publication-grade timetables."""

    def __init__(self, width: float, height: float, style: Dict[str, Any], title: str = "Railway Timetable") -> None:
        self.width = max(100.0, min(16384.0, float(width)))
        self.height = max(100.0, min(16384.0, float(height)))
        self.style = style
        self.title = title
        self.defs: List[str] = []
        self.layers: Dict[str, List[str]] = {k: [] for k in LAYER_ORDER}

    def add(self, layer: str, snippet: str) -> None:
        if layer not in self.layers:
            self.layers[layer] = []
        self.layers[layer].append(snippet)

    def add_def(self, snippet: str) -> None:
        self.defs.append(snippet)

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        *,
        rx: float = 0.0,
        fill: str = "none",
        stroke: str = "none",
        stroke_width: float = 0.0,
        layer: str = "cells",
    ) -> None:
        attrs = [
            f'x="{fmt(x)}"',
            f'y="{fmt(y)}"',
            f'width="{fmt(w)}"',
            f'height="{fmt(h)}"',
            f'fill="{esc(sanitize_color(fill, "none"))}"',
        ]
        if rx > 0:
            attrs.append(f'rx="{fmt(rx)}"')
        if stroke and stroke != "none" and stroke_width > 0:
            attrs.append(f'stroke="{esc(sanitize_color(stroke, "#111827"))}"')
            attrs.append(f'stroke-width="{fmt(stroke_width)}"')
        self.add(layer, f"<rect {' '.join(attrs)}/>")

    def line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        *,
        stroke: str = "#111827",
        stroke_width: float = 1.0,
        linecap: str = "",
        dasharray: str = "",
        layer: str = "cells",
    ) -> None:
        attrs = [
            f'x1="{fmt(x1)}"',
            f'y1="{fmt(y1)}"',
            f'x2="{fmt(x2)}"',
            f'y2="{fmt(y2)}"',
            f'stroke="{esc(sanitize_color(stroke, "#111827"))}"',
            f'stroke-width="{fmt(stroke_width)}"',
        ]
        if linecap in ("butt", "round", "square"):
            attrs.append(f'stroke-linecap="{linecap}"')
        if dasharray:
            attrs.append(f'stroke-dasharray="{esc(dasharray)}"')
        self.add(layer, f"<line {' '.join(attrs)}/>")

    def circle(
        self,
        cx: float,
        cy: float,
        r: float,
        *,
        fill: str = "none",
        stroke: str = "none",
        stroke_width: float = 0.0,
        layer: str = "cells",
    ) -> None:
        attrs = [
            f'cx="{fmt(cx)}"',
            f'cy="{fmt(cy)}"',
            f'r="{fmt(r)}"',
            f'fill="{esc(sanitize_color(fill, "none"))}"',
        ]
        if stroke and stroke != "none" and stroke_width > 0:
            attrs.append(f'stroke="{esc(sanitize_color(stroke, "#111827"))}"')
            attrs.append(f'stroke-width="{fmt(stroke_width)}"')
        self.add(layer, f"<circle {' '.join(attrs)}/>")

    def path(
        self,
        d: str,
        *,
        fill: str = "none",
        stroke: str = "#111827",
        stroke_width: float = 1.0,
        linecap: str = "round",
        layer: str = "cells",
    ) -> None:
        attrs = [
            f'd="{esc(d)}"',
            f'fill="{esc(sanitize_color(fill, "none"))}"',
            f'stroke="{esc(sanitize_color(stroke, "#111827"))}"',
            f'stroke-width="{fmt(stroke_width)}"',
        ]
        if linecap in ("butt", "round", "square"):
            attrs.append(f'stroke-linecap="{linecap}"')
        self.add(layer, f"<path {' '.join(attrs)}/>")

    def text(
        self,
        x: float,
        y: float,
        content: Any,
        *,
        size: float = 12.0,
        weight: str = "400",
        fill: str = "#111827",
        anchor: str = "start",
        cls: str = "",
        layer: str = "cells",
    ) -> None:
        attrs = [
            f'x="{fmt(x)}"',
            f'y="{fmt(y)}"',
            f'font-size="{fmt(size)}"',
            f'font-weight="{esc(weight)}"',
            f'fill="{esc(sanitize_color(fill, "#111827"))}"',
        ]
        if anchor in ("middle", "end"):
            attrs.append(f'text-anchor="{anchor}"')
        if cls:
            attrs.append(f'class="{esc(cls)}"')
        self.add(layer, f"<text {' '.join(attrs)}>{esc(content)}</text>")

    def render(self) -> str:
        w = fmt(self.width)
        h = fmt(self.height)
        bg = sanitize_color(self.style.get("background"), "#FFFFFF")
        ff = sanitize_font_family(self.style.get("font_family"), "sans-serif")
        tff = sanitize_font_family(self.style.get("time_font_family"), ff)

        lines: List[str] = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
            f"  <title>{esc(self.title)}</title>",
            "  <defs>",
            "    <style>",
            f"      svg {{ font-family: {ff}; text-rendering: geometricPrecision; shape-rendering: geometricPrecision; }}",
            f"      .tt-min {{ font-family: {tff}; font-variant-numeric: tabular-nums; }}",
            "      .tt-cell { cursor: pointer; transition: opacity 0.14s ease; }",
            "      .tt-train-col, .tt-dia-line { cursor: pointer; transition: opacity 0.14s ease; }",
            "    </style>",
        ]
        for d in self.defs:
            lines.append(f"    {d}")
        lines.append("  </defs>")
        lines.append(f'  <rect x="0" y="0" width="{w}" height="{h}" fill="{esc(bg)}"/>')

        for layer_name in LAYER_ORDER:
            items = self.layers.get(layer_name) or []
            if not items:
                continue
            lines.append(f'  <g id="layer-{layer_name}">')
            for item in items:
                lines.append(f"    {item}")
            lines.append("  </g>")
        lines.append("</svg>")
        return "\n".join(lines) + "\n"


def draw_station_header_badge(
    canvas: SvgCanvas,
    cx: float,
    cy: float,
    code: str,
    color: str,
    badge_style: str = "circle_ring",
    scale: float = 1.0,
    layer: str = "header",
) -> float:
    """Draw an authentic Japanese station numbering badge (MM04, JT03, G09, M16) and return its width."""
    if not code:
        return 0.0
    color = sanitize_color(color, "#008940")
    prefix, num = split_station_code(code)

    if badge_style == "circle_ring":
        r = 14.5 * scale
        sw = 3.4 * scale
        parts = [
            f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(r)}" fill="#FFFFFF" '
            f'stroke="{esc(color)}" stroke-width="{fmt(sw)}"/>'
        ]
        if prefix and num:
            parts.append(
                f'<text x="{fmt(cx)}" y="{fmt(cy - 3.2 * scale)}" text-anchor="middle" '
                f'font-size="{fmt(8.2 * scale)}" font-weight="800" fill="#111827">{esc(prefix)}</text>'
            )
            parts.append(
                f'<text x="{fmt(cx)}" y="{fmt(cy + 8.6 * scale)}" text-anchor="middle" '
                f'font-size="{fmt(10.6 * scale)}" font-weight="900" fill="#111827">{esc(num)}</text>'
            )
        else:
            parts.append(
                f'<text x="{fmt(cx)}" y="{fmt(cy + 4.0 * scale)}" text-anchor="middle" '
                f'font-size="{fmt(10.0 * scale)}" font-weight="900" fill="#111827">{esc(code)}</text>'
            )
        canvas.add(layer, "".join(parts))
        return (r + sw) * 2

    if badge_style == "filled_pill":
        lbl = f"{prefix}{num}" if prefix else code
        fs = 11.0 * scale
        w = max(34.0 * scale, estimate_text_width(lbl, fs, bold=True) + 14.0 * scale)
        h = 22.0 * scale
        tc = contrast_text_color(color)
        canvas.add(
            layer,
            f'<rect x="{fmt(cx - w / 2)}" y="{fmt(cy - h / 2)}" width="{fmt(w)}" height="{fmt(h)}" '
            f'rx="{fmt(h / 2)}" fill="{esc(color)}" stroke="#FFFFFF" stroke-width="1.6"/>'
            f'<text x="{fmt(cx)}" y="{fmt(cy + 4.0 * scale)}" text-anchor="middle" '
            f'font-size="{fmt(fs)}" font-weight="800" fill="{tc}">{esc(lbl)}</text>',
        )
        return w

    # Default: jr_square (two-tone JR East / Tokyu / Kintetsu square badge)
    s = 28.0 * scale
    if prefix and num:
        canvas.add(
            layer,
            f'<rect x="{fmt(cx - s / 2)}" y="{fmt(cy - s / 2)}" width="{fmt(s)}" height="{fmt(s)}" '
            f'rx="{fmt(4.0 * scale)}" fill="#FFFFFF" stroke="{esc(color)}" stroke-width="{fmt(2.4 * scale)}"/>'
            f'<rect x="{fmt(cx - s / 2)}" y="{fmt(cy - s / 2)}" width="{fmt(s)}" height="{fmt(s * 0.44)}" '
            f'rx="{fmt(2.5 * scale)}" fill="{esc(color)}"/>'
            f'<text x="{fmt(cx)}" y="{fmt(cy - 3.6 * scale)}" text-anchor="middle" '
            f'font-size="{fmt(8.4 * scale)}" font-weight="800" fill="{contrast_text_color(color)}">{esc(prefix)}</text>'
            f'<text x="{fmt(cx)}" y="{fmt(cy + 9.4 * scale)}" text-anchor="middle" '
            f'font-size="{fmt(10.8 * scale)}" font-weight="900" fill="#111827">{esc(num)}</text>',
        )
    else:
        tc = contrast_text_color(color)
        canvas.add(
            layer,
            f'<rect x="{fmt(cx - s / 2)}" y="{fmt(cy - s / 2)}" width="{fmt(s)}" height="{fmt(s)}" '
            f'rx="{fmt(4.0 * scale)}" fill="{esc(color)}" stroke="#FFFFFF" stroke-width="1.5"/>'
            f'<text x="{fmt(cx)}" y="{fmt(cy + 4.2 * scale)}" text-anchor="middle" '
            f'font-size="{fmt(11.5 * scale)}" font-weight="900" fill="{tc}">{esc(code)}</text>',
        )
    return s
