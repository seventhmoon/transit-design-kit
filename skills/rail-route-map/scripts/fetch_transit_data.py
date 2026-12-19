#!/usr/bin/env python3
"""Zero-dependency live open-data transit fetcher for rail-route-map.

Fetches live line & station data from zero-key public transit APIs and writes a
ready-to-validate .route-map.json specification:

  1. TfL Unified API (`tfl`):
     python3 fetch_transit_data.py tfl --lines northern victoria -o london.route-map.json --auto-layout

  2. OpenStreetMap Overpass API (`osm`):
     python3 fetch_transit_data.py osm --relation 123456 -o osm_line.route-map.json --auto-layout
"""

from __future__ import annotations
import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from layout_network import auto_layout_spec  # noqa: E402

MAX_RESPONSE_BYTES = 16 * 1024 * 1024
USER_AGENT = "rail-route-map/0.6 (+https://github.com/seventhmoon/rail-route-map)"

TFL_COLORS: Dict[str, str] = {
    "bakerloo": "#B36305",
    "central": "#E32017",
    "circle": "#FFD300",
    "district": "#00782A",
    "dlr": "#00A4A7",
    "elizabeth": "#6950A1",
    "hammersmith-city": "#F3A9BB",
    "jubilee": "#A0A5A9",
    "liberty": "#61686B",
    "lioness": "#FFA600",
    "metropolitan": "#9B0056",
    "mildmay": "#006FE6",
    "northern": "#111827",
    "piccadilly": "#003688",
    "suffragette": "#18A95D",
    "thameslink": "#E94291",
    "victoria": "#0098D4",
    "waterloo-city": "#95CDBA",
    "weaver": "#9B0058",
    "windrush": "#DC241F",
}


def _slug(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower()).strip("_")
    return s or "station"


def _clean_tfl_station_name(name: str) -> str:
    cleaned = re.sub(
        r"\s+(Underground|Rail|DLR|Overground|Tram|ELL)\s+Station$",
        "",
        name.strip(),
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s+Station$", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip() or name.strip()


def _http_get_json(url: str, data: Optional[bytes] = None, timeout: float = 25.0) -> Any:
    if not url.startswith("https://"):
        raise ValueError("Only HTTPS endpoints are permitted.")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError(f"API response exceeded {MAX_RESPONSE_BYTES} byte safety cap.")
        return json.loads(raw.decode("utf-8"))


def fetch_tfl_lines(line_ids: List[str], preset: str = "tfl_tube") -> Dict[str, Any]:
    """Fetch one or more lines from the zero-key TfL Unified API."""
    stations_by_id: Dict[str, Dict[str, Any]] = {}
    lines_out: List[Dict[str, Any]] = []

    for raw_lid in line_ids:
        lid = raw_lid.strip().lower()
        safe_lid = urllib.parse.quote(lid, safe="-_")
        url = f"https://api.tfl.gov.uk/Line/{safe_lid}/Route/Sequence/all"
        payload = _http_get_json(url)
        line_name = payload.get("lineName") or lid.replace("-", " ").title()
        color = TFL_COLORS.get(lid, "#003688")

        # Register stop coordinates from stopPointSequences
        branches: List[List[str]] = []
        seen_branch_keys: set[tuple[str, ...]] = set()
        for seq in payload.get("stopPointSequences") or []:
            branch_ids: List[str] = []
            for sp in seq.get("stopPoint") or []:
                raw_name = sp.get("name") or sp.get("id") or ""
                clean_name = _clean_tfl_station_name(raw_name)
                sid = _slug(clean_name)
                if sid not in stations_by_id and sp.get("lat") is not None and sp.get("lon") is not None:
                    stations_by_id[sid] = {
                        "id": sid,
                        "name": clean_name,
                        "lat": float(sp["lat"]),
                        "lon": float(sp["lon"]),
                    }
                if sid in stations_by_id and (not branch_ids or branch_ids[-1] != sid):
                    branch_ids.append(sid)
            if len(branch_ids) >= 2:
                key = tuple(branch_ids)
                rev_key = tuple(reversed(branch_ids))
                if key not in seen_branch_keys and rev_key not in seen_branch_keys:
                    seen_branch_keys.add(key)
                    branches.append(branch_ids)

        if not branches:
            continue
        if len(branches) == 1:
            lines_out.append({"id": lid, "name": line_name, "color": color, "stations": branches[0]})
        else:
            lines_out.append(
                {
                    "id": lid,
                    "name": line_name,
                    "color": color,
                    "segments": [{"stations": br} for br in branches],
                }
            )

    # Mark stations served by >=2 distinct lines as interchanges
    line_membership: Dict[str, set[str]] = {}
    for ln in lines_out:
        all_s = list(ln.get("stations") or [])
        for seg in ln.get("segments") or []:
            all_s.extend(seg.get("stations") or [])
        for sid in all_s:
            line_membership.setdefault(sid, set()).add(ln["id"])
    for sid, lset in line_membership.items():
        if len(lset) >= 2 and sid in stations_by_id:
            stations_by_id[sid]["interchange"] = True

    return {
        "meta": {
            "title": " / ".join(ln["name"] for ln in lines_out) or "TfL Route Map",
            "subtitle": "Live route sequence fetched from TfL Unified API",
            "operator": "Transport for London",
        },
        "style": {"preset": preset},
        "layout": {"type": "octilinear_network"},
        "stations": list(stations_by_id.values()),
        "lines": lines_out,
    }


def fetch_osm_relations(relation_ids: List[int], preset: str = "jr_west") -> Dict[str, Any]:
    """Fetch one or more OSM route=train|subway|light_rail relations via Overpass API."""
    id_list = ",".join(str(int(rid)) for rid in relation_ids)
    query = f"[out:json][timeout:25];(relation(id:{id_list}););(._;>;);out body;"
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    payload = _http_get_json("https://overpass-api.de/api/interpreter", data=data)

    nodes_by_id: Dict[int, Dict[str, Any]] = {}
    relations: List[Dict[str, Any]] = []
    for el in payload.get("elements") or []:
        if el.get("type") == "node":
            nodes_by_id[int(el["id"])] = el
        elif el.get("type") == "relation":
            relations.append(el)

    stations_by_id: Dict[str, Dict[str, Any]] = {}
    lines_out: List[Dict[str, Any]] = []

    for rel in relations:
        tags = rel.get("tags") or {}
        lname = tags.get("name:en") or tags.get("name") or f"Relation {rel['id']}"
        lcolor = tags.get("colour") or tags.get("color") or "#0072BC"
        if not re.match(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$", lcolor):
            lcolor = "#0072BC"
        lid = _slug(tags.get("ref") or lname)
        seq: List[str] = []
        for mem in rel.get("members") or []:
            if mem.get("type") != "node":
                continue
            role = (mem.get("role") or "").lower()
            if role and "stop" not in role and "station" not in role:
                continue
            node = nodes_by_id.get(int(mem["ref"]))
            if not node or "lat" not in node or "lon" not in node:
                continue
            ntags = node.get("tags") or {}
            sname = ntags.get("name:en") or ntags.get("name")
            if not sname:
                continue
            sid = _slug(sname)
            if sid not in stations_by_id:
                st_entry: Dict[str, Any] = {
                    "id": sid,
                    "name": sname,
                    "lat": float(node["lat"]),
                    "lon": float(node["lon"]),
                }
                if ntags.get("name") and ntags.get("name") != sname:
                    st_entry["name_secondary"] = ntags["name"]
                if ntags.get("ref"):
                    st_entry["code"] = str(ntags["ref"])[:8]
                if str(ntags.get("wheelchair", "")).lower() == "yes":
                    st_entry["step_free"] = True
                stations_by_id[sid] = st_entry
            if not seq or seq[-1] != sid:
                seq.append(sid)

        if len(seq) >= 2:
            lines_out.append({"id": lid, "name": lname, "color": lcolor, "stations": seq})

    return {
        "meta": {
            "title": " / ".join(ln["name"] for ln in lines_out) or "OSM Transit Route Map",
            "subtitle": "Fetched from OpenStreetMap Overpass API",
        },
        "style": {"preset": preset},
        "layout": {"type": "octilinear_network"},
        "stations": list(stations_by_id.values()),
        "lines": lines_out,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch live transit route data from zero-key public APIs into .route-map.json."
    )
    sub = parser.add_subparsers(dest="source", required=True)

    p_tfl = sub.add_parser("tfl", help="Fetch from TfL Unified API (London Underground / Overground / Elizabeth / DLR)")
    p_tfl.add_argument("--lines", nargs="+", required=True, help="TfL line IDs (e.g. northern victoria elizabeth)")
    p_tfl.add_argument("--preset", default="tfl_tube", help="Style preset (default: tfl_tube)")
    p_tfl.add_argument("-o", "--output", type=Path, required=True, help="Output .route-map.json path")
    p_tfl.add_argument("--auto-layout", action="store_true", help="Also snap lat/lon onto an octilinear grid")

    p_osm = sub.add_parser("osm", help="Fetch from OpenStreetMap Overpass API by route relation ID")
    p_osm.add_argument("--relations", nargs="+", type=int, required=True, help="OSM relation IDs")
    p_osm.add_argument("--preset", default="jr_west", help="Style preset (default: jr_west)")
    p_osm.add_argument("-o", "--output", type=Path, required=True, help="Output .route-map.json path")
    p_osm.add_argument("--auto-layout", action="store_true", help="Also snap lat/lon onto an octilinear grid")

    args = parser.parse_args()
    try:
        if args.source == "tfl":
            spec = fetch_tfl_lines(args.lines, preset=args.preset)
        else:
            spec = fetch_osm_relations(args.relations, preset=args.preset)
    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: Failed to fetch transit data: {exc}", file=sys.stderr)
        return 1

    if args.auto_layout:
        spec = auto_layout_spec(spec)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"Fetched {len(spec.get('lines', []))} line(s), {len(spec.get('stations', []))} station(s) -> {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
