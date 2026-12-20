#!/usr/bin/env python3
"""Deterministic zero-dependency railway signage compiler (SVG, HTML, PNG, PDF)."""

from __future__ import annotations
import argparse
import copy
import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from lib.render_signage import LAYOUT_TYPES, PRESETS, render_signage, resolve_style  # noqa: E402
from lib.svg_core import build_interactive_html, export_pdf, export_png  # noqa: E402
from validate_signage import validate_signage_dict  # noqa: E402


def compile_signage(spec: Dict[str, Any]) -> Tuple[str, Dict[str, str]]:
    style = resolve_style(spec)
    canvas = render_signage(spec, style)
    return (canvas.render(), style)


def main() -> int:
    parser = argparse.ArgumentParser(description="Render a .signage.json spec to SVG, HTML, PNG, and/or PDF.")
    parser.add_argument("spec", type=Path)
    parser.add_argument("--svg", type=Path)
    parser.add_argument("--html", type=Path)
    parser.add_argument("--png", type=Path)
    parser.add_argument("--pdf", type=Path)
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--image-only", action="store_true")
    parser.add_argument("--preset", choices=sorted(PRESETS.keys()))
    parser.add_argument("--layout", choices=sorted(LAYOUT_TYPES))
    parser.add_argument("--scale", type=float, default=2.0)
    args = parser.parse_args()

    raw = json.loads(args.spec.read_text(encoding="utf-8"))
    spec = copy.deepcopy(raw)
    if args.preset:
        spec.setdefault("style", {})["preset"] = args.preset
    if args.layout:
        spec.setdefault("layout", {})["type"] = args.layout

    errs, warns = validate_signage_dict(spec)
    for w in warns:
        print(f"WARN:  {w}")
    if errs:
        for e in errs:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1

    stem = args.spec.name
    for suf in (".signage.json", ".json"):
        if stem.endswith(suf):
            stem = stem[: -len(suf)]
            break
    base_dir = args.spec.parent
    svg_text, style = compile_signage(spec)

    if args.image_only:
        png_out = args.png or (base_dir / f"{stem}.png")
        with tempfile.TemporaryDirectory(prefix="rail_signage_") as td:
            tmp_svg = Path(td) / f"{stem}.svg"
            tmp_svg.write_text(svg_text, encoding="utf-8")
            backend = export_png(tmp_svg, png_out, scale=args.scale)
        print(f"Exported PNG -> {png_out} ({args.scale}x via {backend})")
        return 0

    svg_out = args.svg or (base_dir / f"{stem}.svg")
    svg_out.parent.mkdir(parents=True, exist_ok=True)
    svg_out.write_text(svg_text, encoding="utf-8")
    print(f"Rendered SVG -> {svg_out} (preset='{style['preset']}', layout='{style['layout_type']}')")

    html_out = args.html or ((base_dir / f"{stem}.html") if args.all else None)
    if html_out:
        title = (spec.get("meta") or {}).get("title") or (spec.get("station") or {}).get("name") or "Rail Signage"
        html_out.write_text(build_interactive_html(svg_text, title=str(title)), encoding="utf-8")
        print(f"Rendered HTML -> {html_out}")

    pdf_out = args.pdf or ((base_dir / f"{stem}.pdf") if args.all else None)
    if pdf_out:
        print(f"Exported PDF -> {pdf_out} (via {export_pdf(svg_out, pdf_out)})")

    png_out = args.png or ((base_dir / f"{stem}.png") if args.all else None)
    if png_out:
        print(f"Exported PNG -> {png_out} ({args.scale}x via {export_png(svg_out, png_out, scale=args.scale)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
