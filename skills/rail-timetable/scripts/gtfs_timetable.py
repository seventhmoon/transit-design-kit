#!/usr/bin/env python3
"""Zero-dependency GTFS (.zip or folder) timetable extractor for `rail-timetable`.

Security & performance hardened:
  - Enforces per-member uncompressed size limits (`--max-mb`, default 256 MB) against zip bombs
  - Streams `stop_times.txt` lazily without loading the entire agency schedule into RAM
  - Ignores `__MACOSX/` and `._*` AppleDouble entries
  - Sorts post-midnight railway hours (`0..3` / `24..27`) chronologically after `23`
"""

from __future__ import annotations
import argparse
import contextlib
import csv
import io
import json
import sys
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

DEFAULT_MAX_MEMBER_BYTES = 256 * 1024 * 1024  # 256 MB per CSV table


def _safe_int(val: Any, default: int = 0) -> int:
    try:
        return int(str(val).strip())
    except (TypeError, ValueError):
        return default


def _is_ignored_zip_member(name: str) -> bool:
    parts = Path(name).parts
    return any(p == "__MACOSX" or p.startswith("._") for p in parts)


@contextlib.contextmanager
def _stream_gtfs_table(
    src: Path,
    filename: str,
    max_bytes: int = DEFAULT_MAX_MEMBER_BYTES,
) -> Iterator[IterableRows]:
    if src.is_dir():
        f = src / filename
        if not f.is_file():
            yield iter(())
            return
        if f.stat().st_size > max_bytes:
            raise ValueError(f"GTFS table '{filename}' ({f.stat().st_size} bytes) exceeds limit ({max_bytes} bytes).")
        with f.open("r", encoding="utf-8-sig", errors="replace", newline="") as fp:
            yield csv.DictReader(fp)
        return

    with zipfile.ZipFile(src, "r") as zf:
        match_info: Optional[zipfile.ZipInfo] = None
        for info in zf.infolist():
            if info.is_dir() or _is_ignored_zip_member(info.filename):
                continue
            if Path(info.filename).name == filename:
                match_info = info
                break
        if match_info is None:
            yield iter(())
            return
        if match_info.file_size > max_bytes:
            raise ValueError(
                f"GTFS zip member '{match_info.filename}' ({match_info.file_size} bytes uncompressed) "
                f"exceeds safety limit ({max_bytes} bytes)."
            )
        with zf.open(match_info, "r") as raw_stream:
            text_stream = io.TextIOWrapper(raw_stream, encoding="utf-8-sig", errors="replace", newline="")
            yield csv.DictReader(text_stream)


IterableRows = Iterator[Dict[str, str]]


def _parse_gtfs_hhmm(raw: str) -> Optional[int]:
    """Parse GTFS HH:MM[:SS] into operational minutes (00:00..03:59 -> 24:00..27:59)."""
    parts = (raw or "").split(":")
    if len(parts) < 2 or not parts[0].strip().isdigit() or not parts[1].strip().isdigit():
        return None
    hr, mn = int(parts[0]), int(parts[1])
    if not (0 <= hr <= 29 and 0 <= mn <= 59):
        return None
    if hr < 4:
        hr += 24
    return hr * 60 + mn


def _fmt_hhmm(mins: int) -> str:
    hr = (mins // 60) % 24
    mn = mins % 60
    return f"{hr:02d}:{mn:02d}"


def _resolve_target_stop(
    stop_query: Optional[str],
    st_by_trip: Dict[str, List[Dict[str, str]]],
    stop_by_id: Dict[str, Dict[str, str]],
    referenced_stops: set[str],
    route_name: str,
) -> tuple[str, str]:
    if not stop_query:
        longest = max(st_by_trip.values(), key=len)
        target_stop_id = longest[0]["stop_id"]
    else:
        sq = stop_query.lower()
        cand = [
            sid
            for sid, s in stop_by_id.items()
            if sid in referenced_stops and sq in f"{s.get('stop_name', '')} {sid}".lower()
        ]
        if not cand:
            raise ValueError(f"No GTFS stop on '{route_name}' matched '{stop_query}'.")
        target_stop_id = cand[0]
    target_name = stop_by_id.get(target_stop_id, {}).get("stop_name", target_stop_id)
    return target_stop_id, target_name


def extract_gtfs_timetable(
    gtfs_path: Path,
    route_query: str,
    stop_query: Optional[str] = None,
    direction_id: Optional[str] = None,
    mode: str = "station_matrix",
    preset: str = "jr_east",
    max_trains: int = 24,
    max_member_bytes: int = DEFAULT_MAX_MEMBER_BYTES,
    window_start: Optional[str] = None,
) -> Dict[str, Any]:
    rq = route_query.lower()
    matched_routes: List[Dict[str, str]] = []
    with _stream_gtfs_table(gtfs_path, "routes.txt", max_member_bytes) as rows:
        for r in rows:
            hay = f"{r.get('route_short_name', '')} {r.get('route_long_name', '')} {r.get('route_id', '')}".lower()
            if rq in hay:
                matched_routes.append(r)

    if not matched_routes:
        raise ValueError(f"No GTFS routes matched '{route_query}'.")
    route_ids = {r["route_id"] for r in matched_routes if r.get("route_id")}
    r0 = matched_routes[0]
    route_name = r0.get("route_long_name") or r0.get("route_short_name") or r0["route_id"]
    r_col = r0.get("route_color", "").strip().lstrip("#")
    accent = f"#{r_col}" if (len(r_col) == 6 and all(c in "0123456789abcdefABCDEF" for c in r_col)) else "#008940"

    trip_by_id: Dict[str, Dict[str, str]] = {}
    with _stream_gtfs_table(gtfs_path, "trips.txt", max_member_bytes) as rows:
        for t in rows:
            if t.get("route_id") in route_ids and (
                direction_id is None or str(t.get("direction_id", "")) == str(direction_id)
            ):
                tid = t.get("trip_id", "")
                if tid:
                    trip_by_id[tid] = t
    if not trip_by_id:
        raise ValueError(f"No trips found for route '{route_name}'.")

    # Stream stop_times lazily — only keeping rows belonging to matched trips!
    st_by_trip: Dict[str, List[Dict[str, str]]] = defaultdict(list)
    referenced_stops = set()
    with _stream_gtfs_table(gtfs_path, "stop_times.txt", max_member_bytes) as rows:
        for row in rows:
            tid = row.get("trip_id", "")
            if tid in trip_by_id:
                st_by_trip[tid].append(row)
                if row.get("stop_id"):
                    referenced_stops.add(row["stop_id"])

    if not st_by_trip:
        raise ValueError(f"No stop_times found for route '{route_name}'.")

    for tid in st_by_trip:
        st_by_trip[tid].sort(key=lambda x: _safe_int(x.get("stop_sequence"), 0))

    stop_by_id: Dict[str, Dict[str, str]] = {}
    with _stream_gtfs_table(gtfs_path, "stops.txt", max_member_bytes) as rows:
        for s in rows:
            sid = s.get("stop_id", "")
            if sid and (sid in referenced_stops or stop_query):
                stop_by_id[sid] = s

    if mode == "station_matrix":
        target_stop_id, target_name = _resolve_target_stop(
            stop_query, st_by_trip, stop_by_id, referenced_stops, route_name
        )

        by_hour: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
        dest_codes: Dict[str, str] = {}
        for tid, seq in st_by_trip.items():
            if len(seq) < 2:
                continue
            last_stop = stop_by_id.get(seq[-1]["stop_id"], {}).get("stop_name", seq[-1]["stop_id"])
            for item in seq[:-1]:
                if item.get("stop_id") == target_stop_id:
                    dep_t = item.get("departure_time", "")
                    parts = dep_t.split(":")
                    if len(parts) >= 2 and parts[0].strip().isdigit() and parts[1].strip().isdigit():
                        hr, mn = int(parts[0]), int(parts[1])
                        if 0 <= hr <= 27 and 0 <= mn <= 59:
                            d_code = last_stop[:2]
                            dest_codes[d_code] = last_stop
                            by_hour[hr].append({"minute": mn, "type": "local", "dest": d_code})

        # Sort railway operational hours so 0..3 appear after 23
        sorted_hours = sorted(by_hour.keys(), key=lambda h: h + 24 if h < 4 else h)
        hours_out = [
            {"hour": hr, "departures": sorted(by_hour[hr], key=lambda d: d["minute"])}
            for hr in sorted_hours
        ]

        return {
            "meta": {
                "station": target_name,
                "line": route_name,
                "direction": "Outbound" if direction_id != "1" else "Inbound",
                "day_type": "Weekdays",
            },
            "style": {"preset": preset, "accent_color": accent},
            "layout": {"type": "station_matrix"},
            "train_types": {"local": {"name": "Local", "color": "#111827"}},
            "destinations": dest_codes,
            "hours": hours_out,
        }

    if mode == "headway_card":
        target_stop_id, target_name = _resolve_target_stop(
            stop_query, st_by_trip, stop_by_id, referenced_stops, route_name
        )
        all_deps: List[int] = []
        dest_times: Dict[str, List[int]] = defaultdict(list)
        for tid, seq in st_by_trip.items():
            if len(seq) < 2:
                continue
            last_stop = stop_by_id.get(seq[-1]["stop_id"], {}).get("stop_name", seq[-1]["stop_id"])
            for item in seq[:-1]:
                if item.get("stop_id") == target_stop_id:
                    m = _parse_gtfs_hhmm(item.get("departure_time") or item.get("arrival_time") or "")
                    if m is not None:
                        all_deps.append(m)
                        dest_times[last_stop].append(m)
        all_deps.sort()
        windows = [
            (5 * 60, 7 * 60, "Early", "#0284C7"),
            (7 * 60, 9 * 60 + 30, "AM Peak", "#DC2626"),
            (9 * 60 + 30, 17 * 60, "Daytime", "#007DC5"),
            (17 * 60, 20 * 60, "PM Peak", "#DC2626"),
            (20 * 60, 25 * 60, "Evening", "#475569"),
        ]
        intervals = []
        for w_start, w_end, period_lbl, col in windows:
            pts = [m for m in all_deps if w_start <= m < w_end]
            if len(pts) >= 2:
                gaps = sorted(pts[i + 1] - pts[i] for i in range(len(pts) - 1) if pts[i + 1] > pts[i])
                med = gaps[len(gaps) // 2] if gaps else 0
                if med > 0:
                    intervals.append(
                        {
                            "start": _fmt_hhmm(max(w_start, pts[0])),
                            "end": _fmt_hhmm(min(w_end, pts[-1] + med)),
                            "label": f"{med}m",
                            "period": period_lbl,
                            "color": col,
                        }
                    )
        if not intervals and all_deps:
            intervals.append(
                {
                    "start": _fmt_hhmm(all_deps[0]),
                    "end": _fmt_hhmm(min(25 * 60, all_deps[-1] + 15)),
                    "label": "Regular",
                    "period": "Service",
                    "color": accent,
                }
            )
        first_last = []
        for dname, times in sorted(dest_times.items(), key=lambda kv: -len(kv[1])):
            times.sort()
            first_last.append(
                {
                    "direction": f"{route_name} → {dname}",
                    "day_type": "Scheduled",
                    "first": _fmt_hhmm(times[0]),
                    "last": _fmt_hhmm(times[-1]),
                    "notes": f"{len(times)} departures",
                    "color": accent,
                }
            )
        return {
            "meta": {
                "title": f"{target_name} — {route_name}",
                "station": target_name,
                "line": route_name,
                "effective_date": "Extracted from GTFS",
            },
            "style": {"preset": preset if preset != "jr_east" else "tfl_metro_headway", "accent_color": accent},
            "layout": {"type": "headway_card"},
            "headway_bands": [{"day_type": "Scheduled Service", "subtitle": route_name, "intervals": intervals}],
            "first_last": first_last,
        }

    if mode in ("abfahrtsplan", "departure_board"):
        target_stop_id, target_name = _resolve_target_stop(
            stop_query, st_by_trip, stop_by_id, referenced_stops, route_name
        )
        win_min = _parse_gtfs_hhmm(window_start) if window_start else None
        raw_deps: List[tuple[int, Dict[str, Any]]] = []
        plat_code = stop_by_id.get(target_stop_id, {}).get("platform_code", "")
        for tid, seq in st_by_trip.items():
            if len(seq) < 2:
                continue
            t_obj = trip_by_id[tid]
            last_stop = stop_by_id.get(seq[-1]["stop_id"], {}).get("stop_name", seq[-1]["stop_id"])
            for idx_s, item in enumerate(seq[:-1]):
                if item.get("stop_id") == target_stop_id:
                    m = _parse_gtfs_hhmm(item.get("departure_time") or item.get("arrival_time") or "")
                    if m is None or (win_min is not None and m < win_min):
                        continue
                    via_stops = []
                    for nxt in seq[idx_s + 1 : idx_s + 5]:
                        n_name = stop_by_id.get(nxt["stop_id"], {}).get("stop_name", nxt["stop_id"])
                        nm = _parse_gtfs_hhmm(nxt.get("arrival_time") or nxt.get("departure_time") or "")
                        via_stops.append(f"{n_name} {_fmt_hhmm(nm)}" if nm is not None else n_name)
                    raw_deps.append(
                        (
                            m,
                            {
                                "time": _fmt_hhmm(m),
                                "type": "local",
                                "train": t_obj.get("trip_short_name") or route_name[:8],
                                "train_type": route_name[:12],
                                "destination": t_obj.get("trip_headsign") or last_stop,
                                "via": via_stops,
                                "platform": plat_code or "1",
                                "color": accent,
                            },
                        )
                    )
        raw_deps.sort(key=lambda x: x[0])
        cap = min(max(1, max_trains), 6 if mode == "departure_board" else max_trains)
        selected = [d for _, d in raw_deps[:cap]]
        if mode == "abfahrtsplan":
            return {
                "meta": {
                    "title": f"{target_name} — Abfahrt",
                    "station": target_name,
                    "poster_kind": "Abfahrt / Departures",
                    "subtitle": route_name,
                    "effective_date": "Extracted from GTFS",
                },
                "style": {"preset": preset if preset != "jr_east" else "db_abfahrt"},
                "layout": {"type": "abfahrtsplan"},
                "train_types": {"local": {"name": route_name, "short": route_name[:4].upper(), "color": accent}},
                "departures": selected,
            }
        # departure_board
        clock_str = window_start or (selected[0]["time"] if selected else "08:00")
        marquee = (
            f"▶ Next {selected[0]['time']} to {selected[0]['destination']} · Calling at: "
            + " · ".join(selected[0].get("via") or [])
            if selected
            else ""
        )
        return {
            "meta": {
                "title": f"{target_name} — {route_name}",
                "subtitle": "Live GTFS Departure Snapshot",
                "clock": clock_str,
            },
            "station": {"name": target_name, "line_color": accent},
            "style": {"preset": preset if preset != "jr_east" else "jr_led_board"},
            "layout": {"type": "departure_board"},
            "departures": [
                {
                    "train_type": d["train_type"],
                    "color": d["color"],
                    "time": d["time"],
                    "destination": d["destination"],
                    "platform": d["platform"],
                    "formation": " · ".join((d.get("via") or [])[:2]),
                    "status": "On Time",
                }
                for d in selected
            ],
            "stops_marquee": marquee,
        }

    # line_jikokuhyo or train_diagram
    longest_seq = max(st_by_trip.values(), key=len)
    ordered_stop_ids = [r["stop_id"] for r in longest_seq if r.get("stop_id")]
    ordered_set = set(ordered_stop_ids)
    stations_out = [
        {
            "id": sid,
            "name": stop_by_id.get(sid, {}).get("stop_name", sid),
            "km": round(idx * 1.8, 1),
        }
        for idx, sid in enumerate(ordered_stop_ids)
    ]

    def _first_minutes(seq: List[Dict[str, str]]) -> int:
        if not seq:
            return 999999
        raw = seq[0].get("departure_time") or seq[0].get("arrival_time") or "99:99"
        parts = raw.split(":")
        if len(parts) >= 2 and parts[0].strip().isdigit() and parts[1].strip().isdigit():
            h, m = int(parts[0]), int(parts[1])
            return (h + 24 if h < 4 else h) * 60 + m
        return 999999

    sorted_tids = sorted(st_by_trip.keys(), key=lambda tid: _first_minutes(st_by_trip[tid]))[: max(1, max_trains)]
    trains_out = []
    for idx, tid in enumerate(sorted_tids, 1):
        seq = st_by_trip[tid]
        t_obj = trip_by_id[tid]
        tmap = {}
        for item in seq:
            sid = item.get("stop_id", "")
            if sid in ordered_set:
                raw_t = item.get("departure_time") or item.get("arrival_time") or ""
                parts = raw_t.split(":")
                if len(parts) >= 2 and parts[0].strip().isdigit() and parts[1].strip().isdigit():
                    tmap[sid] = f"{int(parts[0])}:{int(parts[1]):02d}"
        if tmap:
            trains_out.append(
                {
                    "id": tid,
                    "number": t_obj.get("trip_short_name") or f"{idx:03d}M",
                    "name": t_obj.get("trip_headsign", ""),
                    "type": "local",
                    "times": tmap,
                }
            )

    return {
        "meta": {"title": f"{route_name} Timetable", "line": route_name, "day_type": "Weekdays"},
        "style": {"preset": preset, "accent_color": accent},
        "layout": {"type": mode},
        "train_types": {"local": {"name": "Local", "color": "#111827"}},
        "stations": stations_out,
        "trains": trains_out,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract a .timetable.json specification from a GTFS .zip or directory.")
    parser.add_argument("gtfs", type=Path, help="Path to GTFS .zip or unpacked folder")
    parser.add_argument("--route", required=True, help="Route short/long name or route_id substring")
    parser.add_argument("--stop", help="Stop name/id substring (for station_matrix mode)")
    parser.add_argument("--direction", help="Optional GTFS direction_id ('0' or '1')")
    parser.add_argument(
        "--mode",
        choices=["station_matrix", "line_jikokuhyo", "train_diagram", "headway_card", "abfahrtsplan", "departure_board"],
        default="station_matrix",
    )
    parser.add_argument("--window-start", help="Optional HH:MM start filter for abfahrtsplan / departure_board modes")
    parser.add_argument("--preset", default="jr_east")
    parser.add_argument("--max-mb", type=int, default=256, help="Max uncompressed size per GTFS CSV in MB (default: 256)")
    parser.add_argument("-o", "--output", type=Path, help="Output .timetable.json path (stdout if omitted)")
    args = parser.parse_args()

    if not args.gtfs.exists():
        print(f"ERROR: GTFS path not found: {args.gtfs}", file=sys.stderr)
        return 1

    try:
        spec = extract_gtfs_timetable(
            gtfs_path=args.gtfs,
            route_query=args.route,
            stop_query=args.stop,
            direction_id=args.direction,
            mode=args.mode,
            preset=args.preset,
            max_member_bytes=max(1, args.max_mb) * 1024 * 1024,
            window_start=args.window_start,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    out_txt = json.dumps(spec, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(out_txt, encoding="utf-8")
        print(f"Wrote {args.output}")
    else:
        sys.stdout.write(out_txt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
