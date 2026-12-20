"""Core SVG document builder, geometric polyline offset/fillet math, and transit badge primitives."""

from __future__ import annotations
import html
import math
import re
import unicodedata
from typing import Any, Dict, List, Optional, Sequence, Tuple

Point = Tuple[float, float]

LAYER_ORDER = [
    "backdrop",
    "zones",
    "context",
    "tracks",
    "interchanges",
    "stations",
    "labels",
    "callouts",
    "legend",
]


HEX_SAFE_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
FONT_UNSAFE_RE = re.compile(r"[<>{};\\@]|url\s*\(|/\*|\*/", re.IGNORECASE)


def sanitize_color(val: Any, fallback: str = "#334155") -> str:
    """Return a validated #RGB or #RRGGBB hex color string, or fallback if unsafe/malformed."""
    if isinstance(val, str):
        s = val.strip()
        if HEX_SAFE_RE.match(s):
            return s
    return fallback


def sanitize_font_family(val: Any, fallback: str = "sans-serif") -> str:
    """Sanitize a CSS font-family value to prevent <style> breakout or CSS url() injection."""
    if not isinstance(val, str) or not val.strip():
        return fallback
    s = val.strip()
    if FONT_UNSAFE_RE.search(s) or "\n" in s or "\r" in s:
        return fallback
    return s


def esc(text: Any) -> str:
    return html.escape(str(text if text is not None else ""), quote=True)


def fmt(val: float) -> str:
    f = float(val)
    if not math.isfinite(f):
        return "0"
    s = f"{f:.2f}"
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


def has_cjk(text: str) -> bool:
    return any(is_cjk_char(c) for c in text)


def is_cjk_only(text: str) -> bool:
    cleaned = text.strip()
    return bool(cleaned) and all(is_cjk_char(c) or c in "・ー（）()/- " for c in cleaned)


def estimate_text_width(text: str, font_size: float, bold: bool = False) -> float:
    """Estimate rendered SVG text width using Unicode East Asian Width + proportional Latin metrics."""
    if not text:
        return 0.0
    total = 0.0
    for ch in text:
        if ch == " ":
            total += 0.28 * font_size
            continue
        eaw = unicodedata.east_asian_width(ch)
        if eaw in ("W", "F") or is_cjk_char(ch):
            # Full-width CJK ideographs, Kana, Hangul, full-width punctuation
            total += (0.86 if ch in "・ー「」『』（）【】、。" else 1.00) * font_size
        elif ch in "ilIj1.,:;!|'\"`":
            total += 0.28 * font_size
        elif ch in "ftJr()[]{}-/\\":
            total += 0.36 * font_size
        elif ch in "mMwW@%#&":
            total += 0.80 * font_size
        elif ch in "OQGDHU":
            total += 0.72 * font_size
        elif ch.isdigit():
            total += 0.56 * font_size
        elif ch.isupper():
            total += 0.64 * font_size
        else:
            total += 0.53 * font_size
    return total * (1.07 if bold else 1.0)


def luminance(hex_color: str) -> float:
    c = hex_color.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6:
        return 0.0
    r, g, b = int(c[0:2], 16) / 255.0, int(c[2:4], 16) / 255.0, int(c[4:6], 16) / 255.0
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_text_color(bg_hex: str) -> str:
    return "#111827" if luminance(bg_hex) > 0.60 else "#FFFFFF"


def split_station_code(code: str) -> Tuple[str, str]:
    """Split 'NK01', 'JY 17', 'M16', 'NK06-5', 'CA68' into (prefix, number)."""
    code = code.strip()
    m = re.match(r"^([A-Za-z]+)\s*[-_]?\s*([0-9][0-9A-Za-z\-]*)$", code)
    if m:
        return m.group(1), m.group(2)
    parts = code.split()
    if len(parts) == 2:
        return parts[0], parts[1]
    return "", code


def dedupe_consecutive(points: Sequence[Point], eps: float = 0.25) -> List[Point]:
    out: List[Point] = []
    for p in points:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > eps:
            out.append((float(p[0]), float(p[1])))
    return out


def offset_polyline(points: Sequence[Point], offset: float) -> List[Point]:
    """Shift a 2D polyline laterally by `offset` px (+ shifts toward screen-left normal (-dy, dx))."""
    pts = dedupe_consecutive(points)
    if len(pts) < 2 or abs(offset) < 1e-4:
        return list(pts)

    normals: List[Point] = []
    for i in range(len(pts) - 1):
        dx = pts[i + 1][0] - pts[i][0]
        dy = pts[i + 1][1] - pts[i][1]
        length = math.hypot(dx, dy) or 1.0
        normals.append((-dy / length, dx / length))

    result: List[Point] = []
    # Start vertex
    result.append((pts[0][0] + offset * normals[0][0], pts[0][1] + offset * normals[0][1]))

    # Interior miter/bisector vertices
    for i in range(1, len(pts) - 1):
        n1 = normals[i - 1]
        n2 = normals[i]
        denom = 1.0 + (n1[0] * n2[0] + n1[1] * n2[1])
        if denom < 0.25:
            # Near-180 reversal: clamp miter
            vx, vy = offset * n2[0], offset * n2[1]
        else:
            k = offset / denom
            vx, vy = k * (n1[0] + n2[0]), k * (n1[1] + n2[1])
            mag = math.hypot(vx, vy)
            max_mag = abs(offset) * 2.6
            if mag > max_mag and mag > 0:
                vx *= max_mag / mag
                vy *= max_mag / mag
        result.append((pts[i][0] + vx, pts[i][1] + vy))

    # End vertex
    nl = normals[-1]
    result.append((pts[-1][0] + offset * nl[0], pts[-1][1] + offset * nl[1]))
    return result


def offset_variable_polyline(
    points: Sequence[Point],
    seg_offsets: Sequence[float],
) -> Tuple[List[Point], List[Point], List[float]]:
    """Offset a multi-segment polyline where each segment `i` has its own lateral offset `seg_offsets[i]`.

    Uses exact 2x2 shifted-line intersection at turns so every straight segment remains 100% parallel
    to its true 0/45/90-degree axis (never skewing hops after a corner!), and inserts a localized
    45-degree lane transition when offset changes across a collinear straight-through junction.

    Returns `(shifted_path_points, vertex_anchor_points, path_vertex_offsets)` where:
      - `shifted_path_points`: polyline vertices ready for `fillet_polyline_path`
      - `vertex_anchor_points[i]`: exact shifted position corresponding to input vertex `points[i]`
      - `path_vertex_offsets[k]`: local lateral offset at `shifted_path_points[k]` for concentric arc radii
    """
    n_pts = len(points)
    if n_pts == 0:
        return ([], [], [])
    if n_pts == 1:
        p0 = (float(points[0][0]), float(points[0][1]))
        return ([p0], [p0], [0.0])

    n_segs = n_pts - 1
    offs = [float(seg_offsets[i]) if i < len(seg_offsets) else 0.0 for i in range(n_segs)]

    dirs: List[Point] = []
    normals: List[Point] = []
    lengths: List[float] = []
    for i in range(n_segs):
        dx = float(points[i + 1][0]) - float(points[i][0])
        dy = float(points[i + 1][1]) - float(points[i][1])
        L = math.hypot(dx, dy)
        if L < 1e-6:
            tx, ty = (dirs[-1] if dirs else (1.0, 0.0))
            L = 0.0
        else:
            tx, ty = dx / L, dy / L
        dirs.append((tx, ty))
        normals.append((-ty, tx))
        lengths.append(L)

    path_pts: List[Point] = []
    path_offs: List[float] = []
    anchors: List[Point] = []

    # Start vertex
    s0 = (points[0][0] + offs[0] * normals[0][0], points[0][1] + offs[0] * normals[0][1])
    path_pts.append(s0)
    path_offs.append(offs[0])
    anchors.append(s0)

    # Interior vertices
    for i in range(1, n_pts - 1):
        px, py = float(points[i][0]), float(points[i][1])
        n1, n2 = normals[i - 1], normals[i]
        t1, t2 = dirs[i - 1], dirs[i]
        d1, d2 = offs[i - 1], offs[i]
        L1, L2 = lengths[i - 1], lengths[i]

        cross = n1[0] * n2[1] - n1[1] * n2[0]
        dot_t = t1[0] * t2[0] + t1[1] * t2[1]

        if abs(cross) > 0.12:
            # Non-collinear bend: exact 2x2 intersection of shifted lines (X - P)·n1 = d1 and (X - P)·n2 = d2
            vx = (d1 * n2[1] - d2 * n1[1]) / cross
            vy = (n1[0] * d2 - n2[0] * d1) / cross
            mag = math.hypot(vx, vy)
            max_mag = max(abs(d1), abs(d2), 1.0) * 3.2
            if mag > max_mag and mag > 0:
                vx *= max_mag / mag
                vy *= max_mag / mag
            pt = (px + vx, py + vy)
            path_pts.append(pt)
            path_offs.append(0.5 * (d1 + d2))
            anchors.append(pt)
        elif dot_t > 0:
            # Collinear straight-through
            if abs(d1 - d2) < 0.25:
                pt = (px + d2 * n2[0], py + d2 * n2[1])
                path_pts.append(pt)
                path_offs.append(d2)
                anchors.append(pt)
            else:
                # Localized 45-degree lane shift right around the junction so both straight hops stay 100% axis-true
                half_jog = min(0.5 * abs(d2 - d1), 0.28 * min(L1, L2))
                p_pre = (px - half_jog * t1[0] + d1 * n1[0], py - half_jog * t1[1] + d1 * n1[1])
                p_mid = (px + 0.5 * (d1 + d2) * n1[0], py + 0.5 * (d1 + d2) * n1[1])
                p_post = (px + half_jog * t2[0] + d2 * n2[0], py + half_jog * t2[1] + d2 * n2[1])
                path_pts.append(p_pre)
                path_offs.append(0.0)
                path_pts.append(p_post)
                path_offs.append(0.0)
                anchors.append(p_mid)
        else:
            # 180-degree reversal fallback
            pt = (px + d2 * n2[0], py + d2 * n2[1])
            path_pts.append(pt)
            path_offs.append(d2)
            anchors.append(pt)

    # End vertex
    sl = (
        float(points[-1][0]) + offs[-1] * normals[-1][0],
        float(points[-1][1]) + offs[-1] * normals[-1][1],
    )
    path_pts.append(sl)
    path_offs.append(offs[-1])
    anchors.append(sl)
    return (path_pts, anchors, path_offs)


def fillet_polyline_path(
    points: Sequence[Point],
    base_radius: float = 16.0,
    concentric_offset: float = 0.0,
    closed: bool = False,
    concentric_offsets: Optional[Sequence[float]] = None,
) -> str:
    """Convert a polyline (already shifted if needed) into an SVG path with concentric circular-arc fillets."""
    raw_pts = list(points)
    if concentric_offsets is not None and len(concentric_offsets) == len(raw_pts):
        pts: List[Point] = []
        offs_clean: List[float] = []
        for p, co in zip(raw_pts, concentric_offsets):
            if not pts or math.hypot(p[0] - pts[-1][0], p[1] - pts[-1][1]) > 0.25:
                pts.append((float(p[0]), float(p[1])))
                offs_clean.append(float(co))
    else:
        pts = dedupe_consecutive(raw_pts)
        offs_clean = [concentric_offset] * len(pts)

    if not pts:
        return ""
    if len(pts) == 1:
        return f"M {fmt(pts[0][0])} {fmt(pts[0][1])}"
    if len(pts) == 2 and not closed:
        return f"M {fmt(pts[0][0])} {fmt(pts[0][1])} L {fmt(pts[1][0])} {fmt(pts[1][1])}"

    n = len(pts)
    cmds: List[str] = []

    if closed and n >= 3:
        mx = 0.5 * (pts[0][0] + pts[1][0])
        my = 0.5 * (pts[0][1] + pts[1][1])
        cmds.append(f"M {fmt(mx)} {fmt(my)}")
        indices = [i % n for i in range(1, n + 1)]
        for curr_i in indices:
            prev_pt = pts[(curr_i - 1) % n]
            curr_pt = pts[curr_i]
            next_pt = pts[(curr_i + 1) % n]
            _append_fillet_corner(cmds, prev_pt, curr_pt, next_pt, base_radius, offs_clean[curr_i])
        cmds.append("Z")
        return " ".join(cmds)

    cmds.append(f"M {fmt(pts[0][0])} {fmt(pts[0][1])}")
    for i in range(1, n - 1):
        _append_fillet_corner(cmds, pts[i - 1], pts[i], pts[i + 1], base_radius, offs_clean[i])
    cmds.append(f"L {fmt(pts[-1][0])} {fmt(pts[-1][1])}")
    return " ".join(cmds)


def _append_fillet_corner(
    cmds: List[str],
    a: Point,
    b: Point,
    c: Point,
    base_radius: float,
    concentric_offset: float,
) -> None:
    ux, uy = a[0] - b[0], a[1] - b[1]
    wx, wy = c[0] - b[0], c[1] - b[1]
    len_u = math.hypot(ux, uy)
    len_w = math.hypot(wx, wy)
    if len_u < 1e-3 or len_w < 1e-3 or base_radius <= 0.5:
        cmds.append(f"L {fmt(b[0])} {fmt(b[1])}")
        return

    ux /= len_u
    uy /= len_u
    wx /= len_w
    wy /= len_w

    dot = max(-1.0, min(1.0, ux * wx + uy * wy))
    alpha = math.acos(dot)
    if alpha > 3.06 or alpha < 0.18:
        cmds.append(f"L {fmt(b[0])} {fmt(b[1])}")
        return

    # Forward vectors t1 = -u, t2 = w
    t1x, t1y = -ux, -uy
    t2x, t2y = wx, wy
    cross = t1x * t2y - t1y * t2x
    turn_sign = 1.0 if cross > 0 else -1.0

    r_eff = max(2.5, base_radius - turn_sign * concentric_offset)
    half_tan = math.tan(0.5 * alpha)
    if half_tan < 1e-4:
        cmds.append(f"L {fmt(b[0])} {fmt(b[1])}")
        return

    tan_dist = r_eff / half_tan
    max_tan = 0.46 * min(len_u, len_w)
    if tan_dist > max_tan:
        tan_dist = max_tan
        r_eff = tan_dist * half_tan

    tin_x = b[0] + ux * tan_dist
    tin_y = b[1] + uy * tan_dist
    tout_x = b[0] + wx * tan_dist
    tout_y = b[1] + wy * tan_dist
    sweep = 1 if cross > 0 else 0

    cmds.append(f"L {fmt(tin_x)} {fmt(tin_y)}")
    cmds.append(f"A {fmt(r_eff)} {fmt(r_eff)} 0 0 {sweep} {fmt(tout_x)} {fmt(tout_y)}")


class SvgCanvas:
    """Layered SVG document builder with semantic vector groups and CSS tokens."""

    def __init__(self, width: float, height: float, style: Dict[str, Any], title: str = "Route Map") -> None:
        self.width = max(200.0, float(width))
        self.height = max(160.0, float(height))
        self.style = style
        self.title = title
        self.defs: List[str] = []
        self._def_ids: set[str] = set()
        self.layers: Dict[str, List[str]] = {name: [] for name in LAYER_ORDER}
        self.diagnostics: List[str] = []
        self._init_standard_defs()

    def _init_standard_defs(self) -> None:
        self.add_def(
            "shadow-soft",
            '<filter id="shadow-soft" x="-10%" y="-10%" width="120%" height="120%">'
            '<feDropShadow dx="0" dy="1.5" stdDeviation="2" flood-color="#0F172A" flood-opacity="0.12"/>'
            "</filter>",
        )
        self.add_def(
            "hatch-cable",
            '<pattern id="hatch-cable" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            '<line x1="0" y1="0" x2="0" y2="6" stroke="#FFFFFF" stroke-width="2.2"/>'
            "</pattern>",
        )

    def add_def(self, def_id: str, markup: str) -> str:
        if def_id not in self._def_ids:
            self._def_ids.add(def_id)
            self.defs.append(markup)
        return def_id

    def ensure_pinstripe_pattern(self, color: str) -> str:
        safe_color = sanitize_color(color, "#334155")
        clean = re.sub(r"[^0-9a-fA-F]", "", safe_color).lower() or "334155"
        pid = f"pinstripe-{clean}"
        if pid not in self._def_ids:
            self.add_def(
                pid,
                f'<pattern id="{pid}" width="4" height="8" patternUnits="userSpaceOnUse">'
                f'<rect width="4" height="8" fill="{esc(safe_color)}"/>'
                f'<rect x="2.4" y="0" width="1.2" height="8" fill="#FFFFFF" fill-opacity="0.88"/>'
                f"</pattern>",
            )
        return pid

    def add(self, layer: str, markup: str) -> None:
        if layer not in self.layers:
            self.layers[layer] = []
        self.layers[layer].append(markup)

    def render(self) -> str:
        font_family = sanitize_font_family(self.style.get("font_family"), "sans-serif")
        bg = sanitize_color(self.style.get("background"), "#FFFFFF")
        w_str, h_str = fmt(self.width), fmt(self.height)
        lines: List[str] = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_str}" height="{h_str}" '
            f'viewBox="0 0 {w_str} {h_str}" role="img" aria-label="{esc(self.title)}">',
            f"  <title>{esc(self.title)}</title>",
            "  <defs>",
            "    <style>",
            f"      svg {{ font-family: {font_family}; text-rendering: geometricPrecision; shape-rendering: geometricPrecision; }}",
            f"      .halo {{ paint-order: stroke fill; stroke: {esc(bg)}; stroke-width: 3.6px; stroke-linejoin: round; stroke-linecap: round; }}",
            "      .halo-white { paint-order: stroke fill; stroke: #FFFFFF; stroke-width: 3.4px; stroke-linejoin: round; }",
            "      .station-node { cursor: pointer; }",
            "      .route-track, .service-band { transition: opacity 0.18s ease; }",
            "    </style>",
        ]
        for d in self.defs:
            lines.append(f"    {d}")
        lines.append("  </defs>")
        lines.append(f'  <rect id="canvas-bg" x="0" y="0" width="{w_str}" height="{h_str}" fill="{esc(bg)}"/>')
        for lname in LAYER_ORDER:
            items = self.layers.get(lname, [])
            if items:
                lines.append(f'  <g id="layer-{lname}">')
                for item in items:
                    lines.append(f"    {item}")
                lines.append("  </g>")
        lines.append("</svg>")
        return "\n".join(lines) + "\n"


def draw_track_path(
    canvas: SvgCanvas,
    path_d: str,
    color: str,
    width: float,
    track_style: str = "solid",
    dasharray: str = "",
    line_id: str = "",
    service_id: str = "",
    layer: str = "tracks",
    linecap: str = "round",
    points_for_markers: Optional[Sequence[Point]] = None,
) -> None:
    """Render a transit track or service band in any supported style (solid, shinkansen, cased, dashed, one_way)."""
    if not path_d:
        return
    attrs = ['class="route-track"', f'fill="none"', f'stroke-linejoin="round"', f'stroke-linecap="{esc(linecap)}"']
    if line_id:
        attrs.append(f'data-line-id="{esc(line_id)}"')
    if service_id:
        attrs.append(f'data-service-id="{esc(service_id)}"')
    base_attr = " ".join(attrs)

    if track_style == "shinkansen":
        outer_w = max(4.5, width)
        inner_w = max(2.2, outer_w * 0.56)
        tie_len = max(4.0, outer_w * 0.9)
        tie_attrs = [a for a in attrs if not a.startswith("stroke-linecap=")]
        tie_attrs.append('stroke-linecap="butt"')
        tie_attr = " ".join(tie_attrs)
        canvas.add(layer, f'<path d="{path_d}" {base_attr} stroke="{esc(color)}" stroke-width="{fmt(outer_w)}"/>')
        canvas.add(layer, f'<path d="{path_d}" {base_attr} stroke="#FFFFFF" stroke-width="{fmt(inner_w)}"/>')
        canvas.add(
            layer,
            f'<path d="{path_d}" {tie_attr} stroke="{esc(color)}" stroke-width="{fmt(inner_w)}" '
            f'stroke-dasharray="{fmt(tie_len)},{fmt(tie_len)}"/>',
        )
    elif track_style in ("cased", "double_track"):
        outer_w = max(4.0, width)
        inner_w = max(1.6, outer_w * 0.42)
        canvas.add(layer, f'<path d="{path_d}" {base_attr} stroke="{esc(color)}" stroke-width="{fmt(outer_w)}"/>')
        canvas.add(layer, f'<path d="{path_d}" {base_attr} stroke="#FFFFFF" stroke-width="{fmt(inner_w)}"/>')
    else:
        da = dasharray
        if not da:
            if track_style == "dashed":
                da = f"{fmt(width * 1.6)},{fmt(width * 1.1)}"
            elif track_style == "dotted":
                da = f"{fmt(max(1.5, width * 0.35))},{fmt(max(3.0, width * 1.1))}"
        da_attr = f' stroke-dasharray="{esc(da)}"' if da else ""
        canvas.add(layer, f'<path d="{path_d}" {base_attr} stroke="{esc(color)}" stroke-width="{fmt(width)}"{da_attr}/>')

    if (track_style == "one_way" or points_for_markers) and points_for_markers and len(points_for_markers) >= 2:
        _draw_midpoint_chevrons(canvas, points_for_markers, width, color, line_id, layer)


def _draw_midpoint_chevrons(
    canvas: SvgCanvas,
    pts: Sequence[Point],
    width: float,
    color: str,
    line_id: str,
    layer: str,
) -> None:
    for i in range(len(pts) - 1):
        dx = pts[i + 1][0] - pts[i][0]
        dy = pts[i + 1][1] - pts[i][1]
        seg_len = math.hypot(dx, dy)
        if seg_len < 28.0:
            continue
        mx = 0.5 * (pts[i][0] + pts[i + 1][0])
        my = 0.5 * (pts[i][1] + pts[i + 1][1])
        ang = math.degrees(math.atan2(dy, dx))
        sz = max(2.6, min(5.0, width * 0.45))
        stroke_c = "#FFFFFF" if width >= 5.0 else color
        sw = 1.6 if width >= 5.0 else 1.4
        data_attr = f' data-line-id="{esc(line_id)}"' if line_id else ""
        canvas.add(
            layer,
            f'<path d="M {fmt(-sz)} {fmt(-sz * 0.75)} L {fmt(sz * 0.5)} 0 L {fmt(-sz)} {fmt(sz * 0.75)}" '
            f'transform="translate({fmt(mx)},{fmt(my)}) rotate({fmt(ang)})" '
            f'fill="none" stroke="{esc(stroke_c)}" stroke-width="{fmt(sw)}" '
            f'stroke-linecap="round" stroke-linejoin="round"{data_attr}/>',
        )


def draw_station_badge(
    canvas: SvgCanvas,
    cx: float,
    cy: float,
    code: str,
    color: str,
    badge_style: str = "circle_ring",
    scale: float = 1.0,
    station_id: str = "",
    layer: str = "stations",
    tick_angle_deg: float = 0.0,
    track_width: float = 6.0,
) -> Tuple[float, float]:
    """Draw a station marker or numbering badge at (cx, cy). Returns (half_w, half_h) bounding extent."""
    data_attr = f' class="station-node" data-station-id="{esc(station_id)}"' if station_id else ' class="station-node"'
    prefix, num = split_station_code(code)

    if badge_style == "circle_ring" and code:
        r = 10.5 * scale
        sw = 2.4 * scale
        parts = [f'<g{data_attr}>']
        parts.append(
            f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(r)}" fill="#FFFFFF" '
            f'stroke="{esc(color)}" stroke-width="{fmt(sw)}"/>'
        )
        if prefix and num:
            parts.append(
                f'<text x="{fmt(cx)}" y="{fmt(cy - 2.3 * scale)}" text-anchor="middle" '
                f'font-size="{fmt(6.2 * scale)}" font-weight="700" fill="#111827">{esc(prefix)}</text>'
            )
            num_fs = (7.2 if len(num) <= 2 else 5.8) * scale
            parts.append(
                f'<text x="{fmt(cx)}" y="{fmt(cy + 6.0 * scale)}" text-anchor="middle" '
                f'font-size="{fmt(num_fs)}" font-weight="800" fill="#111827">{esc(num)}</text>'
            )
        else:
            parts.append(
                f'<text x="{fmt(cx)}" y="{fmt(cy + 3.0 * scale)}" text-anchor="middle" '
                f'font-size="{fmt(7.6 * scale)}" font-weight="800" fill="#111827">{esc(code)}</text>'
            )
        parts.append("</g>")
        canvas.add(layer, "".join(parts))
        return (r + sw * 0.5, r + sw * 0.5)

    if badge_style == "filled_pill" and code:
        label = f"{prefix}{num}" if prefix else code
        fs = 7.8 * scale
        w = max(21.0 * scale, estimate_text_width(label, fs, bold=True) + 7.5 * scale)
        h = 13.0 * scale
        tc = contrast_text_color(color)
        canvas.add(
            layer,
            f'<g{data_attr}>'
            f'<rect x="{fmt(cx - w / 2)}" y="{fmt(cy - h / 2)}" width="{fmt(w)}" height="{fmt(h)}" '
            f'rx="{fmt(h / 2)}" fill="{esc(color)}" stroke="#FFFFFF" stroke-width="{fmt(1.2 * scale)}"/>'
            f'<text x="{fmt(cx)}" y="{fmt(cy + 2.8 * scale)}" text-anchor="middle" '
            f'font-size="{fmt(fs)}" font-weight="800" fill="{tc}">{esc(label)}</text>'
            f"</g>",
        )
        return (w / 2 + 1.0, h / 2 + 1.0)

    if badge_style == "jr_square" and code:
        if prefix and num:
            s = 19.0 * scale
            sw = 2.0 * scale
            canvas.add(
                layer,
                f'<g{data_attr}>'
                f'<rect x="{fmt(cx - s / 2)}" y="{fmt(cy - s / 2)}" width="{fmt(s)}" height="{fmt(s)}" '
                f'rx="{fmt(3.0 * scale)}" fill="#FFFFFF" stroke="{esc(color)}" stroke-width="{fmt(sw)}"/>'
                f'<rect x="{fmt(cx - s / 2)}" y="{fmt(cy - s / 2)}" width="{fmt(s)}" height="{fmt(s * 0.44)}" '
                f'rx="{fmt(2.0 * scale)}" fill="{esc(color)}"/>'
                f'<text x="{fmt(cx)}" y="{fmt(cy - 2.3 * scale)}" text-anchor="middle" '
                f'font-size="{fmt(6.2 * scale)}" font-weight="800" fill="{contrast_text_color(color)}">{esc(prefix)}</text>'
                f'<text x="{fmt(cx)}" y="{fmt(cy + 6.7 * scale)}" text-anchor="middle" '
                f'font-size="{fmt(7.6 * scale)}" font-weight="800" fill="#111827">{esc(num)}</text>'
                f"</g>",
            )
            return (s / 2 + sw * 0.5, s / 2 + sw * 0.5)
        else:
            s = 15.0 * scale
            tc = contrast_text_color(color)
            canvas.add(
                layer,
                f'<g{data_attr}>'
                f'<rect x="{fmt(cx - s / 2)}" y="{fmt(cy - s / 2)}" width="{fmt(s)}" height="{fmt(s)}" '
                f'rx="{fmt(2.4 * scale)}" fill="{esc(color)}" stroke="#FFFFFF" stroke-width="1.2"/>'
                f'<text x="{fmt(cx)}" y="{fmt(cy + 3.4 * scale)}" text-anchor="middle" '
                f'font-size="{fmt(9.2 * scale)}" font-weight="800" fill="{tc}">{esc(code)}</text>'
                f"</g>",
            )
            return (s / 2 + 1.0, s / 2 + 1.0)

    if badge_style == "tick":
        rad = math.radians(tick_angle_deg)
        nx, ny = -math.sin(rad), math.cos(rad)
        start = track_width * 0.35
        end = track_width * 0.5 + 4.4 * scale
        x1, y1 = cx + nx * start, cy + ny * start
        x2, y2 = cx + nx * end, cy + ny * end
        canvas.add(
            layer,
            f'<g{data_attr}>'
            f'<line x1="{fmt(x1)}" y1="{fmt(y1)}" x2="{fmt(x2)}" y2="{fmt(y2)}" '
            f'stroke="{esc(color)}" stroke-width="{fmt(2.4 * scale)}" stroke-linecap="butt"/>'
            f"</g>",
        )
        return (end, end)

    # Default: crisp white circle dot on track
    r = max(3.6, track_width * 0.52) * scale
    canvas.add(
        layer,
        f'<g{data_attr}>'
        f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(r)}" fill="#FFFFFF" '
        f'stroke="{esc(color)}" stroke-width="{fmt(max(1.8, r * 0.45))}"/>'
        f"</g>",
    )
    return (r + 1.5, r + 1.5)


def draw_line_symbol_badge(
    canvas: SvgCanvas,
    cx: float,
    cy: float,
    symbol: str,
    color: str,
    badge_style: str = "jr_square",
    scale: float = 1.0,
    layer: str = "legend",
) -> float:
    """Draw a line-level icon badge ([A], (G), [M], etc.) and return its width."""
    if not symbol:
        w = 18.0 * scale
        canvas.add(
            layer,
            f'<line x1="{fmt(cx - w / 2)}" y1="{fmt(cy)}" x2="{fmt(cx + w / 2)}" y2="{fmt(cy)}" '
            f'stroke="{esc(color)}" stroke-width="{fmt(5.0 * scale)}" stroke-linecap="round"/>',
        )
        return w
    if badge_style == "circle_ring":
        r = 8.5 * scale
        canvas.add(
            layer,
            f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(r)}" fill="#FFFFFF" '
            f'stroke="{esc(color)}" stroke-width="{fmt(2.6 * scale)}"/>'
            f'<text x="{fmt(cx)}" y="{fmt(cy + 3.1 * scale)}" text-anchor="middle" '
            f'font-size="{fmt(8.6 * scale)}" font-weight="800" fill="#111827">{esc(symbol)}</text>',
        )
        return r * 2 + 3.0
    if badge_style == "circle_filled":
        r = 8.5 * scale
        tc = contrast_text_color(color)
        canvas.add(
            layer,
            f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(r)}" fill="{esc(color)}"/>'
            f'<text x="{fmt(cx)}" y="{fmt(cy + 3.1 * scale)}" text-anchor="middle" '
            f'font-size="{fmt(8.8 * scale)}" font-weight="800" fill="{tc}">{esc(symbol)}</text>',
        )
        return r * 2 + 2.0
    # Default: JR square badge
    s = 16.5 * scale
    tc = contrast_text_color(color)
    canvas.add(
        layer,
        f'<rect x="{fmt(cx - s / 2)}" y="{fmt(cy - s / 2)}" width="{fmt(s)}" height="{fmt(s)}" '
        f'rx="{fmt(2.6 * scale)}" fill="{esc(color)}"/>'
        f'<text x="{fmt(cx)}" y="{fmt(cy + 3.3 * scale)}" text-anchor="middle" '
        f'font-size="{fmt(9.2 * scale)}" font-weight="800" fill="{tc}">{esc(symbol)}</text>',
    )
    return s + 2.0


def draw_facility_icon(
    canvas: SvgCanvas,
    cx: float,
    cy: float,
    kind: str,
    size: float = 11.0,
    layer: str = "callouts",
) -> float:
    """Draw a compact vector transit pictogram (step_free/wheelchair, airport, hsr, ferry, bus).

    Returns the horizontal width consumed.
    """
    k = str(kind).strip().lower()
    r = size * 0.5
    if k in ("step_free", "wheelchair", "accessible", "ada"):
        canvas.add(
            layer,
            f'<g transform="translate({fmt(cx)},{fmt(cy)})">'
            f'<circle cx="0" cy="0" r="{fmt(r)}" fill="#0284C7"/>'
            f'<circle cx="0.2" cy="{fmt(-r * 0.42)}" r="{fmt(r * 0.19)}" fill="#FFFFFF"/>'
            f'<path d="M {fmt(-r * 0.12)} {fmt(-r * 0.15)} L {fmt(-r * 0.05)} {fmt(r * 0.25)} '
            f'L {fmt(r * 0.34)} {fmt(r * 0.25)} L {fmt(r * 0.46)} {fmt(r * 0.52)}" '
            f'fill="none" stroke="#FFFFFF" stroke-width="{fmt(max(1.0, size * 0.11))}" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="M {fmt(-r * 0.38)} {fmt(r * 0.05)} A {fmt(r * 0.36)} {fmt(r * 0.36)} 0 1 0 {fmt(r * 0.22)} {fmt(r * 0.48)}" '
            f'fill="none" stroke="#FFFFFF" stroke-width="{fmt(max(1.0, size * 0.11))}" stroke-linecap="round"/>'
            f"</g>",
        )
        return size + 2.0
    if k in ("airport", "flight", "air"):
        canvas.add(
            layer,
            f'<g transform="translate({fmt(cx)},{fmt(cy)})">'
            f'<circle cx="0" cy="0" r="{fmt(r)}" fill="#1E293B"/>'
            f'<path d="M 0 {fmt(-r * 0.62)} L {fmt(r * 0.14)} {fmt(-r * 0.12)} L {fmt(r * 0.62)} {fmt(r * 0.12)} '
            f'L {fmt(r * 0.62)} {fmt(r * 0.28)} L {fmt(r * 0.14)} {fmt(r * 0.12)} L {fmt(r * 0.12)} {fmt(r * 0.46)} '
            f'L {fmt(r * 0.32)} {fmt(r * 0.58)} L {fmt(r * 0.32)} {fmt(r * 0.68)} L 0 {fmt(r * 0.58)} '
            f'L {fmt(-r * 0.32)} {fmt(r * 0.68)} L {fmt(-r * 0.32)} {fmt(r * 0.58)} L {fmt(-r * 0.12)} {fmt(r * 0.46)} '
            f'L {fmt(-r * 0.14)} {fmt(r * 0.12)} L {fmt(-r * 0.62)} {fmt(r * 0.28)} L {fmt(-r * 0.62)} {fmt(r * 0.12)} '
            f'L {fmt(-r * 0.14)} {fmt(-r * 0.12)} Z" fill="#FFFFFF"/>'
            f"</g>",
        )
        return size + 2.0
    if k in ("hsr", "shinkansen", "high_speed"):
        canvas.add(
            layer,
            f'<g transform="translate({fmt(cx)},{fmt(cy)})">'
            f'<rect x="{fmt(-r)}" y="{fmt(-r)}" width="{fmt(size)}" height="{fmt(size)}" rx="{fmt(size * 0.22)}" fill="#0369A1"/>'
            f'<path d="M {fmt(-r * 0.65)} {fmt(r * 0.35)} L {fmt(r * 0.25)} {fmt(r * 0.35)} '
            f'Q {fmt(r * 0.72)} {fmt(r * 0.35)} {fmt(r * 0.72)} {fmt(r * 0.05)} '
            f'Q {fmt(r * 0.55)} {fmt(-r * 0.35)} {fmt(r * 0.05)} {fmt(-r * 0.35)} '
            f'L {fmt(-r * 0.65)} {fmt(-r * 0.35)} Z" fill="#FFFFFF"/>'
            f'<line x1="{fmt(-r * 0.55)}" y1="{fmt(r * 0.05)}" x2="{fmt(r * 0.45)}" y2="{fmt(r * 0.05)}" '
            f'stroke="#0369A1" stroke-width="{fmt(max(0.9, size * 0.10))}"/>'
            f"</g>",
        )
        return size + 2.0
    if k in ("ferry", "boat", "ship"):
        canvas.add(
            layer,
            f'<g transform="translate({fmt(cx)},{fmt(cy)})">'
            f'<circle cx="0" cy="0" r="{fmt(r)}" fill="#0E7490"/>'
            f'<path d="M {fmt(-r * 0.58)} {fmt(r * 0.10)} L {fmt(r * 0.58)} {fmt(r * 0.10)} '
            f'L {fmt(r * 0.40)} {fmt(r * 0.45)} L {fmt(-r * 0.40)} {fmt(r * 0.45)} Z" fill="#FFFFFF"/>'
            f'<rect x="{fmt(-r * 0.30)}" y="{fmt(-r * 0.34)}" width="{fmt(r * 0.60)}" height="{fmt(r * 0.36)}" rx="1" fill="#FFFFFF"/>'
            f"</g>",
        )
        return size + 2.0
    if k in ("national_rail", "nr", "uk_rail", "br"):
        # Authentic British Rail / National Rail red double-arrow emblem
        s = size * 0.52
        canvas.add(
            layer,
            f'<g transform="translate({fmt(cx)},{fmt(cy)})" fill="none" stroke="#E41E26" stroke-width="{fmt(max(1.3, size * 0.13))}" stroke-linecap="square" stroke-linejoin="miter">'
            f'<line x1="{fmt(-s * 1.15)}" y1="{fmt(-s * 0.35)}" x2="{fmt(s * 1.15)}" y2="{fmt(-s * 0.35)}"/>'
            f'<line x1="{fmt(-s * 1.15)}" y1="{fmt(s * 0.35)}" x2="{fmt(s * 1.15)}" y2="{fmt(s * 0.35)}"/>'
            f'<polyline points="{fmt(-s * 0.35)},{fmt(-s * 0.78)} {fmt(s * 0.42)},{fmt(-s * 0.35)} {fmt(-s * 0.42)},{fmt(s * 0.35)} {fmt(s * 0.35)},{fmt(s * 0.78)}"/>'
            f"</g>",
        )
        return size * 1.35 + 2.0
    if k in ("tfl_roundel", "underground", "tube"):
        # London Underground red ring + navy bar roundel
        canvas.add(
            layer,
            f'<g transform="translate({fmt(cx)},{fmt(cy)})">'
            f'<circle cx="0" cy="0" r="{fmt(r * 0.78)}" fill="none" stroke="#DC241F" stroke-width="{fmt(max(1.8, size * 0.22))}"/>'
            f'<rect x="{fmt(-r * 1.05)}" y="{fmt(-r * 0.22)}" width="{fmt(r * 2.10)}" height="{fmt(r * 0.44)}" fill="#0019A8"/>'
            f"</g>",
        )
        return size + 3.0
    if k in ("oyster",):
        # TfL Oyster split-blue circle icon
        canvas.add(
            layer,
            f'<g transform="translate({fmt(cx)},{fmt(cy)})">'
            f'<circle cx="0" cy="0" r="{fmt(r)}" fill="#0019A8"/>'
            f'<path d="M 0 {fmt(-r)} A {fmt(r)} {fmt(r)} 0 0 1 0 {fmt(r)} Z" fill="#00A0E2"/>'
            f'<circle cx="0" cy="0" r="{fmt(r * 0.32)}" fill="#FFFFFF"/>'
            f"</g>",
        )
        return size + 2.0
    if k in ("contactless", "payg"):
        # Contactless payment radio-wave symbol
        canvas.add(
            layer,
            f'<g transform="translate({fmt(cx)},{fmt(cy)})" fill="none" stroke="#111827" stroke-width="{fmt(max(1.1, size * 0.11))}" stroke-linecap="round">'
            f'<path d="M {fmt(-r * 0.35)} {fmt(-r * 0.26)} A {fmt(r * 0.35)} {fmt(r * 0.35)} 0 0 1 {fmt(-r * 0.35)} {fmt(r * 0.26)}"/>'
            f'<path d="M {fmt(-r * 0.05)} {fmt(-r * 0.48)} A {fmt(r * 0.62)} {fmt(r * 0.62)} 0 0 1 {fmt(-r * 0.05)} {fmt(r * 0.48)}"/>'
            f'<path d="M {fmt(r * 0.26)} {fmt(-r * 0.68)} A {fmt(r * 0.90)} {fmt(r * 0.90)} 0 0 1 {fmt(r * 0.26)} {fmt(r * 0.68)}"/>'
            f"</g>",
        )
        return size + 2.0
    # Generic bus/tram pill
    canvas.add(
        layer,
        f'<g transform="translate({fmt(cx)},{fmt(cy)})">'
        f'<rect x="{fmt(-r)}" y="{fmt(-r)}" width="{fmt(size)}" height="{fmt(size)}" rx="{fmt(size * 0.22)}" fill="#475569"/>'
        f'<rect x="{fmt(-r * 0.50)}" y="{fmt(-r * 0.52)}" width="{fmt(r * 1.0)}" height="{fmt(r * 0.92)}" rx="1.4" fill="#FFFFFF"/>'
        f'<rect x="{fmt(-r * 0.38)}" y="{fmt(-r * 0.40)}" width="{fmt(r * 0.76)}" height="{fmt(r * 0.36)}" fill="#475569"/>'
        f"</g>",
    )
    return size + 2.0


def catmull_rom_path(points: Sequence[Point], tension: float = 0.5) -> str:
    """Build a smooth SVG cubic Bezier path passing through all control points."""
    pts = dedupe_consecutive(points)
    if len(pts) < 2:
        return ""
    if len(pts) == 2:
        return f"M {fmt(pts[0][0])} {fmt(pts[0][1])} L {fmt(pts[1][0])} {fmt(pts[1][1])}"
    cmds = [f"M {fmt(pts[0][0])} {fmt(pts[0][1])}"]
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[i - 1] if i > 0 else pts[i]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[i + 2] if i + 2 < n else pts[i + 1]
        c1x = p1[0] + (p2[0] - p0[0]) * tension / 3.0
        c1y = p1[1] + (p2[1] - p0[1]) * tension / 3.0
        c2x = p2[0] - (p3[0] - p1[0]) * tension / 3.0
        c2y = p2[1] - (p3[1] - p1[1]) * tension / 3.0
        cmds.append(f"C {fmt(c1x)} {fmt(c1y)}, {fmt(c2x)} {fmt(c2y)}, {fmt(p2[0])} {fmt(p2[1])}")
    return " ".join(cmds)


def draw_br_double_arrow(
    canvas: SvgCanvas,
    cx: float,
    cy: float,
    width: float = 112.0,
    color: str = "#FF4500",
    layer: str = "callouts",
) -> None:
    """Draw the iconic British Rail / National Rail double-arrow logo centered at (cx, cy)."""
    hw = width * 0.5
    h = width * 0.58
    sw = max(4.0, width * 0.088)
    safe_c = sanitize_color(color, "#FF4500")
    canvas.add(
        layer,
        f'<g transform="translate({fmt(cx)},{fmt(cy)})" fill="none" stroke="{esc(safe_c)}" '
        f'stroke-width="{fmt(sw)}" stroke-linecap="butt" stroke-linejoin="miter">'
        f'<line x1="{fmt(-hw)}" y1="{fmt(-h * 0.24)}" x2="{fmt(hw)}" y2="{fmt(-h * 0.24)}"/>'
        f'<line x1="{fmt(-hw)}" y1="{fmt(h * 0.24)}" x2="{fmt(hw)}" y2="{fmt(h * 0.24)}"/>'
        f'<polyline points="{fmt(-hw * 0.34)},{fmt(-h * 0.52)} {fmt(hw * 0.38)},{fmt(-h * 0.24)} '
        f'{fmt(-hw * 0.38)},{fmt(h * 0.24)} {fmt(hw * 0.34)},{fmt(h * 0.52)}"/>'
        f"</g>",
    )
