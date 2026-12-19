#!/usr/bin/env python3
"""Deterministic schema and topology validator for `.route-map.json` specifications."""

from __future__ import annotations
import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from lib.presets import LAYOUT_TYPES, PRESETS, resolve_style  # noqa: E402
from lib.svg_primitives import FONT_UNSAFE_RE  # noqa: E402

HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

STYLE_COLOR_FIELDS = (
    "background",
    "card_bg",
    "header_bg",
    "header_text",
    "text_primary",
    "text_secondary",
    "muted_color",
    "accent_color",
    "line_color",
    "medallion_ring_color",
    "brand_primary",
    "brand_secondary",
    "express_badge_fill",
    "origin_color",
    "water_color",
    "land_color",
    "park_color",
    "road_color",
    "context_rail_color",
    "context_track_color",
    "zone_fill",
    "zone_stroke",
    "hub_fill",
    "hub_text",
    "pillar_stroke",
    "pillar_muted_stroke",
    "transfer_line_color",
)


def _check_color(val: Any, ctx: str, errors: List[str]) -> None:
    if val is not None and (not isinstance(val, str) or not HEX_COLOR_RE.match(val.strip())):
        errors.append(f"{ctx}: invalid hex color '{val}' (expected #RGB or #RRGGBB)")


def _check_finite_number(
    val: Any,
    ctx: str,
    errors: List[str],
    min_val: float | None = None,
    max_val: float | None = None,
) -> bool:
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
        errors.append(f"{ctx}: expected a finite number, got '{val}'")
        return False
    f = float(val)
    if min_val is not None and f < min_val:
        errors.append(f"{ctx}: value {f} must be >= {min_val}")
        return False
    if max_val is not None and f > max_val:
        errors.append(f"{ctx}: value {f} must be <= {max_val}")
        return False
    return True


def validate_spec_dict(spec: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    """Validate a route-map dict. Returns (errors, warnings)."""
    errors: List[str] = []
    warnings: List[str] = []

    if not isinstance(spec, dict):
        return (["Root of specification must be a JSON object."], [])

    style_in = spec.get("style") or {}
    if not isinstance(style_in, dict):
        errors.append("`style` must be a JSON object.")
        style_in = {}
    preset = style_in.get("preset")
    if preset and preset not in PRESETS:
        warnings.append(
            f"style.preset '{preset}' is not a built-in preset ({', '.join(sorted(PRESETS))}); falling back to 'jr_west'."
        )
    for cfield in STYLE_COLOR_FIELDS:
        _check_color(style_in.get(cfield), f"style.{cfield}", errors)
    ff = style_in.get("font_family")
    if ff is not None and (not isinstance(ff, str) or FONT_UNSAFE_RE.search(ff) or "\n" in ff or "\r" in ff):
        errors.append("style.font_family contains unsafe CSS characters.")

    layout_in = spec.get("layout") or {}
    if not isinstance(layout_in, dict):
        errors.append("`layout` must be a JSON object.")
        layout_in = {}
    ltype = layout_in.get("type")
    if ltype and ltype not in LAYOUT_TYPES:
        errors.append(f"layout.type '{ltype}' must be one of: {', '.join(sorted(LAYOUT_TYPES))}")
    for dim_key, lo, hi in (
        ("grid_size", 8.0, 500.0),
        ("station_pitch", 8.0, 400.0),
        ("band_pitch", 4.0, 200.0),
        ("bar_pitch", 4.0, 200.0),
        ("bar_height", 2.0, 120.0),
        ("track_width", 1.0, 100.0),
        ("track_spacing", 1.0, 150.0),
        ("corner_radius", 0.0, 200.0),
        ("width", 200.0, 12000.0),
        ("height", 160.0, 12000.0),
        ("map_height", 160.0, 12000.0),
    ):
        for src_name, src_d in (("style", style_in), ("layout", layout_in)):
            if src_d.get(dim_key) is not None:
                _check_finite_number(src_d[dim_key], f"{src_name}.{dim_key}", errors, lo, hi)

    resolved = resolve_style(spec)
    eff_layout = resolved["layout_type"]

    stations = spec.get("stations")
    if not isinstance(stations, list) or len(stations) == 0:
        errors.append("`stations` must be a non-empty array of station objects.")
        return (errors, warnings)

    station_ids: Set[str] = set()
    station_xy_map: Dict[str, Tuple[float, float]] = {}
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
        _check_color(st.get("badge_fill"), f"station '{sid}' badge_fill", errors)
        for ci, cobj in enumerate(st.get("codes") or []):
            if isinstance(cobj, dict):
                _check_color(cobj.get("color"), f"station '{sid}'.codes[{ci}].color", errors)
        for ti, tobj in enumerate(st.get("transfers") or []):
            if isinstance(tobj, dict):
                _check_color(tobj.get("color"), f"station '{sid}'.transfers[{ti}].color", errors)

        has_xy = ("x" in st and "y" in st)
        has_ll = ("lat" in st and "lon" in st)
        if has_xy:
            xy_ok = _check_finite_number(st["x"], f"station '{sid}'.x", errors) and _check_finite_number(
                st["y"], f"station '{sid}'.y", errors
            )
            if xy_ok:
                station_xy_map[sid] = (float(st["x"]), float(st["y"]))
        else:
            xy_ok = False
        if has_ll:
            _check_finite_number(st["lat"], f"station '{sid}'.lat", errors, -90.0, 90.0)
            _check_finite_number(st["lon"], f"station '{sid}'.lon", errors, -180.0, 180.0)

        if eff_layout in ("octilinear_network", "frequency_network"):
            if not (has_xy or has_ll):
                errors.append(f"Station '{sid}' requires `x` and `y` coordinates for layout '{eff_layout}'.")
            elif has_xy and xy_ok:
                key = (round(float(st["x"]), 3), round(float(st["y"]), 3))
                if key in coord_seen:
                    warnings.append(
                        f"Stations '{coord_seen[key]}' and '{sid}' share identical coordinates {key} "
                        "(use `transfer_clusters` or distinct offsets if unintended)."
                    )
                coord_seen[key] = sid
        elif eff_layout in ("geographic_overlay", "urban_corridor"):
            if not (has_ll or has_xy):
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

        # Check explicit waypoints on octilinear/frequency networks for non-0/45/90-degree slants
        if eff_layout in ("octilinear_network", "frequency_network"):
            wp_sources = [ln.get("waypoints") or {}] + [(sg.get("waypoints") or {}) for sg in (segs or [])]
            for wp_dict in wp_sources:
                if not isinstance(wp_dict, dict):
                    continue
                for wp_key, mids in wp_dict.items():
                    if "->" not in str(wp_key) or not isinstance(mids, list):
                        continue
                    u_k, v_k = str(wp_key).split("->", 1)
                    if u_k in station_xy_map and v_k in station_xy_map:
                        pts_chk = [station_xy_map[u_k]]
                        for mp in mids:
                            if isinstance(mp, (list, tuple)) and len(mp) >= 2:
                                pts_chk.append((float(mp[0]), float(mp[1])))
                        pts_chk.append(station_xy_map[v_k])
                        for pi in range(len(pts_chk) - 1):
                            dx = pts_chk[pi + 1][0] - pts_chk[pi][0]
                            dy = pts_chk[pi + 1][1] - pts_chk[pi][1]
                            if math.hypot(dx, dy) < 1e-3:
                                continue
                            rem = abs(math.degrees(math.atan2(dy, dx))) % 45.0
                            dev = min(rem, 45.0 - rem)
                            if dev > 1.5:
                                warnings.append(
                                    f"{lctx} waypoint '{wp_key}' sub-segment {pi} deviates by {dev:.1f} deg from 0/45/90 octilinear axes."
                                )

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

    # Check transfer clusters & auxiliary colored layers
    for ci, cl in enumerate(spec.get("transfer_clusters") or []):
        for sid in cl.get("stations") or []:
            if str(sid) not in station_ids:
                errors.append(f"transfer_clusters[{ci}] references unknown station id '{sid}'.")

    for group_key in ("context_lines", "companion_lines", "service_cards", "water_bodies", "zones"):
        for gi, gitem in enumerate(spec.get(group_key) or []):
            if isinstance(gitem, dict):
                _check_color(gitem.get("color"), f"{group_key}[{gi}].color", errors)
                _check_color(gitem.get("fill"), f"{group_key}[{gi}].fill", errors)
                _check_color(gitem.get("stroke"), f"{group_key}[{gi}].stroke", errors)

    return (errors, warnings)


def _srgb_luminance(hex_color: str) -> float:
    c = hex_color.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6:
        return 0.0
    vals = []
    for i in (0, 2, 4):
        v = int(c[i : i + 2], 16) / 255.0
        vals.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def _contrast_ratio(c1: str, c2: str) -> float:
    l1, l2 = _srgb_luminance(c1), _srgb_luminance(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def check_a11y_contrast(spec: Dict[str, Any]) -> List[str]:
    """Check WCAG AA contrast ratios for resolved text/background and line/service colors."""
    a11y_warnings: List[str] = []
    style = resolve_style(spec)
    bg = style.get("background", "#FFFFFF")
    fg = style.get("text_primary", "#111827")
    if HEX_COLOR_RE.match(bg) and HEX_COLOR_RE.match(fg):
        cr = _contrast_ratio(bg, fg)
        if cr < 4.5:
            a11y_warnings.append(f"A11Y: Low text contrast {cr:.2f}:1 between text_primary ({fg}) and background ({bg}) (WCAG AA >= 4.5:1).")
    for group in ("lines", "services"):
        for idx, item in enumerate(spec.get(group) or []):
            col = item.get("color")
            if isinstance(col, str) and HEX_COLOR_RE.match(col) and HEX_COLOR_RE.match(bg):
                cr = _contrast_ratio(col, bg)
                if cr < 2.2:
                    a11y_warnings.append(
                        f"A11Y: {group}[{idx}] ({item.get('name', item.get('id', ''))}) color {col} has low contrast ({cr:.2f}:1) against background {bg}."
                    )
    return a11y_warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a .route-map.json specification.")
    parser.add_argument("spec", type=Path, help="Path to .route-map.json file")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    parser.add_argument("--a11y", action="store_true", help="Also run WCAG AA color contrast checks")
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
    if args.a11y:
        warnings.extend(check_a11y_contrast(data))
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
