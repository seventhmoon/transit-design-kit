#!/usr/bin/env python3
"""Deterministic schema and topology validator for `.route-map.json` specifications."""

from __future__ import annotations
import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from lib.presets import LAYOUT_TYPES, PRESETS, resolve_style  # noqa: E402

HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def _check_color(val: Any, ctx: str, errors: List[str]) -> None:
    if val is not None and (not isinstance(val, str) or not HEX_COLOR_RE.match(val.strip())):
        errors.append(f"{ctx}: invalid hex color '{val}' (expected #RGB or #RRGGBB)")


def validate_spec_dict(spec: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    """Validate a route-map dict. Returns (errors, warnings)."""
    errors: List[str] = []
    warnings: List[str] = []

    if not isinstance(spec, dict):
        return (["Root of specification must be a JSON object."], [])

    style_in = spec.get("style") or {}
    preset = style_in.get("preset")
    if preset and preset not in PRESETS:
        warnings.append(
            f"style.preset '{preset}' is not a built-in preset ({', '.join(sorted(PRESETS))}); falling back to 'jr_west'."
        )

    layout_in = spec.get("layout") or {}
    ltype = layout_in.get("type")
    if ltype and ltype not in LAYOUT_TYPES:
        errors.append(f"layout.type '{ltype}' must be one of: {', '.join(sorted(LAYOUT_TYPES))}")

    resolved = resolve_style(spec)
    eff_layout = resolved["layout_type"]

    stations = spec.get("stations")
    if not isinstance(stations, list) or len(stations) == 0:
        errors.append("`stations` must be a non-empty array of station objects.")
        return (errors, warnings)

    station_ids: Set[str] = set()
    coord_seen: Dict[Tuple[float, float], str] = {}

    for idx, st in enumerate(stations):
        ctx = f"stations[{idx}]"
        if not isinstance(st, dict):
            errors.append(f"{ctx} must be an object.")
            continue
        sid = st.get("id")
        if not sid or not isinstance(sid, str):
            errors.append(f"{ctx} is missing a string `id`.")
            continue
        if sid in station_ids:
            errors.append(f"Duplicate station id '{sid}' in `stations`.")
        station_ids.add(sid)

        if not st.get("name"):
            warnings.append(f"Station '{sid}' has no `name`; id will be displayed.")
        _check_color(st.get("badge_color"), f"station '{sid}' badge_color", errors)

        if eff_layout in ("octilinear_network", "frequency_network"):
            has_xy = ("x" in st and "y" in st)
            has_ll = ("lat" in st and "lon" in st)
            if not (has_xy or has_ll):
                errors.append(f"Station '{sid}' requires `x` and `y` coordinates for layout '{eff_layout}'.")
            elif has_xy:
                key = (round(float(st["x"]), 3), round(float(st["y"]), 3))
                if key in coord_seen:
                    warnings.append(
                        f"Stations '{coord_seen[key]}' and '{sid}' share identical coordinates {key} "
                        "(use `transfer_clusters` or distinct offsets if unintended)."
                    )
                coord_seen[key] = sid
        elif eff_layout in ("geographic_overlay", "urban_corridor"):
            if not (("lat" in st and "lon" in st) or ("x" in st and "y" in st)):
                errors.append(f"Station '{sid}' requires `lat`/`lon` (or `x`/`y`) for '{eff_layout}'.")

    # Register branch stations
    for bi, br in enumerate(spec.get("branches") or []):
        bctx = f"branches[{bi}]"
        from_sid = br.get("from_station")
        if not from_sid or from_sid not in station_ids:
            errors.append(f"{bctx}: `from_station` '{from_sid}' does not match any trunk station id.")
        _check_color(br.get("color"), f"{bctx}.color", errors)
        for bsi, bs in enumerate(br.get("stations") or []):
            if isinstance(bs, dict):
                bsid = bs.get("id")
                if not bsid:
                    errors.append(f"{bctx}.stations[{bsi}] missing `id`.")
                else:
                    station_ids.add(bsid)
            elif isinstance(bs, str):
                if bs not in station_ids:
                    errors.append(f"{bctx}.stations[{bsi}] references unknown station id '{bs}'.")

    # Register corridor tail_branches stations (platform_guide)
    corridor = spec.get("corridor") or {}
    for bi, tb in enumerate(corridor.get("tail_branches") or []):
        tbctx = f"corridor.tail_branches[{bi}]"
        _check_color(tb.get("color"), f"{tbctx}.color", errors)
        for bsi, bs in enumerate(tb.get("stations") or []):
            if isinstance(bs, dict):
                bsid = bs.get("id")
                if not bsid:
                    errors.append(f"{tbctx}.stations[{bsi}] missing `id`.")
                else:
                    station_ids.add(bsid)
            elif isinstance(bs, str):
                if bs not in station_ids:
                    errors.append(f"{tbctx}.stations[{bsi}] references unknown station id '{bs}'.")

    # Check corridor station references
    for sec_name in ("top", "bottom"):
        for sid in corridor.get(sec_name) or []:
            if str(sid) not in station_ids:
                errors.append(f"corridor.{sec_name} references unknown station id '{sid}'.")
    split_cfg = corridor.get("split") or {}
    for arm in ("left", "right"):
        for sid in split_cfg.get(arm) or []:
            if str(sid) not in station_ids:
                errors.append(f"corridor.split.{arm} references unknown station id '{sid}'.")

    # Check services (corridor / strip / platform_guide layouts)
    services = spec.get("services") or []
    for si, sv in enumerate(services):
        sctx = f"services[{si}] ({sv.get('id', '')})"
        _check_color(sv.get("color"), f"{sctx}.color", errors)
        stops = sv.get("stops")
        if isinstance(stops, dict):
            stop_keys = list(stops.keys())
        elif isinstance(stops, list):
            stop_keys = [x["station"] if isinstance(x, dict) else str(x) for x in stops]
        else:
            stop_keys = []
        if not stop_keys:
            warnings.append(f"{sctx} defines no `stops`.")
        for sk in stop_keys:
            if sk not in station_ids:
                errors.append(f"{sctx} references unknown station id '{sk}' in `stops`.")

    # Check lines (network / LCD layouts)
    lines = spec.get("lines") or []
    if eff_layout in ("octilinear_network", "frequency_network", "geographic_overlay") and not lines:
        errors.append(f"Layout '{eff_layout}' requires at least one entry in `lines`.")

    for li, ln in enumerate(lines):
        lctx = f"lines[{li}] ({ln.get('id', '')})"
        _check_color(ln.get("color"), f"{lctx}.color", errors)
        segs = ln.get("segments")
        if segs:
            for sgi, seg in enumerate(segs):
                s_st = seg.get("stations") or []
                if len(s_st) < 2:
                    errors.append(f"{lctx}.segments[{sgi}] must list at least 2 station ids.")
                for sid in s_st:
                    if str(sid) not in station_ids:
                        errors.append(f"{lctx}.segments[{sgi}] references unknown station id '{sid}'.")
        else:
            l_st = ln.get("stations") or []
            if eff_layout != "in_car_lcd" and len(l_st) < 2:
                errors.append(f"{lctx} must list at least 2 station ids in `stations` (or provide `segments`).")
            for sid in l_st:
                if str(sid) not in station_ids:
                    errors.append(f"{lctx} references unknown station id '{sid}'.")

        # Validate optional 2D stopping-pattern arrays/dicts on network lines
        for field_n in ("stops", "conditional_stops", "pass_stations"):
            fval = ln.get(field_n)
            if isinstance(fval, dict):
                for sid in fval:
                    if str(sid) not in station_ids:
                        errors.append(f"{lctx}.{field_n} references unknown station id '{sid}'.")
            elif isinstance(fval, list):
                for sid in fval:
                    if str(sid) not in station_ids:
                        errors.append(f"{lctx}.{field_n} references unknown station id '{sid}'.")

    # Check transfer clusters
    for ci, cl in enumerate(spec.get("transfer_clusters") or []):
        for sid in cl.get("stations") or []:
            if str(sid) not in station_ids:
                errors.append(f"transfer_clusters[{ci}] references unknown station id '{sid}'.")

    return (errors, warnings)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a .route-map.json specification.")
    parser.add_argument("spec", type=Path, help="Path to .route-map.json file")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    args = parser.parse_args()

    if not args.spec.exists():
        print(f"ERROR: File not found: {args.spec}", file=sys.stderr)
        return 1

    try:
        data = json.loads(args.spec.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"ERROR: Invalid JSON in {args.spec}: {exc}", file=sys.stderr)
        return 1

    errors, warnings = validate_spec_dict(data)
    for w in warnings:
        print(f"WARN:  {w}")
    for e in errors:
        print(f"ERROR: {e}", file=sys.stderr)

    if errors or (args.strict and warnings):
        print(f"\nValidation FAILED ({len(errors)} error(s), {len(warnings)} warning(s)).", file=sys.stderr)
        return 1

    resolved = resolve_style(data)
    print(
        f"OK: {args.spec.name} is valid "
        f"(preset='{resolved['preset']}', layout='{resolved['layout_type']}', "
        f"stations={len(data.get('stations', []))}, warnings={len(warnings)})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
