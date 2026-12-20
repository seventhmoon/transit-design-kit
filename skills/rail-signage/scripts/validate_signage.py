#!/usr/bin/env python3
"""Schema and color validator for `.signage.json` specifications."""

from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from lib.render_signage import LAYOUT_TYPES, PRESETS  # noqa: E402
from lib.svg_core import HEX_COLOR_RE  # noqa: E402


def validate_signage_dict(spec: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []
    if not isinstance(spec, dict):
        return (["Top-level JSON must be an object."], [])

    style = spec.get("style") or {}
    if style.get("preset") and style["preset"] not in PRESETS:
        warnings.append(f"Unknown preset '{style['preset']}' (falling back to 'jr_east').")
    for k in ("band_color", "line_color", "bg", "text"):
        val = style.get(k)
        if val is not None and (not isinstance(val, str) or not HEX_COLOR_RE.match(val.strip())):
            errors.append(f"style.{k} must be a valid #RGB or #RRGGBB hex color.")

    ltype = (spec.get("layout") or {}).get("type", "station_nameplate")
    if ltype not in LAYOUT_TYPES:
        errors.append(f"Unsupported layout.type '{ltype}'. Must be one of {LAYOUT_TYPES}.")

    if ltype == "station_nameplate":
        if not (isinstance(spec.get("station"), dict) and spec["station"].get("name")):
            errors.append("station_nameplate requires `station.name`.")
    elif ltype == "train_formation":
        if not spec.get("cars"):
            errors.append("train_formation requires a non-empty `cars` list.")
    elif ltype == "wayfinding_sign":
        if not spec.get("panels"):
            errors.append("wayfinding_sign requires a non-empty `panels` list.")

    return (errors, warnings)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a .signage.json specification.")
    parser.add_argument("spec", type=Path)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    data = json.loads(args.spec.read_text(encoding="utf-8"))
    errs, warns = validate_signage_dict(data)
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
