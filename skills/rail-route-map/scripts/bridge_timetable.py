#!/usr/bin/env python3
"""Bidirectional spec bridge between `rail-timetable` (.timetable.json) and `rail-route-map` (.route-map.json).

1. `from-timetable`:
   Derives a stopping-pattern `.route-map.json` (`vertical_corridor`, `horizontal_strip`, or
   `platform_guide` with exact cumulative travel minutes) from a `line_jikokuhyo` or
   `train_diagram` `.timetable.json`.

2. `to-timetable`:
   Scaffolds a synchronized `.timetable.json` (`station_matrix` or `line_jikokuhyo`) from a
   `.route-map.json`, preserving exact station IDs, codes, official service hex colors,
   stopping patterns, and operator preset.
"""

from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def _parse_hhmm(val: Any) -> Optional[int]:
    """Parse '8:47', '09:05', or {'arr': '10:06', 'dep': '10:08'} into minutes since midnight."""
    if isinstance(val, dict):
        raw = val.get("dep") or val.get("arr")
    else:
        raw = val
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if ":" not in s:
        return None
    parts = s.split(":", 1)
    if not (parts[0].isdigit() and parts[1].isdigit()):
        return None
    return int(parts[0]) * 60 + int(parts[1])


def timetable_to_routemap(
    tt: Dict[str, Any],
    layout_type: str = "vertical_corridor",
    preset: Optional[str] = None,
    origin_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Convert a line_jikokuhyo / train_diagram .timetable.json into a .route-map.json."""
    meta_tt = tt.get("meta") or {}
    tt_stations: List[Dict[str, Any]] = tt.get("stations") or []
    trains: List[Dict[str, Any]] = tt.get("trains") or []
    train_types: Dict[str, Dict[str, Any]] = tt.get("train_types") or {}

    if not tt_stations:
        raise ValueError("Input .timetable.json has no top-level `stations` array (use a line_jikokuhyo or train_diagram spec).")

    station_order = [str(s["id"]) for s in tt_stations]
    station_idx = {sid: i for i, sid in enumerate(station_order)}
    eff_origin = origin_id if (origin_id and origin_id in station_idx) else station_order[0]

    # Group trains by train_type and compute per-station call counts & travel minutes from origin
    trains_by_type: Dict[str, List[Dict[str, Any]]] = {}
    for tr in trains:
        tkey = str(tr.get("type", "local"))
        trains_by_type.setdefault(tkey, []).append(tr)

    travel_mins_samples: Dict[str, List[int]] = {sid: [] for sid in station_order}
    for tr in trains:
        times = tr.get("times") or {}
        t0 = _parse_hhmm(times.get(eff_origin))
        if t0 is None:
            continue
        for sid in station_order:
            t_cur = _parse_hhmm(times.get(sid))
            if t_cur is not None:
                diff = t_cur - t0
                if diff < -720:
                    diff += 1440
                if diff >= 0:
                    travel_mins_samples[sid].append(diff)

    rm_stations: List[Dict[str, Any]] = []
    for s in tt_stations:
        sid = str(s["id"])
        st_out: Dict[str, Any] = {
            "id": sid,
            "name": s.get("name", sid),
        }
        if s.get("name_secondary"):
            st_out["name_secondary"] = s["name_secondary"]
        if s.get("code"):
            st_out["code"] = s["code"]
        if s.get("hub"):
            st_out["hub"] = True
        samples = travel_mins_samples.get(sid) or []
        if samples:
            st_out["minutes"] = int(round(min(samples)))
        rm_stations.append(st_out)

    services: List[Dict[str, Any]] = []
    # Order train types from most stops (Local) to fewest stops (Limited Express)
    type_keys = list(trains_by_type.keys())
    for tkey in type_keys:
        t_list = trains_by_type[tkey]
        t_meta = train_types.get(tkey) or {}
        stops_solid: List[str] = []
        stops_cond: List[str] = []

        for sid in station_order:
            # Count how many trains of this type operate across this station vs actually stop here
            serving_count = 0
            calling_count = 0
            for tr in t_list:
                times = tr.get("times") or {}
                called_indices = [station_idx[k] for k in times if k in station_idx and _parse_hhmm(times[k]) is not None]
                if not called_indices:
                    continue
                if min(called_indices) <= station_idx[sid] <= max(called_indices):
                    serving_count += 1
                    if sid in times and _parse_hhmm(times[sid]) is not None:
                        calling_count += 1
            if serving_count > 0 and calling_count > 0:
                if calling_count == serving_count:
                    stops_solid.append(sid)
                else:
                    stops_cond.append(sid)

        if not stops_solid and not stops_cond:
            continue
        svc: Dict[str, Any] = {
            "id": tkey,
            "name": t_meta.get("name", tkey.title()),
            "color": t_meta.get("color", "#2563EB"),
            "stops": stops_solid,
        }
        if t_meta.get("short"):
            svc["sublabel"] = t_meta["short"]
        if stops_cond:
            svc["conditional_stops"] = stops_cond
        services.append(svc)

    # Sort services: Local (most stops) first for vertical_corridor/horizontal_strip clarity
    services.sort(key=lambda sv: -(len(sv.get("stops", [])) + len(sv.get("conditional_stops", []))))

    eff_preset = preset or (
        "jr_east_platform"
        if layout_type == "platform_guide"
        else ("hankyu" if layout_type == "horizontal_strip" else "nankai")
    )

    rm_meta: Dict[str, Any] = {
        "title": meta_tt.get("title") or meta_tt.get("line") or "Derived Stopping Pattern Map",
        "subtitle": meta_tt.get("subtitle") or "Stopping pattern & travel times derived from timetable",
    }
    if meta_tt.get("effective_date"):
        rm_meta["effective_date"] = meta_tt["effective_date"]
    if any(sv.get("conditional_stops") for sv in services):
        rm_meta["conditional_note"] = "○ = Selected trains only (derived from timetable)"

    out: Dict[str, Any] = {
        "meta": rm_meta,
        "style": {"preset": eff_preset},
        "layout": {"type": layout_type},
        "stations": rm_stations,
        "services": services,
    }
    if layout_type == "platform_guide":
        out["meta"]["origin_station"] = eff_origin
    return out


def routemap_to_timetable(
    rm: Dict[str, Any],
    mode: str = "line_jikokuhyo",
    station_id: Optional[str] = None,
    preset: Optional[str] = None,
) -> Dict[str, Any]:
    """Scaffold a synchronized .timetable.json from a .route-map.json."""
    rm_meta = rm.get("meta") or {}
    rm_style = rm.get("style") or {}
    rm_stations: List[Dict[str, Any]] = rm.get("stations") or []
    rm_services: List[Dict[str, Any]] = rm.get("services") or []
    rm_lines: List[Dict[str, Any]] = rm.get("lines") or []

    if not rm_stations:
        raise ValueError("Input .route-map.json has no `stations`.")

    eff_preset = preset or rm_style.get("preset") or ("jtb_jikokuhyo" if mode == "line_jikokuhyo" else "jr_east")
    train_types: Dict[str, Dict[str, Any]] = {}

    source_tiers = rm_services if rm_services else rm_lines
    for idx, tier in enumerate(source_tiers):
        tid = str(tier.get("id", f"svc_{idx}"))
        train_types[tid] = {
            "name": tier.get("name", tid.title()),
            "short": tier.get("sublabel") or tier.get("symbol") or tier.get("name", tid)[:4],
            "color": tier.get("color", "#2563EB"),
            "box_style": "filled" if idx > 0 else "none",
        }
    if not train_types:
        train_types["local"] = {"name": "Local", "short": "普通", "color": "#1E293B", "box_style": "none"}

    if mode == "station_matrix":
        target_st = next((s for s in rm_stations if s["id"] == station_id), rm_stations[0])
        dest_st = rm_stations[-1] if target_st["id"] != rm_stations[-1]["id"] else rm_stations[0]
        t_keys = list(train_types.keys())
        hours_rows: List[Dict[str, Any]] = []
        for hr in (7, 8, 9, 10):
            deps = []
            for mi, m_val in enumerate((5, 20, 35, 50)):
                tk = t_keys[mi % len(t_keys)]
                deps.append({"minute": m_val, "type": tk})
            hours_rows.append({"hour": hr, "departures": deps})
        return {
            "meta": {
                "station": target_st.get("name", target_st["id"]),
                "station_secondary": target_st.get("name_secondary", ""),
                "station_code": target_st.get("code", ""),
                "line": rm_meta.get("title", "Transit Line"),
                "direction": f"For {dest_st.get('name', dest_st['id'])}",
                "operator": rm_meta.get("operator", ""),
                "effective_date": rm_meta.get("effective_date", "Draft scaffold from route map"),
            },
            "style": {"preset": eff_preset},
            "layout": {"type": "station_matrix"},
            "train_types": train_types,
            "panels": [{"id": "weekday", "day_type": "Weekdays", "is_holiday": False, "hours": hours_rows}],
        }

    # Default: line_jikokuhyo scaffold preserving exact stopping patterns from services/lines
    tt_stations: List[Dict[str, Any]] = []
    for idx, s in enumerate(rm_stations):
        entry: Dict[str, Any] = {
            "id": str(s["id"]),
            "name": s.get("name", s["id"]),
            "km": round(idx * 2.5, 1),
        }
        if s.get("name_secondary"):
            entry["name_secondary"] = s["name_secondary"]
        if s.get("hub") or s.get("interchange") or idx in (0, len(rm_stations) - 1):
            entry["hub"] = True
        tt_stations.append(entry)

    trains_out: List[Dict[str, Any]] = []
    for ti, tier in enumerate(source_tiers[:6]):
        tid = str(tier.get("id", f"svc_{ti}"))
        raw_stops = tier.get("stops") or tier.get("stations") or [s["id"] for s in rm_stations]
        if isinstance(raw_stops, dict):
            stop_set = {str(k) for k, v in raw_stops.items() if v != "pass"}
        else:
            stop_set = {str(x) for x in raw_stops}
        base_min = 8 * 60 + ti * 10
        times: Dict[str, str] = {}
        cur_min = base_min
        for s in rm_stations:
            sid = str(s["id"])
            if sid in stop_set:
                times[sid] = f"{cur_min // 60}:{cur_min % 60:02d}"
            cur_min += 3
        trains_out.append(
            {
                "id": f"T{ti + 1:02d}",
                "number": f"{100 + ti * 2}M",
                "type": tid,
                "name": tier.get("name", tid),
                "times": times,
            }
        )

    return {
        "meta": {
            "title": f"{rm_meta.get('title', 'Line')} — Timetable",
            "subtitle": "Synchronized Jikokuhyo scaffold generated from route map",
            "effective_date": rm_meta.get("effective_date", ""),
        },
        "style": {"preset": eff_preset},
        "layout": {"type": "line_jikokuhyo"},
        "train_types": train_types,
        "stations": tt_stations,
        "trains": trains_out,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Bridge .timetable.json (rail-timetable) and .route-map.json (rail-route-map)."
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_from = sub.add_parser("from-timetable", help="Derive a .route-map.json from a .timetable.json")
    p_from.add_argument("input", type=Path, help="Input .timetable.json")
    p_from.add_argument("-o", "--output", type=Path, required=True, help="Output .route-map.json")
    p_from.add_argument(
        "--layout",
        choices=["vertical_corridor", "horizontal_strip", "platform_guide"],
        default="vertical_corridor",
        help="Target route map layout (default: vertical_corridor)",
    )
    p_from.add_argument("--preset", type=str, help="Override route map style preset")
    p_from.add_argument("--origin", type=str, help="Origin station ID for travel-time calculation")

    p_to = sub.add_parser("to-timetable", help="Scaffold a .timetable.json from a .route-map.json")
    p_to.add_argument("input", type=Path, help="Input .route-map.json")
    p_to.add_argument("-o", "--output", type=Path, required=True, help="Output .timetable.json")
    p_to.add_argument(
        "--mode",
        choices=["line_jikokuhyo", "station_matrix"],
        default="line_jikokuhyo",
        help="Target timetable layout (default: line_jikokuhyo)",
    )
    p_to.add_argument("--station", type=str, help="Station ID for station_matrix mode")
    p_to.add_argument("--preset", type=str, help="Override timetable style preset")

    args = parser.parse_args()
    if not args.input.exists():
        print(f"ERROR: Input file not found: {args.input}", file=sys.stderr)
        return 1

    raw = json.loads(args.input.read_text(encoding="utf-8"))
    try:
        if args.cmd == "from-timetable":
            out_spec = timetable_to_routemap(
                raw, layout_type=args.layout, preset=args.preset, origin_id=args.origin
            )
        else:
            out_spec = routemap_to_timetable(
                raw, mode=args.mode, station_id=args.station, preset=args.preset
            )
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(out_spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote bridged spec -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
