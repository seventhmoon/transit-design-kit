# `.route-map.json` Specification Reference

Every map compiled by `render_route_map.py` is driven by a declarative UTF-8 JSON file (`*.route-map.json`). Keeping data and styling in `.route-map.json` separates transit accuracy from vector geometry math and lets users re-theme or update a map at any time.

---

## Top-Level Structure

```json
{
  "meta": {
    "title": "Nankai Line & Airport Line",
    "subtitle": "Stopping Pattern Guide · Weekday Daytime",
    "operator": "Nankai Electric Railway",
    "symbol": "NK",
    "conditional_note": "Hollow circle (○): rapi:t β trains only (rapi:t α passes)"
  },
  "style": {
    "preset": "nankai",
    "background": "#FFFFFF",
    "badge_style": "circle_ring",
    "accent_color": "#0068B7"
  },
  "layout": {
    "type": "vertical_corridor",
    "station_pitch": 31,
    "band_pitch": 15,
    "grid_size": 60,
    "corner_radius": 18
  },
  "stations": [ ... ],
  "services": [ ... ],
  "branches": [ ... ],
  "special_segments": [ ... ],
  "lines": [ ... ],
  "context_lines": [ ... ],
  "transfer_clusters": [ ... ],
  "water_bodies": [ ... ],
  "landmasses": [ ... ],
  "zones": [ ... ],
  "annotations": [ ... ],
  "service_cards": [ ... ]
}
```

---

## 1. `style` & `layout`

### `style.preset`
Selects operator-authentic defaults across **37 built-in presets** (any token can be overridden in `style` or `layout`):
- **Urban Planning Geographic Corridor (`urban_corridor`)**: `"tokyo_metro_corridor"` (editorial masthead + double-ring route medallion, smooth Catmull-Rom double-cased hero spline over desaturated city parks, rivers, arterial roads & alternating-tick existing railways, inline transfer badges, floating bottom-left legend)
- **Badge-Centered Express/Local Spine (`dual_spine`)**: `"taoyuan_airport_mrt"` (wide Express+Local pills vs. single-track Local pills, ghosted `under_construction` stations, split multilingual typography, facility chips, external dotted-leader transfer & airport terminal badges)
- **Platform Travel-Time Guide (`platform_guide`)**: `"jr_east_platform"` (origin-centric cumulative travel-minute circles, 45° split-and-rejoin corridors, center loop, thin companion transfer lines, dark hub bars)
- **Japanese Major Private Railways (all 16 Ote-Shitetsu + Toei)**:
  - Corridor (`vertical_corridor`): `"nankai"`, `"odakyu"`, `"keisei"`, `"keikyu"`, `"meitetsu"`, `"nishitetsu"`
  - Split-Pillar Strip (`horizontal_strip`): `"hankyu"`, `"keihan"`, `"hanshin"`, `"keio"`, `"tobu"`, `"seibu"`, `"sotetsu"`
  - Network (`octilinear_network`): `"tokyu"`, `"kintetsu"`, `"tokyo_metro"`, `"toei_subway"`, `"tokyo_subway"`
- **JR Group & Urban Subways**:
  - `"jr_west"` (`octilinear_network`, `legend_position: "left"`, `hub_style: "dark_capsule"`)
  - `"jr_east"` (`octilinear_network`, `badge_style: "jr_square"`, 3-letter dark hub capsules)
  - `"jr_central"` (`octilinear_network`, `badge_style: "filled_pill"`, thick colored track bands)
  - `"jr_regional"` (`geographic_overlay`, for JR Hokkaido, JR Kyushu, JR Shikoku)
  - `"osaka_metro"` (`octilinear_network`, `badge_style: "filled_pill"`, `legend_position: "top"`, solid/dashed transfer frames)
  - `"in_car_lcd"` (`in_car_lcd`, over-door single-line strip)
- **International Transit Systems**:
  - `"london_frequency"` (`frequency_network`, variable `tph` stroke widths, 3-panel frequency footer)
  - `"tfl_tube"` (`octilinear_network`, London Beck classic tick marks & white interchange circles)
  - `"nyc_subway"` (`octilinear_network`, MTA bold trunk bands & circular route bullets)
  - `"paris_metro"` (`octilinear_network`, RATP / IDFM circular line badges & Seine backdrop)
  - `"berlin_sbahn"` (`octilinear_network`, BVG / VBB square U/S badges & Ringbahn-ready grid)
  - `"hk_mtr"` (`octilinear_network`, Hong Kong MTR thick rounded tracks & bold transfer capsules)
  - `"taipei_mrt"` (`octilinear_network`, Taipei Metro square station codes `R10`/`BL12`)
  - `"singapore_mrt"` (`octilinear_network`, LTA inline colored pill station codes `NS1`/`EW24`)
  - `"seoul_metro"` (`octilinear_network`, Seoul Metro circular station-number rings `201`/`133`)
  - `"sbb_swiss"` (`octilinear_network`, Swiss SBB CFF FFS modernist grid & high-contrast dark hub capsules)

### Common Style & Layout Overrides
| Field | Type | Description |
| :--- | :--- | :--- |
| `layout.type` | string | `"vertical_corridor"`, `"horizontal_strip"`, `"in_car_lcd"`, `"platform_guide"`, `"dual_spine"`, `"urban_corridor"`, `"octilinear_network"`, `"frequency_network"`, or `"geographic_overlay"`. |
| `style.badge_style` | string | `"circle_ring"`, `"filled_pill"`, `"jr_square"`, `"dot"`, or `"tick"`. |
| `style.hub_style` | string | `"dark_capsule"` (JR style dark box with white name inside) or `"white_capsule"` / `"transfer_frame"`. |
| `style.legend_position` | string | `"left"`, `"top"`, `"bottom"`, or `"bottom_frequency"`. |
| `layout.grid_size` | number | Pixels per `(x, y)` grid unit on schematic network maps (default `56–68`). |
| `layout.station_pitch` | number | Pixels between consecutive stations on corridor/strip maps (`30–68`). |
| `layout.corner_radius` | number | Base circular-arc fillet radius in px for octilinear bends (`14–26`). |
| `layout.track_width` | number | Base stroke width in px (`5–18`). |

---

## 2. `stations`

Used by all 6 layout families.

```json
{
  "id": "shinjuku",
  "name": "Shinjuku",
  "name_secondary": "新宿",
  "code": "JY17",
  "codes": [
    { "code": "M08", "color": "#F62E36" },
    { "code": "S01", "color": "#B0C124" },
    { "code": "E27", "color": "#CE045B" }
  ],
  "three_letter_code": "SJK",
  "x": 4.0,
  "y": 6.0,
  "hub": true,
  "interchange": true,
  "out_of_gate": false,
  "terminus": false,
  "muted": false,
  "label_pos": "auto",
  "travel_minutes_from_prev": 3,
  "transfers": [
    { "name": "Odakyu Line", "symbol": "OH", "color": "#2282C6" },
    { "name": "Keio Line", "symbol": "KO", "color": "#DD0077" }
  ]
}
```

- **Coordinates**:
  - Not required for `vertical_corridor`, `horizontal_strip`, or `in_car_lcd` (stations are positioned automatically from array order).
  - Required for `octilinear_network` and `frequency_network`: provide `x` and `y` on a clean schematic grid (`+x` = East/Right, `+y` = South/Down). Align stations along `0°`, `45°` (`|Δx| == |Δy|`), or `90°` axes whenever possible.
  - Required for `geographic_overlay`: provide `"lat"` and `"lon"` in decimal degrees.
- **`label_pos`**: `"auto"` (8-direction collision-avoidance solver), `"N"`, `"NE"`, `"E"`, `"SE"`, `"S"`, `"SW"`, `"W"`, `"NW"`, `"angle_ne"` (`-45°`), or `"angle_se"` (`+45°`).
- **`muted`**: In `horizontal_strip`, renders a lighter grey-outlined station pillar for through-running partner operator stations (e.g., Kobe Kosoku or Osaka Metro Sakaisuji Line).

---

## 3. `services` & `branches` (Corridor & Strip Layouts)

Used by `vertical_corridor`, `horizontal_strip`, and optionally `in_car_lcd`.

### `services`
```json
{
  "id": "rapit",
  "name": "Ltd. Exp. rapi:t",
  "sublabel": "ラピート",
  "color": "#D93A49",
  "pattern": "solid",
  "stops": {
    "namba": "stop",
    "shin_imamiya": "stop",
    "tengachaya": "stop",
    "sakai": "conditional",
    "kishiwada": "conditional",
    "izumisano": "stop",
    "rinku_town": "stop",
    "kansai_airport": "stop"
  }
}
```
- **`stops`**: Either an object mapping `station_id -> "stop" | "conditional" | "dir_right" | "dir_left"` (or cumulative travel minutes integer for `platform_guide`), or an array of stopping `station_id` strings `["namba", "tengachaya", ...]` (plus optional `"conditional_stops": ["sakai"]`).
- **`marker_style`** (`horizontal_strip`, set in `style`): `"split_pillar"` (Hankyu white split-pillar station boxes, default) or `"dot_matrix"` (Hanshin horizontal colored dot-matrix bars with `●`, `○`, and `▶`/`◀` directional one-way stop markers + circular station-code badges).
- **`pattern`** (used by `horizontal_strip`): `"solid"`, `"pinstripe"` (Commuter Ltd. Exp. vertical white stripes), `"dotted_center"` (Semi-Ltd. Exp. center white dots), `"chevron_left"`, or `"chevron_right"` (peak one-way directional arrows).

### `branches`
```json
{
  "id": "airport_line",
  "name": "Airport Line / 空港線",
  "from_station": "izumisano",
  "side": "left",
  "direction": "right",
  "color": "#ED6D00",
  "stations": [
    { "id": "rinku_town", "name": "りんくうタウン", "name_secondary": "Rinku Town", "code": "NK31" },
    { "id": "kansai_airport", "name": "関西空港", "name_secondary": "Kansai Airport", "code": "NK32" }
  ]
}
```
- In `vertical_corridor`:
  - `side`: `"left"` or `"right"`.
  - If any trunk service in `services` includes branch station IDs in its `stops`, those service bands **automatically curve 90° with concentric radii** onto the branch!
  - If no trunk service lists branch station IDs, the branch renders as a shuttle/local stub bar (e.g., Nankai Shiomibashi or Takashinohama Line).
- In `horizontal_strip`:
  - `side`: `"top"` or `"bottom"`, `direction`: `"right"` or `"left"`.

### `special_segments` (`vertical_corridor`)
Overlays diagonal white hatch stripes between two trunk stations (e.g., Nankai Koyasan Cable Car):
```json
{ "from": "gokurakubashi", "to": "koyasan", "label": "Cable Car / ケーブル" }
```

---

## 4. `lines`, `context_lines`, & `transfer_clusters` (Network Layouts)

Used by `octilinear_network`, `frequency_network`, and `geographic_overlay`.

### Simple Line vs. Multi-Branch Line (`segments`)
```json
{
  "id": "elizabeth",
  "name": "Elizabeth Line",
  "name_secondary": "",
  "symbol": "EL",
  "operator": "TfL",
  "color": "#6950A1",
  "track_style": "solid",
  "tph": 16,
  "loop": false,
  "segments": [
    { "stations": ["paddington", "bond_st", "tottenham_ct_rd", "farringdon", "liverpool_st", "whitechapel"], "tph": 24 },
    { "stations": ["ealing_broadway", "paddington"], "tph": 12 },
    { "stations": ["heathrow_23", "ealing_broadway"], "tph": 6 },
    { "stations": ["reading", "ealing_broadway"], "tph": 4, "waypoints": { "reading->ealing_broadway": [[2, 5]] } }
  ]
}
```
- **`track_style`**: `"solid"`, `"shinkansen"` (authentic outer rails + alternating sleeper ties), `"cased"` (colored outer rails + white center core, great for DLR / Tram / Overground / private rail), `"dashed"`, `"dotted"`, or `"one_way"`.
- **`stops` / `conditional_stops` / `pass_stations`** (*2D Network Stopping-Pattern Mode* on `octilinear_network`):
  - List the full corridor path in `"stations"` so parallel express and local lines bundle cleanly side-by-side, then declare `"stops": [...]` (or `"pass_stations": [...]`) and `"conditional_stops": [...]`.
  - The renderer draws crisp `●` white stop circles on stopping tracks, `◎` bullseye rings on peak/conditional stops, and leaves passing express tracks completely unbroken (never covering a non-stop service with an opaque hub box).
- **`tph` / `frequency_tier`** (`frequency_network`): numeric `tph` (`1`, `2`, `4`, `8`, `16`, `24`) or named tier (`"irregular"`, `"peak_only"`, `"no_off_peak"`).
- **`waypoints`**: object mapping `"stationA->stationB"` to an array of intermediate `[x, y]` bend coordinates (or `[lat, lon]` in `geographic_overlay`). Shared undirected corridors automatically bundle parallel lines side-by-side with exact variable-width spacing and concentric corner radii.
- **`context_lines`** (or `"context": true` on a line): renders muted pale-grey background rail lines for geographic orientation (Osaka Metro style).
- **`transfer_clusters`**: wraps multiple distinct station nodes in a shared rounded transfer box (`"out_of_gate": true` draws a dashed walking-transfer border):
  ```json
  { "stations": ["umeda", "higashi_umeda", "nishi_umeda"], "out_of_gate": true }
  ```

---

## 5. Backdrops & Callouts (`water_bodies`, `zones`, `annotations`, `service_cards`)

- **`water_bodies`**:
  - River ribbon: `{ "name": "River Thames", "type": "river", "width": 16, "points": [[0, 7], [4, 7], [6, 5], [12, 5]] }`
  - Bay / Lake polygon: `{ "name": "Osaka Bay", "closed": true, "points": [[0, 8], [3, 8], [4, 12], [0, 12]] }`
- **`zones`**:
  - `{ "name": "ICOCA Area", "rect": [1.5, 0.5, 13.5, 9.5] }` or polygon `"points": [...]`.
- **`annotations`** (frequency/operational notes with dashed leader line):
  - `{ "station": "heathrow_t4", "dx": 22, "dy": 26, "text": "One-way loop:\n4 tph via T2&3" }`
- **`service_cards`** (regional Limited Express travel-time cards):
  - `{ "at": [43.2, 142.8], "title": "Ltd. Exp. Hokuto", "sublabel": "特急北斗", "route": "01 Sapporo ⇔ H75 Hakodate", "duration": "Approx. 3 hr 50 min", "badge": "All seats reserved", "color": "#0072BC" }`
