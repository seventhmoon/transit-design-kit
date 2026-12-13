#!/usr/bin/env python3
"""Zero-dependency GTFS (`*.zip` or directory) route, stop-sequence, and stopping-pattern extractor.

Reads standard GTFS files (`agency.txt`, `routes.txt`, `trips.txt`, `stop_times.txt`, `stops.txt`)
using only Python 3 stdlib (`zipfile`, `csv`) and summarizes:
  - Matching routes and official `route_color` / `route_short_name`
  - Distinct stopping patterns (stop sequences clustered by trip count, separating Local vs Express)
  - Ordered station lists with `stop_id`, `stop_code`, `stop_name`, `stop_lat`, `stop_lon`
  - Optional starter `.route-map.json` skeleton (`--emit-spec out.route-map.json`)
"""

from __future__ import annotations
import argparse
import collections
import csv
import io
import json
import sys
import zipfile
from pathlib import Path
from typing import Any, Counter, Dict, Iterable, List, Optional, Set, Tuple


class GtfsSource:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.is_zip = path.is_file() and zipfile.is_zipfile(path)
        self._zf = zipfile.ZipFile(path, "r") if self.is_zip else None

    def close(self) -> None:
        if self._zf:
            self._zf.close()

    def has_table(self, filename: str) -> bool:
        if self._zf:
            return any(n == filename or n.endswith(f"/{filename}") for n in self._zf.namelist())
        return (self.path / filename).is_file()

    def read_rows(self, filename: str) -> Iterable[Dict[str, str]]:
        if self._zf:
            match = next((n for n in self._zf.namelist() if n == filename or n.endswith(f"/{filename}")), None)
            if not match:
                return []
            raw = self._zf.open(match, "r")
            text_stream = io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace")
            return csv.DictReader(text_stream)
        target = self.path / filename
        if not target.is_file():
            return []
        return csv.DictReader(target.open("r", encoding="utf-8-sig", errors="replace"))


def _slug(text: str) -> str:
    out = "".join(ch.lower() if ch.isalnum() else "_" for ch in text).strip("_")
    while "__" in out:
        out = out.replace("__", "_")
    return out or "st"


def inspect_gtfs(
    gtfs_path: Path,
    route_query: Optional[str] = None,
    max_patterns: int = 8,
    min_trips: int = 3,
) -> Dict[str, Any]:
    src = GtfsSource(gtfs_path)
    try:
        routes: Dict[str, Dict[str, str]] = {}
        q = (route_query or "").lower().strip()
        for row in src.read_rows("routes.txt"):
            rid = row.get("route_id", "").strip()
            short = row.get("route_short_name", "").strip()
            long_n = row.get("route_long_name", "").strip()
            hay = f"{rid} {short} {long_n}".lower()
            if not q or q in hay:
                color = row.get("route_color", "").strip()
                if color and not color.startswith("#"):
                    color = f"#{color}"
                routes[rid] = {
                    "route_id": rid,
                    "short_name": short,
                    "long_name": long_n,
                    "color": color or "#0072BC",
                    "type": row.get("route_type", ""),
                }

        if not routes or not route_query:
            return {"matched_routes": list(routes.values())}

        # Collect trips for matched routes
        trip_to_route: Dict[str, str] = {}
        trip_headsign: Dict[str, str] = {}
        trip_dir: Dict[str, str] = {}
        for row in src.read_rows("trips.txt"):
            rid = row.get("route_id", "").strip()
            if rid in routes:
                tid = row.get("trip_id", "").strip()
                trip_to_route[tid] = rid
                trip_headsign[tid] = row.get("trip_headsign", "").strip()
                trip_dir[tid] = row.get("direction_id", "0").strip()

        # Stream stop_times for matched trips
        trip_stops: Dict[str, List[Tuple[int, str]]] = collections.defaultdict(list)
        needed_stops: Set[str] = set()
        for row in src.read_rows("stop_times.txt"):
            tid = row.get("trip_id", "").strip()
            if tid not in trip_to_route:
                continue
            if row.get("pickup_type", "0") == "1" and row.get("drop_off_type", "0") == "1":
                continue
            seq = int(row.get("stop_sequence", "0") or 0)
            sid = row.get("stop_id", "").strip()
            trip_stops[tid].append((seq, sid))
            needed_stops.add(sid)

        # Resolve parent_station / stop metadata
        raw_stops: Dict[str, Dict[str, str]] = {}
        for row in src.read_rows("stops.txt"):
            raw_stops[row.get("stop_id", "").strip()] = row

        def canonical_stop(sid: str) -> str:
            s = raw_stops.get(sid, {})
            parent = s.get("parent_station", "").strip()
            return parent if (parent and parent in raw_stops) else sid

        # Cluster trips into distinct stopping patterns (in primary direction '0' or most common direction)
        pattern_counts: Counter[Tuple[str, Tuple[str, ...]]] = collections.Counter()
        pattern_headsigns: Dict[Tuple[str, Tuple[str, ...]], Counter[str]] = collections.defaultdict(collections.Counter)

        for tid, seq_list in trip_stops.items():
            seq_list.sort(key=lambda x: x[0])
            c_seq = tuple(canonical_stop(sid) for _, sid in seq_list)
            if len(c_seq) < 2:
                continue
            rid = trip_to_route[tid]
            key = (rid, c_seq)
            pattern_counts[key] += 1
            if trip_headsign.get(tid):
                pattern_headsigns[key][trip_headsign[tid]] += 1

        top_patterns = [
            (key, cnt)
            for key, cnt in pattern_counts.most_common()
            if cnt >= min_trips
        ][:max_patterns]

        ordered_union: List[str] = []
        seen_union: Set[str] = set()
        patterns_out: List[Dict[str, Any]] = []
        for idx, ((rid, seq), cnt) in enumerate(top_patterns):
            for sid in seq:
                if sid not in seen_union:
                    seen_union.add(sid)
                    ordered_union.append(sid)
            hs = pattern_headsigns[(rid, seq)].most_common(1)
            head_lbl = hs[0][0] if hs else f"{raw_stops.get(seq[0], {}).get('stop_name', seq[0])} -> {raw_stops.get(seq[-1], {}).get('stop_name', seq[-1])}"
            patterns_out.append(
                {
                    "pattern_id": f"pat_{idx + 1}",
                    "route_id": rid,
                    "route_name": routes[rid]["short_name"] or routes[rid]["long_name"],
                    "color": routes[rid]["color"],
                    "trip_count": cnt,
                    "headsign": head_lbl,
                    "stop_count": len(seq),
                    "stops": list(seq),
                }
            )

        stations_out = []
        for sid in ordered_union:
            st = raw_stops.get(sid, {})
            stations_out.append(
                {
                    "gtfs_stop_id": sid,
                    "id": _slug(st.get("stop_name", sid)) + "_" + _slug(sid)[-4:],
                    "name": st.get("stop_name", sid),
                    "code": st.get("stop_code", ""),
                    "lat": float(st["stop_lat"]) if st.get("stop_lat") else None,
                    "lon": float(st["stop_lon"]) if st.get("stop_lon") else None,
                }
            )

        return {
            "matched_routes": list(routes.values()),
            "stations": stations_out,
            "stopping_patterns": patterns_out,
        }
    finally:
        src.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Extract official routes, ordered stops, and stopping patterns from a GTFS zip or folder."
    )
    parser.add_argument("gtfs", type=Path, help="Path to GTFS .zip file or unzipped GTFS directory")
    parser.add_argument("--route", type=str, help="Filter by route_id, short_name, or long_name substring")
    parser.add_argument("--max-patterns", type=int, default=8, help="Max distinct stopping patterns to return")
    parser.add_argument("--min-trips", type=int, default=3, help="Minimum trip count for a pattern")
    parser.add_argument("--json-out", type=Path, help="Write extracted summary JSON to file")
    args = parser.parse_args()

    if not args.gtfs.exists():
        print(f"ERROR: GTFS path not found: {args.gtfs}", file=sys.stderr)
        return 1

    result = inspect_gtfs(args.gtfs, args.route, args.max_patterns, args.min_trips)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Wrote GTFS summary -> {args.json_out}")
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
