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
import sys
from pathlib import Path
from typing import Any, Dict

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
    if args.png or args.all:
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

    svg_out = args.svg or (base_dir / f"{stem}.svg")
    html_out = args.html or ((base_dir / f"{stem}.html") if args.all else None)
    png_out = args.png or ((base_dir / f"{stem}.png") if args.all else None)
    pdf_out = args.pdf or ((base_dir / f"{stem}.pdf") if args.all else None)

    svg_text, resolved_style, diagnostics = compile_route_map_with_diagnostics(spec)
    svg_out.parent.mkdir(parents=True, exist_ok=True)
    svg_out.write_text(svg_text, encoding="utf-8")
    print(
        f"Rendered SVG  -> {svg_out} "
        f"(preset='{resolved_style['preset']}', layout='{resolved_style['layout_type']}')"
    )
    if args.check_overlaps:
        if diagnostics:
            for diag in diagnostics:
                print(f"OVERLAP: {diag}")
        else:
            print("OVERLAP CHECK: 0 label overlaps detected.")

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
