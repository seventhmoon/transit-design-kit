<p align="center">
  <img src="assets/logo.svg" width="108" height="108" alt="Rail &amp; Transit Route Map Designer Logo">
</p>

<h1 align="center">Rail &amp; Transit Route Map Designer</h1>

<p align="center">
  <strong>An open-source AI agent skill &amp; zero-dependency vector cartography engine for railway, subway, and transit route maps.</strong><br>
  Service stopping-pattern diagrams (Nankai · Hankyu · In-Car LCD) · Topological network schematics (JR Group · Tokyo Metro · Toei · Osaka Metro) · Frequency-encoded (<code>tph</code>) maps (London / Beck) · Geographic rail overlays
</p>

---

## Why This Skill Exists

Not all train route maps answer the same question:
- A **regional or metro network map** (*JR West, Tokyo Metro + Toei Subway, Osaka Metro*) shows lines, line letters, station numbers, fare/IC zones, and transfer hubs — **without** showing whether Rapid or Limited Express trains skip your station.
- A **corridor stopping-pattern diagram** (*Nankai vertical dot matrix, Hankyu horizontal split-pillar strip*) separates `Local`, `Semi-Express`, `Rapid`, `Express`, `Commuter Ltd. Exp.`, and named `Limited Express` liners into parallel colored/patterned bands so riders see every stop (`●`), conditional stop (`○`), skipped station, and through-running branch at a glance.
- A **frequency network schematic** (*London Frequency Map*) encodes real off-peak waiting times directly into **stroke width (`1 tph` to `24+ tph`)**, dashes for peak/irregular routes, one-way loop arrows, and major termini (`=`).

LLMs asked to hand-write raw `<svg>` coordinates for 40+ stations, concentric 45°/90° parallel line bends, or Hankyu split-pillar station boxes almost always produce misaligned curves and overlapping labels. **`rail-route-map`** combines an agent research & cartographic QA workflow with a **100% Python 3 stdlib deterministic SVG + Interactive HTML compiler** (zero `pip install` required).

- **[Open-Data &amp; GTFS Integration](skills/rail-route-map/references/data-research-playbook.md)** — Bundled zero-dependency [`gtfs_extract.py`](skills/rail-route-map/scripts/gtfs_extract.py) + live TfL/ODPT/OSM open-data playbook so maps use current timetables and newly opened stations rather than stale memory.

---

## Output Formats

Every map can be emitted in four synchronized formats:
1. **Clean Editable Vector SVG (`.svg`)** — Grouped semantic layers (`layer-backdrop`, `layer-zones`, `layer-context`, `layer-tracks`, `layer-interchanges`, `layer-stations`, `layer-labels`, `layer-callouts`, `layer-legend`) ready for Illustrator, Figma, Inkscape, or print.
2. **Vector PDF & Retina PNG (`.pdf`, `.png`)** — Auto-exported via local headless Chrome/Chromium/Edge/Brave, `resvg`, `rsvg-convert`, Inkscape, or macOS QuickLook.
3. **Standalone Interactive HTML Viewer (`.html`)** — Zero-CDN offline single-file app with cursor-centered pan/zoom, instant station/code search, hover station inspector cards, and **clickable line / service-tier highlight pills**.
4. **Declarative Transit Data Spec (`.route-map.json`)** — Validated, human-editable JSON source stored alongside rendered maps for effortless updates or style switching.

---

## 9 Layout Engines &amp; 37 Operator Presets

| Layout Engine (`layout.type`) | Built-in Presets (`style.preset`) | Best For &amp; Signature Cartography |
| :--- | :--- | :--- |
| **`urban_corridor`** | `tokyo_metro_corridor` | Urban planning &amp; single-line geographic corridor sheet: editorial masthead + top-right **double-ring route medallion (`M / 6.5`)**, **smooth Catmull-Rom cubic Bézier double-cased hero spline** over desaturated city parks, rivers/bays, arterial roads (`環七通り`, `山手通り`), and alternating-tick existing railways, with circular station-code rings, flanking bilingual labels, inline transfer chips, and a floating bottom-left legend card. |
| **`dual_spine`** | `taoyuan_airport_mrt` | Badge-centered Express/Commuter dual-track poster: **wide stadium pills (`A1`, `A3`, `A8`, `A12`, `A13`)** span across both tracks while **compact pills (`A2`, `A4`…)** sit only on the Commuter track so Express bypasses cleanly; ghosted `under_construction` stations (`A14`, `A23`); split quadrilingual names; facility chips (`Check-in`, `TAX`, `Nursing`); dotted-leader airport/rail transfer badges (`✈ T1`, `HSR`, `R`, `BL`). |
| **`platform_guide`** | `jr_east_platform` | JR East platform pillar guide: platform number banner (`1·2`), origin-centric `当駅` highlight + arrow, **cumulative travel-minute stop circles** (`38`, `69`, `84`), **45° split-and-rejoin parallel corridors** (framing a center loop like Yamanote), full-width dark hub bars, thin companion transfer lines, and bottom tail splits. |
| **`vertical_corridor`** | `nankai`, `odakyu`, `keisei`, `keikyu`, `meitetsu`, `nishitetsu` | Parallel vertical service bands, solid `●` &amp; conditional `○` stop markers, circular station-code rings (`NK01`), concentric 90°-curved merging &amp; diverging branches, cable-car hatching, right-hand transfer hairlines. |
| **`horizontal_strip`** | `hankyu`, `keihan`, `hanshin`, `keio`, `tobu`, `seibu`, `sotetsu` | Stacked horizontal service bars (`solid`, `pinstripe`, `dotted_center`, `chevron_left`/`right`) with vertical **split-pillar station boxes** that physically span stopping services and gap cleanly over passing services. |
| **`in_car_lcd`** | `in_car_lcd` | Single-line over-door / in-car LCD strip with dark header banner, sequential station badges (`G01`), inter-station travel minutes, angled bilingual names, and colored transfer chips below. |
| **`octilinear_network`** | **JR &amp; Japan**: `jr_west`, `jr_east`, `jr_central`, `tokyo_subway`, `tokyo_metro`, `toei_subway`, `osaka_metro`, `tokyu`, `kintetsu`<br>**International**: `tfl_tube`, `nyc_subway`, `paris_metro`, `berlin_sbahn`, `hk_mtr`, `taipei_mrt`, `singapore_mrt`, `seoul_metro`, `sbb_swiss` | `0°/45°/90°` octilinear geometry with concentric corner fillets, auto-bundled shared corridors, **optional 2D per-service stopping patterns (`●` stop / `◎` peak / unbroken skip)**, Shinkansen sleeper tracks, dark hub capsules (`TYO`, `STP`), solid/dashed transfer frames, water &amp; IC/fare zones. |
| **`frequency_network`** | `london_frequency` | Beck octilinear schematic scaling track width by trains per hour (`1 tph` → `24+ tph`), variable-width parallel ribbon packing, `=` termini, one-way arrows, and 3-panel Key + Frequency Staircase + Operators footer. |
| **`geographic_overlay`** | `jr_regional` | Equirectangular `cos(lat)` geographic projection over landmass/coastline polygons with regional badges (`JR Hokkaido`, `JR Kyushu`, `JR Shikoku`) and Limited Express travel-time callout cards. |

Covers **all 16 Major Japanese Private Railways (`大手私鉄`)**, all **6 JR passenger companies**, **Tokyo / Toei / Osaka Subways**, and **10 iconic international transit systems** (London TfL Frequency &amp; Beck Tube, NYC MTA, Paris RATP, Berlin U/S-Bahn, Hong Kong MTR, Taipei MRT, Singapore MRT, Seoul Metro, and Swiss SBB).

---

## Preview Gallery

### 1. Badge-Centered Express/Local Dual Spine (`taoyuan_airport_mrt` preset) &amp; Platform Travel-Time Guide (`jr_east_platform` preset)
<p align="center">
  <img src="assets/previews/taoyuan-airport-mrt.svg" width="660" alt="Taoyuan Airport MRT Badge-Centered Dual-Spine Route Map Preview">
</p>
<p align="center">
  <img src="assets/previews/jr-east-kumagaya-platform.svg" width="620" alt="JR East Kumagaya Platform Takasaki Line Travel-Time & Stopping Guide Preview">
</p>
<p align="center">
  <img src="assets/previews/mill-hill-east-northern.svg" width="620" alt="Northern Line Trains from Mill Hill East Platform Guide Preview">
</p>

### 2. Vertical Corridor Stopping-Pattern Matrix (`nankai` preset)
<p align="center">
  <img src="assets/previews/nankai-airport-corridor.svg" width="680" alt="Nankai Vertical Corridor Stopping Map Preview">
</p>
<p align="center">
  <img src="assets/previews/elizabeth-line-nankai.svg" width="680" alt="Elizabeth Line Stopping Patterns in Nankai Style Preview">
</p>

### 2. Horizontal Split-Pillar &amp; Dot-Matrix Stopping Strips (`hankyu` &amp; `hanshin` presets)
<p align="center">
  <img src="assets/previews/hankyu-kobe-strip.svg" width="860" alt="Hankyu Horizontal Split-Pillar Stopping Strip Preview">
</p>
<p align="center">
  <img src="assets/previews/hanshin-main-strip.svg" width="880" alt="Hanshin Main Line Horizontal Dot-Matrix Stopping Strip Preview">
</p>

### 3. Frequency-Encoded Octilinear Network (`london_frequency` preset)
<p align="center">
  <img src="assets/previews/london-central-frequency.svg" width="860" alt="London Frequency Network Map Preview">
</p>

### 4. Regional Topological &amp; 2D Stopping-Pattern Networks (`jr_west` preset)
<p align="center">
  <img src="assets/previews/london-overground-jr-west.svg" width="880" alt="London Overground All 6 Named Lines in JR West Style Preview">
</p>
<p align="center">
  <img src="assets/previews/thameslink-jr-stopping.svg" width="880" alt="Thameslink JR-Style 2D Stopping-Pattern Network Map Preview">
</p>
<p align="center">
  <img src="assets/previews/jr-west-kinki-network.svg" width="860" alt="JR West Kinki Urban Network Preview">
</p>
<p align="center">
  <img src="assets/previews/jr-central-nagoya-network.svg" width="880" alt="JR Central Nagoya &amp; Tokaido Network Preview">
</p>
<p align="center">
  <img src="assets/previews/kintetsu-limited-express.svg" width="880" alt="Kintetsu Limited Express 2D Stopping-Pattern Network Preview">
</p>

### 5. Orthogonal Urban Subway Grid (`osaka_metro` preset)
<p align="center">
  <img src="assets/previews/osaka-metro-grid.svg" width="860" alt="Osaka Metro Grid Route Map Preview">
</p>

### 6. Urban Planning Geographic Corridor (`tokyo_metro_corridor`), In-Car LCD (`in_car_lcd`) &amp; Regional Overlay (`jr_regional`)
<p align="center">
  <img src="assets/previews/tokyo-metro-65-corridor.svg" width="680" alt="Tokyo Metro 6.5 Line Urban Planning Geographic Corridor Preview">
</p>
<p align="center">
  <img src="assets/previews/tokyo-ginza-lcd.svg" width="860" alt="Tokyo Metro Ginza Line In-Car LCD Strip Preview">
</p>
<p align="center">
  <img src="assets/previews/jr-hokkaido-regional.svg" width="860" alt="JR Hokkaido Regional Geographic Overlay Preview">
</p>

---

## Installation

### Universal Agent Skills CLI (`npx skills` — Claude Code, Codex, Cursor, Gemini CLI, Antigravity)

```bash
npx skills add seventhmoon/rail-route-map
```

### Antigravity Plugin (`agy`)

```bash
agy plugin install https://github.com/seventhmoon/rail-route-map
```

Or clone and symlink locally for live editing:

```bash
git clone https://github.com/seventhmoon/rail-route-map.git
ln -s "$(pwd)/rail-route-map" ~/.gemini/config/plugins/rail-route-map
```

---

## Example Prompts

- *"Draw a Hankyu-style horizontal split-pillar stopping pattern map for the Keihan Main Line (Yodoyabashi to Demachiyanagi) in bilingual Japanese & English, and export SVG, PDF, PNG, and interactive HTML."*
- *"Create a Nankai-style vertical stopping-pattern diagram for the Odakyu Odawara & Enoshima Lines showing Local, Express, Rapid Express, and Romancecar stops."*
- *"Draw a London-style weekday off-peak frequency (`tph`) route map for the Hong Kong MTR urban lines."*
- *"Generate an Osaka Metro style orthogonal subway map for a fictional 5-line city metro with station numbers, river backdrop, and an out-of-gate central transfer hub."*
- *"Draw a JR East style route map of the Yamanote Loop, Chuo Rapid, Chuo-Sobu Local, and Keihin-Tohoku lines with 3-letter hub codes (`TYO`, `SJK`, `SBY`, `IKB`, `UEN`)."*

---

## Standalone CLI Usage

All tools live under `skills/rail-route-map/scripts/` and require only Python 3.9+ standard library:

```bash
# 0. (Optional) Extract routes & clustered Express/Local stopping patterns from an official GTFS .zip feed
python3 skills/rail-route-map/scripts/gtfs_extract.py /path/to/gtfs.zip --route "Thameslink"

# 1. Validate a .route-map.json specification
python3 skills/rail-route-map/scripts/validate_spec.py \
  skills/rail-route-map/examples/hankyu-kobe-strip.route-map.json

# 2. Render SVG + Interactive HTML + 2x Retina PNG + Vector PDF in one command
python3 skills/rail-route-map/scripts/render_route_map.py \
  skills/rail-route-map/examples/london-central-frequency.route-map.json \
  --all --scale 2.0

# 3. Re-render an existing network spec under a different operator preset
python3 skills/rail-route-map/scripts/render_route_map.py \
  skills/rail-route-map/examples/jr-west-kinki-network.route-map.json \
  --preset jr_central --svg /tmp/kinki-central-style.svg
```

---

## Repository Structure

```text
rail-route-map/
├── plugin.json                                     # Antigravity plugin manifest
├── assets/
│   ├── logo.svg                                    # Plugin / repository vector icon
│   └── previews/                                   # Rendered SVG showcase gallery
└── skills/
    └── rail-route-map/
        ├── SKILL.md                                # Core agent workflow & QA checklist
        ├── scripts/
        │   ├── render_route_map.py                 # Main SVG + HTML + PDF/PNG compiler CLI
        │   ├── validate_spec.py                    # Schema & topology validator CLI
        │   ├── export_map.py                       # Zero-pip PDF & high-DPI PNG exporter
        │   ├── gtfs_extract.py                     # Zero-pip GTFS .zip stopping-pattern extractor
        │   └── lib/                                # Modular layout engines & presets
        ├── references/
        │   ├── schema.md                           # Full .route-map.json specification
        │   ├── style-catalog.md                    # Cartographic rules & official hex palettes
        │   └── data-research-playbook.md           # Live open-data & transit accuracy checklist
        └── examples/                               # 17 runnable showcase specifications
```

---

## License

Released under the [MIT License](LICENSE).
