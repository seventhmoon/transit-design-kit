#!/usr/bin/env python3
"""Deterministic schema and chronological validator for `.timetable.json` specifications."""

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
from lib.svg_primitives import _UNSAFE_CSS_CHARS_RE, contrast_ratio, parse_time_to_minutes  # noqa: E402

HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def _check_color(val: Any, ctx: str, errors: List[str]) -> None:
    if val is not None and (not isinstance(val, str) or not HEX_COLOR_RE.match(val.strip())):
        errors.append(f"{ctx}: invalid hex color '{val}' (expected #RGB or #RRGGBB)")


def _validate_panel_hours(
    hours: Any,
    train_types: Dict[str, Any],
    destinations: Dict[str, Any],
    ctx: str,
    errors: List[str],
    warnings: List[str],
) -> None:
    if not isinstance(hours, list) or len(hours) == 0:
        errors.append(f"{ctx}: `hours` must be a non-empty array of hour rows.")
        return

    seen_hours: Set[int] = set()
    for hi, hrow in enumerate(hours):
        hctx = f"{ctx}.hours[{hi}]"
        if not isinstance(hrow, dict) or "hour" not in hrow:
            errors.append(f"{hctx}: missing integer `hour` field.")
            continue
        hr = hrow["hour"]
        if not isinstance(hr, int) or hr < 0 or hr > 27:
            errors.append(f"{hctx}: `hour` '{hr}' must be an integer 0..27.")
            continue
        if hr in seen_hours:
            warnings.append(f"{hctx}: duplicate hour row '{hr}'.")
        seen_hours.add(hr)

        deps = hrow.get("departures") or []
        if not isinstance(deps, list):
            errors.append(f"{hctx}: `departures` must be a list.")
            continue

        prev_min = -1
        for di, dep in enumerate(deps):
            dctx = f"{hctx}.departures[{di}]"
            if isinstance(dep, int):
                if dep < 0 or dep > 59:
                    errors.append(f"{dctx}: minute {dep} out of range 0..59.")
                if dep < prev_min:
                    warnings.append(f"{dctx}: minute {dep:02d} is out of chronological order after {prev_min:02d}.")
                prev_min = dep
            elif isinstance(dep, str):
                if dep.strip() not in ("—", "-", "pass") and dep.strip().isdigit():
                    mv = int(dep.strip())
                    if mv < 0 or mv > 59:
                        errors.append(f"{dctx}: minute '{dep}' out of range 0..59.")
            elif isinstance(dep, dict):
                is_pass = bool(dep.get("pass")) or str(dep.get("minute", "")).strip() in ("—", "-")
                if not is_pass:
                    mv = dep.get("minute")
                    if mv is None:
                        errors.append(f"{dctx}: departure object requires `minute` (0..59) or `pass: true`.")
                    else:
                        try:
                            m_int = int(mv)
                            if m_int < 0 or m_int > 59:
                                errors.append(f"{dctx}: minute {m_int} out of range 0..59.")
                            if m_int < prev_min:
                                warnings.append(
                                    f"{dctx}: minute {m_int:02d} is out of chronological order after {prev_min:02d}."
                                )
                            prev_min = m_int
                        except (TypeError, ValueError):
                            errors.append(f"{dctx}: invalid `minute` value '{mv}'.")
                tt = dep.get("type")
                if tt and train_types and tt not in train_types:
                    warnings.append(f"{dctx}: unknown train `type` '{tt}' (not declared in `train_types`).")
                dst = dep.get("dest")
                if dst and destinations and dst not in destinations:
                    # Allow raw single-kanji symbols even if not in destinations dict, just warn softly
                    pass
                _check_color(dep.get("color"), f"{dctx}.color", errors)
                _check_color(dep.get("mark_color"), f"{dctx}.mark_color", errors)
                _check_color(dep.get("prefix_color"), f"{dctx}.prefix_color", errors)
            else:
                errors.append(f"{dctx}: invalid departure entry '{dep}'.")


def validate_timetable_dict(spec: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    """Validate a `.timetable.json` dict. Returns (errors, warnings)."""
    errors: List[str] = []
    warnings: List[str] = []

    if not isinstance(spec, dict):
        return (["Root of specification must be a JSON object."], [])

    style_in = spec.get("style") or {}
    preset = style_in.get("preset")
    if preset and preset not in PRESETS:
        warnings.append(
            f"style.preset '{preset}' is not a built-in preset ({', '.join(sorted(PRESETS))}); falling back to 'jr_east'."
        )
    for ck in (
        "background",
        "header_bg",
        "header_text",
        "accent_color",
        "weekday_tab_bg",
        "weekday_tab_text",
        "holiday_tab_bg",
        "holiday_tab_text",
        "row_even_bg",
        "row_odd_bg",
        "hour_bg",
        "hour_holiday_bg",
        "hour_text",
        "grid_border",
        "dia_grid_major",
        "dia_grid_minor",
        "dia_grid_hour",
        "text_primary",
        "text_secondary",
    ):
        cval = style_in.get(ck)
        if cval not in (None, "transparent", "none"):
            _check_color(cval, f"style.{ck}", errors)

    for fk in ("font_family", "time_font_family"):
        fval = style_in.get(fk)
        if fval is not None and (not isinstance(fval, str) or _UNSAFE_CSS_CHARS_RE.search(fval)):
            errors.append(f"style.{fk}: contains unsafe CSS characters.")

    meta_in = spec.get("meta") or {}
    if isinstance(meta_in, dict):
        _check_color(meta_in.get("badge_color"), "meta.badge_color", errors)

    layout_in = spec.get("layout") or {}
    for nk in ("cell_width", "row_height", "train_col_width", "station_row_height", "px_per_minute", "px_per_km", "min_station_gap"):
        nval = layout_in.get(nk)
        if nval is not None:
            if not isinstance(nval, (int, float)) or isinstance(nval, bool) or nval <= 0 or nval > 2000:
                errors.append(f"layout.{nk}: '{nval}' must be a positive number <= 2000.")
    ltype = layout_in.get("type")
    if ltype and ltype not in LAYOUT_TYPES:
        errors.append(f"layout.type '{ltype}' must be one of: {', '.join(sorted(LAYOUT_TYPES))}")

    resolved = resolve_style(spec)
    eff_layout = resolved["layout_type"]

    # Validate train_types
    train_types = spec.get("train_types") or {}
    if isinstance(train_types, dict):
        for tid, tcfg in train_types.items():
            if isinstance(tcfg, dict):
                _check_color(tcfg.get("color"), f"train_types.{tid}.color", errors)
    else:
        errors.append("`train_types` must be an object mapping type_id -> definition.")
        train_types = {}

    destinations = spec.get("destinations") or {}
    if not isinstance(destinations, dict):
        errors.append("`destinations` must be an object mapping code -> destination name.")
        destinations = {}

    if eff_layout == "station_matrix":
        panels = spec.get("panels")
        if panels is not None:
            if not isinstance(panels, list) or len(panels) == 0:
                errors.append("`panels` must be a non-empty array of timetable panel objects.")
            else:
                for pi, pnl in enumerate(panels):
                    _validate_panel_hours(
                        pnl.get("hours"),
                        train_types,
                        destinations,
                        f"panels[{pi}]",
                        errors,
                        warnings,
                    )
        else:
            _validate_panel_hours(
                spec.get("hours"),
                train_types,
                destinations,
                "root",
                errors,
                warnings,
            )

    elif eff_layout in ("line_jikokuhyo", "train_diagram"):
        stations = spec.get("stations")
        if not isinstance(stations, list) or len(stations) < 2:
            errors.append(f"Layout '{eff_layout}' requires `stations` array with at least 2 stations.")
            return (errors, warnings)

        station_ids: Set[str] = set()
        for si, st in enumerate(stations):
            if not isinstance(st, dict) or not st.get("id"):
                errors.append(f"stations[{si}] requires a string `id`.")
                continue
            sid = str(st["id"])
            if sid in station_ids:
                errors.append(f"Duplicate station id '{sid}'.")
            station_ids.add(sid)

        trains = spec.get("trains")
        if not isinstance(trains, list) or len(trains) == 0:
            errors.append(f"Layout '{eff_layout}' requires a non-empty `trains` array.")
            return (errors, warnings)

        for ti, tr in enumerate(trains):
            tctx = f"trains[{ti}] ({tr.get('number') or tr.get('id') or ti})"
            _check_color(tr.get("color"), f"{tctx}.color", errors)
            tt = tr.get("type")
            if tt and train_types and tt not in train_types:
                warnings.append(f"{tctx}: unknown train `type` '{tt}'.")
            times = tr.get("times") or tr.get("stops")
            if not isinstance(times, dict) or not times:
                errors.append(f"{tctx}: requires non-empty `times` object mapping station_id -> time.")
                continue
            valid_time_count = 0
            for sid, tval in times.items():
                if sid not in station_ids:
                    errors.append(f"{tctx}.times references unknown station id '{sid}'.")
                    continue
                if isinstance(tval, dict):
                    for k in ("arr", "dep"):
                        if tval.get(k) and parse_time_to_minutes(str(tval[k])) is not None:
                            valid_time_count += 1
                elif isinstance(tval, str):
                    if parse_time_to_minutes(tval) is not None:
                        valid_time_count += 1
            if eff_layout == "train_diagram" and valid_time_count < 2:
                warnings.append(f"{tctx}: fewer than 2 numeric HH:MM timestamps to plot on `train_diagram`.")

    elif eff_layout == "abfahrtsplan":
        deps = spec.get("departures")
        if not isinstance(deps, list) or len(deps) == 0:
            errors.append("Layout 'abfahrtsplan' requires a non-empty `departures` array.")
        else:
            for di, d in enumerate(deps):
                if not isinstance(d, dict) or not d.get("time") or not d.get("destination"):
                    errors.append(f"departures[{di}]: requires `time` and `destination`.")
                else:
                    _check_color(d.get("color"), f"departures[{di}].color", errors)

    elif eff_layout == "headway_card":
        bands = spec.get("headway_bands")
        fl = spec.get("first_last")
        if not bands and not fl:
            errors.append("Layout 'headway_card' requires `headway_bands` and/or `first_last`.")

    elif eff_layout == "netzgrafik":
        hubs = spec.get("hubs")
        routes = spec.get("routes")
        if not isinstance(hubs, list) or len(hubs) < 2:
            errors.append("Layout 'netzgrafik' requires `hubs` array with at least 2 hubs.")
        if not isinstance(routes, list) or len(routes) == 0:
            errors.append("Layout 'netzgrafik' requires a non-empty `routes` array.")
        else:
            hub_ids = {str(h.get("id")) for h in (hubs or []) if isinstance(h, dict) and h.get("id")}
            for ri, rt in enumerate(routes):
                _check_color(rt.get("color"), f"routes[{ri}].color", errors)
                for end_k in ("from", "to"):
                    if str(rt.get(end_k, "")) not in hub_ids:
                        errors.append(f"routes[{ri}].{end_k} references unknown hub id '{rt.get(end_k)}'.")

    elif eff_layout == "last_train_tree":
        branches = spec.get("branches")
        if not isinstance(branches, list) or len(branches) == 0:
            errors.append("Layout 'last_train_tree' requires a non-empty `branches` array.")
        else:
            for bi, br in enumerate(branches):
                _check_color(br.get("color"), f"branches[{bi}].color", errors)
                if not (br.get("stops") or br.get("stations")):
                    errors.append(f"branches[{bi}]: requires non-empty `stops` array.")

    elif eff_layout == "clockface_spine":
        if not spec.get("schedules") and not spec.get("blocks"):
            errors.append("Layout 'clockface_spine' requires `schedules` (or `blocks`).")
        if not spec.get("spine"):
            errors.append("Layout 'clockface_spine' requires a `spine` journey-time object.")

    elif eff_layout == "departure_board":
        rows = spec.get("departures")
        if not isinstance(rows, list) or len(rows) == 0:
            errors.append("Layout 'departure_board' requires a non-empty `departures` array.")
        else:
            for ri, r in enumerate(rows):
                _check_color(r.get("color"), f"departures[{ri}].color", errors)

    return (errors, warnings)


def audit_contrast_warnings(spec: Dict[str, Any]) -> List[str]:
    """Check resolved foreground/background pairs against WCAG AA (>= 4.5:1 normal, >= 3.0:1 secondary)."""
    a11y_warnings: List[str] = []
    style = resolve_style(spec)
    pairs = [
        ("header_text", "header_bg", 4.5),
        ("text_primary", "background", 4.5),
        ("text_secondary", "background", 3.0),
    ]
    for fg_k, bg_k, threshold in pairs:
        fg = style.get(fg_k)
        bg = style.get(bg_k)
        if isinstance(fg, str) and isinstance(bg, str) and fg.startswith("#") and bg.startswith("#"):
            ratio = contrast_ratio(fg, bg)
            if ratio < threshold:
                a11y_warnings.append(
                    f"a11y: low contrast {ratio:.2f}:1 (< {threshold}:1) between style.{fg_k} ({fg}) and style.{bg_k} ({bg})."
                )
    return a11y_warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a .timetable.json specification.")
    parser.add_argument("spec", type=Path, help="Path to .timetable.json file")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    parser.add_argument("--a11y", action="store_true", help="Run WCAG AA color contrast audit on resolved style")
    args = parser.parse_args()

    if not args.spec.exists():
        print(f"ERROR: File not found: {args.spec}", file=sys.stderr)
        return 1

    try:
        data = json.loads(args.spec.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"ERROR: Invalid JSON in {args.spec}: {exc}", file=sys.stderr)
        return 1

    errors, warnings = validate_timetable_dict(data)
    if args.a11y:
        warnings.extend(audit_contrast_warnings(data))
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
        f"(preset='{resolved['preset']}', layout='{resolved['layout_type']}', warnings={len(warnings)})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
