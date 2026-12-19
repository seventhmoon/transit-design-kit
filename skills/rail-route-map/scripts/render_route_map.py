#!/usr/bin/env python3
"""Deterministic zero-dependency transit route map SVG + Interactive HTML compiler.

Supports 9 layout families and 37 authentic operator visual presets:
  Layouts:
    - vertical_corridor   (Nankai / Odakyu / Keisei / Keikyu / Meitetsu / Nishitetsu parallel service-dot matrix)
    - horizontal_strip    (Hankyu split-pillar & Hanshin dot-matrix horizontal stopping strips)
    - in_car_lcd          (Tokyo Metro / JR East / Toei single-line over-door & LCD route strip)
    - platform_guide      (JR East / TfL origin-centric travel-minute & split-diamond platform pillar guide)
    - dual_spine          (Taoyuan Airport MRT badge-centered Express/Commuter dual-track poster)
    - urban_corridor      (Tokyo Metro urban-planning smooth Catmull-Rom geographic corridor sheet)
    - octilinear_network  (JR Group, Tokyo/Osaka Subway, Tokyu, Kintetsu, & 9 international metro/rail presets)
    - frequency_network   (London Frequency Map tph-scaled bundled schematic)
    - geographic_overlay  (Lat/Lon equirectangular regional & tourist rail maps, e.g. JR Hokkaido)

  Presets (34):
    Japanese Major Private Railways (all 16 Ote-Shitetsu + Toei):
      tobu, seibu, keisei, keio, odakyu, tokyu, keikyu, tokyo_metro, tokyo_subway,
      toei_subway, sotetsu, meitetsu, kintetsu, nankai, keihan, hankyu, hanshin, nishitetsu
    JR Group & Urban Subways:
      jr_west, jr_east, jr_central, jr_regional, osaka_metro, in_car_lcd
    International Transit Systems:
      london_frequency, tfl_tube, nyc_subway, paris_metro, berlin_sbahn,
      hk_mtr, taipei_mrt, singapore_mrt, seoul_metro, sbb_swiss
"""

from __future__ import annotations
import argparse
import copy
import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from export_map import _validate_scale, export_pdf, export_png  # noqa: E402
from lib.html_viewer import build_interactive_html  # noqa: E402
from lib.presets import LAYOUT_TYPES, PRESETS, resolve_style  # noqa: E402
from lib.render_corridor import (  # noqa: E402
    render_horizontal_strip,
    render_in_car_lcd,
    render_vertical_corridor,
)
from lib.render_dual_spine import render_dual_spine  # noqa: E402
from lib.render_network import render_network_map  # noqa: E402
from lib.render_platform_guide import render_platform_guide  # noqa: E402
from lib.render_urban_corridor import render_urban_corridor  # noqa: E402
from validate_spec import validate_spec_dict  # noqa: E402


ASPECT_PRESETS: Dict[str, float] = {
    "portrait": 3.0 / 4.0,
    "landscape": 4.0 / 3.0,
    "square": 1.0,
    "poster": 2.0 / 3.0,
    "widescreen": 16.0 / 9.0,
    "story": 9.0 / 16.0,
}


def parse_aspect_ratio(val: str) -> float:
    """Parse an aspect ratio keyword ('portrait', 'landscape', 'square', 'poster', 'widescreen', 'story') or 'W:H'."""
    s = val.strip().lower()
    if s in ASPECT_PRESETS:
        return ASPECT_PRESETS[s]
    m = re.match(r"^(\d+(?:\.\d+)?)\s*[:/x]\s*(\d+(?:\.\d+)?)$", s)
    if not m:
        raise ValueError(f"Invalid --aspect '{val}'. Use portrait, landscape, square, poster, widescreen, story, or W:H (e.g. 4:3).")
    w, h = float(m.group(1)), float(m.group(2))
    if w <= 0 or h <= 0:
        raise ValueError("--aspect dimensions must be positive.")
    ratio = w / h
    if ratio < 0.25 or ratio > 4.0:
        raise ValueError(f"--aspect ratio {ratio:.2f} out of safe range [0.25, 4.0].")
    return ratio


def apply_aspect_frame(svg_text: str, target_ratio: float, bg_color: str = "#FFFFFF") -> str:
    """Pad an SVG symmetrically with `bg_color` to match `target_ratio` (W/H) without distorting vectors."""
    m = re.search(
        r'<svg([^>]*?)\bwidth="([0-9.]+)"([^>]*?)\bheight="([0-9.]+)"([^>]*?)\bviewBox="0 0 ([0-9.]+) ([0-9.]+)"([^>]*)>',
        svg_text,
    )
    if not m:
        return svg_text
    w = float(m.group(2))
    h = float(m.group(4))
    if w <= 0 or h <= 0:
        return svg_text
    cur_r = w / h
    if abs(cur_r - target_ratio) < 0.015:
        return svg_text

    if cur_r < target_ratio:
        new_w = h * target_ratio
        new_h = h
    else:
        new_w = w
        new_h = w / target_ratio

    dx = 0.5 * (new_w - w)
    dy = 0.5 * (new_h - h)
    nw_s = f"{new_w:.2f}".rstrip("0").rstrip(".")
    nh_s = f"{new_h:.2f}".rstrip("0").rstrip(".")
    dx_s = f"{dx:.2f}".rstrip("0").rstrip(".")
    dy_s = f"{dy:.2f}".rstrip("0").rstrip(".")

    new_open = (
        f'<svg{m.group(1)}width="{nw_s}"{m.group(3)}height="{nh_s}"'
        f'{m.group(5)}viewBox="0 0 {nw_s} {nh_s}"{m.group(8)}>'
    )
    framed = svg_text[: m.start()] + new_open + svg_text[m.end() :]
    bg_pattern = re.compile(r'(<rect id="canvas-bg"[^>]*/>)')
    if bg_pattern.search(framed):
        framed = bg_pattern.sub(
            f'<rect id="canvas-bg" x="0" y="0" width="{nw_s}" height="{nh_s}" fill="{bg_color}"/>\n'
            f'  <g id="aspect-frame" transform="translate({dx_s},{dy_s})">',
            framed,
            count=1,
        )
        idx_close = framed.rfind("</svg>")
        if idx_close != -1:
            framed = framed[:idx_close] + "  </g>\n" + framed[idx_close:]
    return framed


def compile_route_map_with_diagnostics(spec: Dict[str, Any]) -> tuple[str, Dict[str, Any], list[str]]:
    """Compile a validated route-map specification dict into (svg_string, resolved_style, diagnostics)."""
    style = resolve_style(spec)
    layout_type = style["layout_type"]

    if layout_type == "vertical_corridor":
        canvas = render_vertical_corridor(spec, style)
    elif layout_type == "horizontal_strip":
        canvas = render_horizontal_strip(spec, style)
    elif layout_type == "in_car_lcd":
        canvas = render_in_car_lcd(spec, style)
    elif layout_type == "platform_guide":
        canvas = render_platform_guide(spec, style)
    elif layout_type == "dual_spine":
        canvas = render_dual_spine(spec, style)
    elif layout_type == "urban_corridor":
        canvas = render_urban_corridor(spec, style)
    elif layout_type in ("octilinear_network", "frequency_network", "geographic_overlay"):
        canvas = render_network_map(spec, style)
    else:
        raise ValueError(f"Unsupported layout.type: {layout_type}")

    return (canvas.render(), style, list(getattr(canvas, "diagnostics", [])))


def compile_route_map(spec: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
    """Compile a validated route-map specification dict into (svg_string, resolved_style)."""
    svg_text, style, _ = compile_route_map_with_diagnostics(spec)
    return (svg_text, style)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render a .route-map.json specification to clean SVG, interactive HTML, PNG, and/or PDF."
    )
    parser.add_argument("spec", type=Path, help="Input .route-map.json file")
    parser.add_argument("--svg", type=Path, help="Output SVG path (defaults to <spec_stem>.svg)")
    parser.add_argument("--html", type=Path, help="Optional output interactive HTML viewer path")
    parser.add_argument("--png", type=Path, help="Optional output high-DPI PNG path")
    parser.add_argument("--pdf", type=Path, help="Optional output vector PDF path")
    parser.add_argument("--all", action="store_true", help="Emit .svg, .html, .png, and .pdf side-by-side")
    parser.add_argument(
        "--image-only",
        action="store_true",
        help="Emit only the high-DPI PNG image (writes intermediate SVG to a temp folder)",
    )
    parser.add_argument(
        "--aspect",
        type=str,
        help="Optional target frame aspect ratio without stretching vectors (portrait, landscape, square, poster, widescreen, story, or W:H)",
    )
    parser.add_argument("--preset", choices=sorted(PRESETS.keys()), help="Override style.preset")
    parser.add_argument("--layout", choices=sorted(LAYOUT_TYPES), help="Override layout.type")
    parser.add_argument("--scale", type=float, default=2.0, help="PNG export scale factor (default: 2.0)")
    parser.add_argument(
        "--check-overlaps",
        action="store_true",
        help="Report any remaining label/element overlap diagnostics detected during rendering",
    )
    args = parser.parse_args()

    if not args.spec.exists():
        print(f"ERROR: Spec file not found: {args.spec}", file=sys.stderr)
        return 1
    if args.spec.stat().st_size > 32 * 1024 * 1024:
        print("ERROR: Spec file exceeds 32 MiB safety limit.", file=sys.stderr)
        return 1
    target_aspect: Optional[float] = None
    if args.aspect:
        try:
            target_aspect = parse_aspect_ratio(args.aspect)
        except ValueError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
    if args.png or args.all or args.image_only:
        try:
            _validate_scale(args.scale)
        except ValueError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

    try:
        raw_spec = json.loads(args.spec.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"ERROR: Invalid JSON in {args.spec}: {exc}", file=sys.stderr)
        return 1

    spec = copy.deepcopy(raw_spec)
    if args.preset:
        spec.setdefault("style", {})["preset"] = args.preset
    if args.layout:
        spec.setdefault("layout", {})["type"] = args.layout

    errors, warnings = validate_spec_dict(spec)
    for w in warnings:
        print(f"WARN:  {w}")
    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1

    stem = args.spec.name
    for suffix in (".route-map.json", ".json"):
        if stem.endswith(suffix):
            stem = stem[: -len(suffix)]
            break
    base_dir = args.spec.parent

    svg_text, resolved_style, diagnostics = compile_route_map_with_diagnostics(spec)
    if target_aspect is not None:
        svg_text = apply_aspect_frame(svg_text, target_aspect, bg_color=resolved_style.get("background", "#FFFFFF"))

    if args.check_overlaps:
        if diagnostics:
            for diag in diagnostics:
                print(f"OVERLAP: {diag}")
        else:
            print("OVERLAP CHECK: 0 label overlaps detected.")

    if args.image_only:
        png_out = args.png or (base_dir / f"{stem}.png")
        with tempfile.TemporaryDirectory(prefix="rail_route_map_") as tmpdir:
            tmp_svg = Path(tmpdir) / f"{stem}.svg"
            tmp_svg.write_text(svg_text, encoding="utf-8")
            backend = export_png(tmp_svg, png_out, scale=args.scale)
        print(
            f"Exported PNG  -> {png_out} "
            f"({args.scale}x via {backend}, preset='{resolved_style['preset']}', layout='{resolved_style['layout_type']}')"
        )
        return 0

    svg_out = args.svg or (base_dir / f"{stem}.svg")
    html_out = args.html or ((base_dir / f"{stem}.html") if args.all else None)
    png_out = args.png or ((base_dir / f"{stem}.png") if args.all else None)
    pdf_out = args.pdf or ((base_dir / f"{stem}.pdf") if args.all else None)

    svg_out.parent.mkdir(parents=True, exist_ok=True)
    svg_out.write_text(svg_text, encoding="utf-8")
    print(
        f"Rendered SVG  -> {svg_out} "
        f"(preset='{resolved_style['preset']}', layout='{resolved_style['layout_type']}')"
    )

    if html_out:
        html_out.parent.mkdir(parents=True, exist_ok=True)
        html_text = build_interactive_html(svg_text, spec, resolved_style)
        html_out.write_text(html_text, encoding="utf-8")
        print(f"Rendered HTML -> {html_out}")

    if pdf_out:
        backend = export_pdf(svg_out, pdf_out)
        print(f"Exported PDF  -> {pdf_out} (via {backend})")

    if png_out:
        backend = export_png(svg_out, png_out, scale=args.scale)
        print(f"Exported PNG  -> {png_out} ({args.scale}x via {backend})")

    return 0


if __name__ == "__main__":
    sys.exit(main())
