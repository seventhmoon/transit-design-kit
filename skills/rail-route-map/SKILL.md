---
name: rail-route-map
description: >-
  Designs and renders publication-grade railway, metro, subway, and transit route maps
  for any line, operator, or region in SVG, PDF, high-DPI PNG, interactive HTML, and
  editable JSON. Supports lines-and-stations network schematics, service stopping-pattern
  diagrams (Local, Rapid, Express, Limited Express), frequency-encoded (tph) maps,
  in-car LCD strips, JR East platform travel-time guides, Taoyuan Airport MRT badge-centered
  dual-spine posters, Tokyo Metro urban-planning geographic corridor sheets, and regional
  geographic rail maps across 37 authentic presets (all 16 Japanese Major Private Railways,
  all 6 JR companies, Tokyo/Toei/Osaka Subways, Taoyuan & Taipei MRT, London TfL/Beck,
  NYC Subway, Paris Metro, Berlin U/S-Bahn, Hong Kong MTR, Singapore MRT, Seoul Metro,
  and Swiss SBB, plus UK National Rail presets: Chiltern Railways, Great Northern,
  and British Rail Geographic Main-Line Atlas). Activate whenever the user asks to
  draw, design, generate, or export a train, subway, metro, or transit route map
  or stopping diagram.
---

# Rail & Transit Route Map Designer (`rail-route-map`)

Produce clean, deterministic, vector-accurate railway and transit route maps tailored to the exact **scope** (single line, corridor + branches, single operator, or multi-operator region), **information layer** (lines & stations only, service stopping patterns, train frequencies in `tph`, fare/IC zones, through-running), and **cartographic style** requested by the user.

Never hand-write raw SVG path coordinates from scratch for multi-station transit maps. Always author a structured `.route-map.json` specification, validate it with [`validate_spec.py`](./scripts/validate_spec.py), compile it deterministically with [`render_route_map.py`](./scripts/render_route_map.py), and perform a visual QA pass on the rendered output.

---

## Workflow

### Step 0: Photo / Reference Image Input Mode (When User Attaches a Photo or PDF)

When the user attaches a **station photo, route-map screenshot, or PDF** and asks to generate a clean route map image, follow [Photo-to-Map Guide](./references/photo-to-map-guide.md):
- **Classify intent**: **Digitize / Clean Redraw / Translate** (preserve exact stations, stopping dots `●`/`○`, branches, and notes while cross-verifying any glared/angled station text against official live data) vs. **Style-Transfer Reference** (extract layout family, palette roles, badge shape, and aspect ratio, then apply to the user's requested line).
- **Normalize lighting & colors**: Never copy fluorescent-tinted or glared photo colors verbatim—use official operator hex palettes from [Style Catalog](./references/style-catalog.md) for known operators or clean high-contrast swatches for custom signs.
- **Slice dense photos first**: For wide over-door maps or tall platform boards, slice into overlapping high-res strips with `python3 <path/to/skill>/scripts/slice_photo.py <photo.jpg> --rows 4 --overlap 0.12 -o ./strips` before reading.
- **Emit clean image output**: When the user asks for an image/PNG only, render directly with `--image-only --png <out>.png --scale 2.5` (and optional `--aspect portrait|landscape|poster|W:H` to match the reference framing without stretching vectors), then perform a side-by-side visual QA against the input photo.

### Companion Skill Integration (`rail-timetable`)

When paired with the **`rail-timetable`** skill (station departure boards, *Jikokuhyo* tables, *Dia* diagrams):
- **Derive route maps from timetables (or vice versa)**: Use [`bridge_timetable.py`](./scripts/bridge_timetable.py) (`from-timetable` to auto-extract stopping patterns & cumulative travel minutes from `.timetable.json`; `to-timetable` to scaffold a synchronized `.timetable.json` with matching station IDs and service colors).
- **Compose unified Station Pillar Posters & Linked HTML Hubs**: Use [`compose_station_poster.py`](./scripts/compose_station_poster.py) (`--timetable-svg ... --routemap-svg ... --png poster.png --html hub.html`) to combine both SVGs into one print-ready poster and a cross-highlighting interactive web viewer.
- **WCAG Contrast Check**: Run `validate_spec.py --strict --a11y` to mirror `rail-timetable`'s accessibility checks.

---

### Step 1: Select Layout Family & Visual Preset

Match the user's goal to one of the **9 layout engines** and **40 operator presets** (see [Style Catalog](./references/style-catalog.md) for visual anatomy and official palettes):

| Information Goal | `layout.type` | Recommended `style.preset` | Key Visual Grammar |
| :--- | :--- | :--- | :--- |
| **Urban planning / single-line geographic corridor sheet** (new subway/LRT alignment over desaturated city streets, rivers & existing rail) | `urban_corridor` | `tokyo_metro_corridor` | Editorial masthead + top-right double-ring route medallion (`M / 6.5`), smooth Catmull-Rom cubic Bezier double-cased hero ribbon (`outer color + white center divider`), desaturated urban basemap (`parks`, `water_bodies`, `arterial_roads`, alternating-tick `existing_railways`), circular station-code rings, flanking bilingual labels with inline transfer chips, and bottom-left floating legend card. |
| **Badge-centered Express/Local dual spine** (airport rail & 2-tier rapid lines, facility icons, future stations) | `dual_spine` | `taoyuan_airport_mrt` | Parallel vertical tracks where **wide stadium pills (`[ A1 ]`)** span across Express + Commuter tracks, **compact pills (`(A2)`)** sit only on the Commuter track while Express bypasses cleanly beside them, ghosted `under_construction` stations, split multilingual names, facility chips (`Check-in`, `TAX`, `Nursing`), and external dotted-leader transfer/terminal badges (`✈ T1`, `HSR`, `R`, `BL`). |
| **Platform stopping & travel-time guide** (origin-centric cumulative minutes, split-and-rejoin diamond + feeder lines) | `platform_guide` | `jr_east_platform` | JR East platform pillar header (`1·2`), "You Are Here" (`当駅`) highlight bar + arrow, cumulative travel-minute stop circles (`38`, `69`, `84`), 45° split-and-rejoin parallel corridors (e.g. Shonan-Shinjuku / Ueno-Tokyo framing Yamanote loop), dark hub bars, thin companion transfer lines. |
| **Corridor stopping patterns** (vertical spine + branches, Local/Express/Ltd. Exp. stop dots) | `vertical_corridor` | `nankai`, `odakyu`, `keisei`, `keikyu`, `meitetsu`, `nishitetsu` | Parallel colored vertical service bands, solid `●` & conditional `○` stop dots, circular station-code rings (`NK01`), concentric 90°-curved merging/diverging branches, right-hand transfer callouts. |
| **Horizontal stopping strip** (Japanese over-door / website service-tier comb diagram) | `horizontal_strip` | `hankyu`, `keihan`, `hanshin`, `keio`, `tobu`, `seibu`, `sotetsu` | Stacked horizontal service bars (`solid`, `pinstripe`, `dotted_center`, `chevron_left`/`right`) with vertical white **split-pillar station boxes** that span stopping services and gap cleanly over skipping services. |
| **Single-line station & transfer strip** (in-car LCD / over-door line guide) | `in_car_lcd` | `in_car_lcd` | Dark header banner, thick horizontal line ribbon with sequential station-number badges (`G01`), optional inter-station travel minutes, angled bilingual names, and colored transfer chips below. |
| **Regional or urban network schematic** (lines, stations, numbering, transfers, zones — or 2D express/local stopping patterns) | `octilinear_network` | `jr_west`, `jr_east`, `jr_central`, `tokyo_subway`, `tokyo_metro`, `toei_subway`, `osaka_metro`, `tokyu`, `kintetsu`, `tfl_tube`, `chiltern_railways`, `great_northern`, `nyc_subway`, `paris_metro`, `berlin_sbahn`, `hk_mtr`, `taipei_mrt`, `singapore_mrt`, `seoul_metro`, `sbb_swiss` | `0°/45°/90°` octilinear geometry with concentric rounded fillets, auto-bundled parallel shared corridors, optional 2D stopping dots (`●`/`◎`/skip), Shinkansen sleeper tracks, right-hand TOC editorial legends, UK/global pictograms (`national_rail`, `tfl_roundel`, `oyster`, `contactless`), water & fare zones. |
| **Frequency-encoded network map** (stroke width = trains per hour `tph`) | `frequency_network` | `london_frequency` | Beck octilinear schematic where ribbon width (`1 tph` to `24+ tph`) & dashes (`irregular`, `no_off_peak`) encode service level, variable-width corridor packing, `=` termini, one-way arrows, 3-panel `tph` footer. |
| **True-geography regional / main-line atlas** (`lat`/`lon`, organic Catmull-Rom curves, locator inset & Limited Express cards) | `geographic_overlay` | `jr_regional`, `uk_mainline_geo` | Equirectangular `cos(lat)` projection over landmass/water polygons with optional smooth organic curves (`smooth_curve: true`), British Rail double-arrow emblem + stacked uppercase title (`br_emblem: true`), mini region locator inset (`inset_locator`), or JR regional station badges & Limited Express cards. |

If the user has not specified whether they want **lines & stations only**, **service stopping patterns (Local/Rapid/Express)**, or **service frequency (`tph`)**, ask briefly before building large datasets.

---

### Step 2: Gather & Verify Live Transit Data (Official Websites + Open Data)

**Never rely on pretraining memory alone** for real-world train services — timetable revisions (`ダイヤ改正`, UK May/Dec timetable changes) and newly opened stations (e.g., *Cambridge South*, *Brent Cross West*, *Minoh-Kayano*) regularly alter stopping patterns and frequencies.

- **Real-world line, operator, or region**: Always verify live data in this priority order (detailed endpoints & recipes in [Data Research Playbook](./references/data-research-playbook.md)):
  1. **GTFS / NeTEx Open Data Feeds**: If a local or downloadable GTFS `.zip` / directory is available, run [`gtfs_extract.py`](./scripts/gtfs_extract.py) (`python3 <path/to/skill>/scripts/gtfs_extract.py <feed.zip> --route "<name>"`) to cluster exact stopping patterns, trip counts, official hex colors, and coordinates deterministically.
  2. **Public Transit Open-Data APIs**: Use [`fetch_transit_data.py`](./scripts/fetch_transit_data.py) (`tfl --lines northern victoria --auto-layout` or `osm --relations <id> --auto-layout`) to pull live station sequences, coordinates, and official hex colors from the zero-key TfL Unified API or OpenStreetMap Overpass API into a ready-to-edit `.route-map.json`, or run [`layout_network.py`](./scripts/layout_network.py) to snap `lat`/`lon` specs onto an octilinear schematic grid with optional Beck-style fish-eye core expansion.
  3. **Official Operator Websites & Timetable PDFs**: Search and fetch the operator's current route map (`路線図・停車駅ご案内`) and timetable tables (e.g., `thameslinkrailway.com`, `nationalrail.co.uk`, `jreast.co.jp`, `westjr.co.jp`, `jr-central.co.jp`, `tokyometro.jp`, `osakametro.co.jp`, `hankyu.co.jp`, `nankai.co.jp`) to confirm exact Express/Rapid/Local stops, peak-only extensions, conditional stops (`○`), station codes (`JY17`, `M16`, `NK32`, `STP`), and official hex colors ([Style Catalog](./references/style-catalog.md)).
- **Custom or fictional system**: Design coherent station codes, distinct high-contrast line/service hex colors, and balanced schematic grid coordinates (`x`, `y` integer or half-integer steps where `0°`, `45°`, and `90°` alignments are favored).

---

### Step 3: Author & Validate `<name>.route-map.json`

1. Read [Schema Reference](./references/schema.md) (and inspect the closest template in [`examples/`](./examples/)) to construct `<name>.route-map.json`.
2. Save `<name>.route-map.json` alongside the target output files so the user retains an editable source specification.
3. Run the deterministic validator before rendering:

```bash
python3 <path/to/skill>/scripts/validate_spec.py <name>.route-map.json
```

Fix all reported errors (unknown station IDs in `stops` or `lines`, invalid hex colors, missing coordinates) and review any coordinate-overlap warnings.

---

### Step 4: Render SVG, Interactive HTML, PDF, and High-DPI PNG

Run [`render_route_map.py`](./scripts/render_route_map.py):

```bash
# Generate all 4 outputs (.svg, .html, .png, .pdf) + overlap diagnostics in one step:
python3 <path/to/skill>/scripts/render_route_map.py <name>.route-map.json --all --check-overlaps

# Generate image-only high-DPI PNG (ideal for photo-to-map requests; optional --aspect framing):
python3 <path/to/skill>/scripts/render_route_map.py <name>.route-map.json \
  --image-only --png <name>.png --scale 2.5 --aspect portrait --check-overlaps

# Or select specific outputs / override preset or PNG retina scale:
python3 <path/to/skill>/scripts/render_route_map.py <name>.route-map.json \
  --svg <name>.svg \
  --html <name>.html \
  --png <name>.png \
  --pdf <name>.pdf \
  --scale 2.0
```

All scripts use **100% Python 3 standard library** (zero `pip install` required). [`export_map.py`](./scripts/export_map.py) automatically uses `resvg`, `rsvg-convert`, `inkscape`, headless Chrome/Chromium/Edge/Brave, or macOS `qlmanage` for vector PDF and retina PNG generation.

---

### Step 5: Mandatory Visual Cartographic QA

Always inspect the rendered `.png` (or `.pdf`) visually with `read_file` before presenting results to the user. Check every item below:

1. **Zero text collisions**: No station label overlaps another station label, track line, interchange capsule, or legend border. Fix tight spots by setting explicit `label_pos` (`"N"`, `"NE"`, `"E"`, `"SE"`, `"S"`, `"SW"`, `"W"`, `"NW"`, `"angle_ne"`, `"angle_se"`) or increasing `grid_size` / `station_pitch`.
2. **Clean octilinear geometry**: Network corridors run strictly at `0°`, `45°`, or `90°` with smooth concentric corner arcs. Add `"waypoints": {"stationA->stationB": [[x, y]]}` wherever an auto-routed knee crosses another line awkwardly.
3. **Accurate stopping & branch semantics**:
   - In `vertical_corridor`: verify through-running services curve smoothly onto branches while trunk-only services continue straight, and conditional stops (`○`) have an explanatory `meta.conditional_note`.
   - In `horizontal_strip`: verify skipping services pass cleanly through open gaps in split station pillars while stopping services are covered by white pillar islands.
   - In `frequency_network`: verify `tph` stroke widths reflect branch splitting accurately (using per-branch `segments` on lines that divide).
4. Re-run `render_route_map.py` after any layout adjustment and re-verify the updated PNG.

---

## Bundled References & Examples

- **[Schema Reference](./references/schema.md)** & **[JSON Schema](./references/route-map.schema.json)** — Complete JSON structure and IDE-validatable schema for `meta`, `style`, `layout`, `stations` (including `step_free`/`facilities`), `services`, `branches`, `lines` (including `loop`/`loop_direction`), `context_lines`, `transfer_clusters`, `zones`, `water_bodies`, `annotations`, and `service_cards`.
- **[Style Catalog & Official Palettes](./references/style-catalog.md)** — Cartographic rules and official hex color / numbering tables for all 16 Japanese Major Private Railways, all 6 JR passenger companies, Tokyo Metro, Toei Subway, Osaka Metro, and 10 international transit systems.
- **[Photo-to-Map Guide](./references/photo-to-map-guide.md)** — Playbook for digitizing, translating, or style-transferring attached station photos, screenshots, and PDFs into clean high-DPI PNGs.
- **[Data Research Playbook](./references/data-research-playbook.md)** — Best practices for sourcing accurate station lists, stopping patterns, through-services, and train frequencies.
- **[Runnable Examples](./examples/)** — Seventeen complete `.route-map.json` reference specs covering every layout engine.
