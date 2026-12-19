#!/usr/bin/env python3
"""Zero-dependency lat/lon-to-octilinear grid auto-layout tool for .route-map.json specs.

Converts geographic (lat, lon) or arbitrary (x, y) station coordinates into clean
schematic octilinear grid coordinates with optional Harry-Beck-style fish-eye core
expansion (stretching dense urban centers and compressing long suburban branches)
and deterministic collision-free grid snapping.

Usage:
  python3 layout_network.py raw_geo.route-map.json -o schematic.route-map.json \
      --cols 16 --rows 10 --fisheye 0.35 --grid-step 0.5
"""

from __future__ import annotations
import argparse
import copy
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def _fisheye_warp(nx: float, ny: float, strength: float) -> Tuple[float, float]:
    """Radial Beck-style core expansion on normalized [-1, 1] coordinates.

    strength = 0.0 -> linear projection
    strength = 0.4 -> expands central core while compressing outer termini
    """
    if strength <= 0.0:
        return (nx, ny)
    r = math.hypot(nx, ny)
    if r < 1e-6:
        return (0.0, 0.0)
    # Monotonic concave radial curve: r' = r^(1 - s) / 1^(1 - s) for r <= 1
    p = max(0.35, 1.0 - min(0.65, strength))
    r_new = math.pow(r, p)
    scale = r_new / r
    return (nx * scale, ny * scale)


def auto_layout_spec(
    spec: Dict[str, Any],
    cols: float = 14.0,
    rows: float = 10.0,
    grid_step: float = 0.5,
    fisheye: float = 0.30,
    keep_latlon: bool = True,
) -> Dict[str, Any]:
    """Return a copy of `spec` with stations snapped onto a collision-free octilinear grid."""
    out = copy.deepcopy(spec)
    stations: List[Dict[str, Any]] = out.get("stations") or []
    if not stations:
        return out

    # Extract raw planar coordinates (prefer lat/lon if present, otherwise x/y)
    raw_pts: Dict[str, Tuple[float, float]] = {}
    has_latlon = all("lat" in s and "lon" in s for s in stations)
    if has_latlon:
        lats = [float(s["lat"]) for s in stations]
        lons = [float(s["lon"]) for s in stations]
        mean_lat = sum(lats) / len(lats)
        cos_lat = max(0.25, math.cos(math.radians(mean_lat)))
        for s in stations:
            raw_pts[s["id"]] = (float(s["lon"]) * cos_lat, -float(s["lat"]))
    else:
        for idx, s in enumerate(stations):
            raw_pts[s["id"]] = (float(s.get("x", idx)), float(s.get("y", 0.0)))

    xs = [p[0] for p in raw_pts.values()]
    ys = [p[1] for p in raw_pts.values()]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span_x = max(1e-6, max_x - min_x)
    span_y = max(1e-6, max_y - min_y)
    mid_x = 0.5 * (min_x + max_x)
    mid_y = 0.5 * (min_y + max_y)

    # Normalize to [-1, 1], apply optional Beck fish-eye warp, then map to [1, cols+1] x [1, rows+1]
    warped: Dict[str, Tuple[float, float]] = {}
    for sid, (rx, ry) in raw_pts.items():
        nx = (rx - mid_x) / (0.5 * span_x)
        ny = (ry - mid_y) / (0.5 * span_y)
        wx, wy = _fisheye_warp(nx, ny, fisheye)
        warped[sid] = (wx, wy)

    wxs = [p[0] for p in warped.values()]
    wys = [p[1] for p in warped.values()]
    wmin_x, wmax_x = min(wxs), max(wxs)
    wmin_y, wmax_y = min(wys), max(wys)
    wspan_x = max(1e-6, wmax_x - wmin_x)
    wspan_y = max(1e-6, wmax_y - wmin_y)

    step = max(0.25, float(grid_step))
    occupied: set[Tuple[float, float]] = set()

    def _snap(val: float) -> float:
        return round(val / step) * step

    def _find_free_cell(gx: float, gy: float) -> Tuple[float, float]:
        if (gx, gy) not in occupied:
            return (gx, gy)
        # Spiral outward in grid_step increments to guarantee zero station overlap
        for radius in range(1, 20):
            for dx in range(-radius, radius + 1):
                for dy in range(-radius, radius + 1):
                    if abs(dx) != radius and abs(dy) != radius:
                        continue
                    cand = (round(gx + dx * step, 4), round(gy + dy * step, 4))
                    if cand not in occupied:
                        return cand
        return (gx, gy)

    # Place hubs / interchanges first so major stations claim their exact preferred grid cells
    ordered_stations = sorted(
        stations,
        key=lambda s: (0 if (s.get("hub") or s.get("interchange") or s.get("terminus")) else 1),
    )

    snapped_map: Dict[str, Tuple[float, float]] = {}
    for st in ordered_stations:
        sid = st["id"]
        wx, wy = warped[sid]
        tx = 1.0 + ((wx - wmin_x) / wspan_x) * cols
        ty = 1.0 + ((wy - wmin_y) / wspan_y) * rows
        gx, gy = _find_free_cell(_snap(tx), _snap(ty))
        occupied.add((gx, gy))
        snapped_map[sid] = (gx, gy)

    for st in stations:
        gx, gy = snapped_map[st["id"]]
        st["x"] = gx
        st["y"] = gy
        if not keep_latlon:
            st.pop("lat", None)
            st.pop("lon", None)

    out.setdefault("layout", {})
    if out["layout"].get("type") == "geographic_overlay":
        out["layout"]["type"] = "octilinear_network"
    return out


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Snap lat/lon or raw coordinates in a .route-map.json spec onto an octilinear schematic grid."
    )
    parser.add_argument("input", type=Path, help="Input .route-map.json file")
    parser.add_argument("-o", "--output", type=Path, required=True, help="Output .route-map.json file")
    parser.add_argument("--cols", type=float, default=14.0, help="Target schematic grid width (default: 14)")
    parser.add_argument("--rows", type=float, default=10.0, help="Target schematic grid height (default: 10)")
    parser.add_argument("--grid-step", type=float, default=0.5, help="Grid snapping increment (default: 0.5)")
    parser.add_argument(
        "--fisheye",
        type=float,
        default=0.30,
        help="Beck-style central core expansion strength 0.0..0.65 (default: 0.30)",
    )
    parser.add_argument("--drop-latlon", action="store_true", help="Remove original lat/lon fields from output")
    args = parser.parse_args()

    if not args.input.exists():
        print(f"ERROR: Input spec not found: {args.input}", file=sys.stderr)
        return 1

    raw = json.loads(args.input.read_text(encoding="utf-8"))
    laid_out = auto_layout_spec(
        raw,
        cols=args.cols,
        rows=args.rows,
        grid_step=args.grid_step,
        fisheye=args.fisheye,
        keep_latlon=not args.drop_latlon,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(laid_out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote octilinear layout ({len(laid_out.get('stations', []))} stations) -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
