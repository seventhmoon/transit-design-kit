#!/usr/bin/env python3
"""Schema, hex-color, and WCAG contrast validator for `.fare.json` specifications."""

from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from lib.render_fares import LAYOUT_TYPES, PRESETS, resolve_style  # noqa: E402
from lib.svg_core import HEX_COLOR_RE, contrast_ratio  # noqa: E402


def validate_fare_dict(spec: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []
    if not isinstance(spec, dict):
        return (["Top-level JSON must be an object."], [])

    meta = spec.get("meta")
    if not isinstance(meta, dict) or not meta.get("title"):
        errors.append("Missing required `meta.title`.")

    style = spec.get("style") or {}
    if style.get("preset") and style["preset"] not in PRESETS:
        warnings.append(f"Unknown preset '{style['preset']}' (falling back to 'jr_east').")
    for k in ("header_bg", "accent", "bg", "band_bg"):
        val = style.get(k)
        if val is not None and (not isinstance(val, str) or not HEX_COLOR_RE.match(val.strip())):
            errors.append(f"style.{k} must be a valid #RGB or #RRGGBB hex color.")

    ltype = (spec.get("layout") or {}).get("type", "ticket_machine_board")
    if ltype not in LAYOUT_TYPES:
        errors.append(f"Unsupported layout.type '{ltype}'. Must be one of {LAYOUT_TYPES}.")

    if ltype == "ticket_machine_board":
        corridors = spec.get("corridors") or []
        if not corridors:
            errors.append("ticket_machine_board requires at least one entry in `corridors`.")
        for ci, corr in enumerate(corridors):
            if corr.get("color") and not HEX_COLOR_RE.match(str(corr["color"]).strip()):
                errors.append(f"corridors[{ci}].color must be a valid hex color.")
            if not corr.get("stations"):
                errors.append(f"corridors[{ci}] must list at least one station.")
    elif ltype == "zone_matrix":
        if not (spec.get("columns") and spec.get("rows")):
            errors.append("zone_matrix requires non-empty `columns` and `rows`.")
    elif ltype == "distance_surcharge_table":
        if not spec.get("destinations"):
            errors.append("distance_surcharge_table requires non-empty `destinations`.")

    return (errors, warnings)


def check_a11y(spec: Dict[str, Any]) -> List[str]:
    style = resolve_style(spec)
    warns: List[str] = []
    cr = contrast_ratio(style["bg"], "#0F172A")
    if cr < 4.5:
        warns.append(f"A11Y: Low text contrast {cr:.2f}:1 against background {style['bg']}.")
    return warns


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a .fare.json specification.")
    parser.add_argument("spec", type=Path)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--a11y", action="store_true")
    args = parser.parse_args()
    data = json.loads(args.spec.read_text(encoding="utf-8"))
    errs, warns = validate_fare_dict(data)
    if args.a11y:
        warns.extend(check_a11y(data))
    for w in warns:
        print(f"WARN:  {w}")
    for e in errs:
        print(f"ERROR: {e}", file=sys.stderr)
    if errs or (args.strict and warns):
        return 1
    print(f"OK: {args.spec.name} is valid (warnings={len(warns)}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
