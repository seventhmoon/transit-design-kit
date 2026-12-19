# Transit Design Kit (`transit-design-kit`)

> **Zero-dependency AI Agent Skill Suite & Vector Publishing Engine for Railway, Metro, Subway, and Transit Graphics.**

`transit-design-kit` unifies **`rail-route-map`** and **`rail-timetable`** into one cohesive open-source toolkit—producing publication-grade **SVG**, **vector PDF**, **high-DPI PNG**, **offline interactive HTML**, and **editable JSON** specs using **100% Python 3 standard library** (zero `pip install`).

---

## Included Skills

| Skill | What It Builds | Engines & Presets | Key Capabilities |
| :--- | :--- | :--- | :--- |
| **[`rail-route-map`](./skills/rail-route-map/SKILL.md)** | Network schematics, stopping-pattern corridors (`●`/`○`/skip), frequency (`tph`) maps, platform travel-time guides, airport dual-spines, urban-planning corridor sheets | **9 layout engines · 37 presets** (all 16 Japanese Major Private Railways, all 6 JR companies, Tokyo/Osaka/Taoyuan/Taipei/HK/Singapore/Seoul, London TfL/Beck, NYC, Paris, Berlin, Swiss SBB) | Exact miter-line parallel bundling, circular loops (`↻`/`↺`), facility pictograms (`♿`/✈/HSR), lat/lon → octilinear auto-layout, live TfL & OSM Overpass fetchers, interactive HTML journey highlighter |
| **[`rail-timetable`](./skills/rail-timetable/SKILL.md)** | Station wall timetables (`駅時刻表`), dual Weekday/Holiday posters, *Jikokuhyo* train tables (`列車時刻表`), graphical *Dia* stringlines (`ダイヤグラム`), DB/SBB *Abfahrtsplan*, *Netzgrafik*, Last-Train trees (`終電案内図`), LED/Solari boards | **9 timetable engines · 39 presets** (Japanese JR/Private/Subway, DB, SBB, TfL, HK MTR, Solari split-flap) | Authentic micro-typography (`特踊`, `[36]`, `ﾚ`), GTFS 6-mode extractor, photo strip slicer (`slice_photo.py`), `--strict --a11y` WCAG contrast validator |

### Cross-Skill Workflows
- **Bidirectional Spec Bridge (`bridge_timetable.py`):** Derive stopping-pattern & cumulative travel-minute `.route-map.json` specs directly from `.timetable.json` (`from-timetable`), or scaffold synchronized `.timetable.json` files from `.route-map.json` (`to-timetable`).
- **Unified Station Pillar Poster & Linked HTML Hub (`compose_station_poster.py`):** Combine a rendered timetable SVG and route-map SVG into one print-ready Station Pillar Poster (`.svg`/`.png`/`.pdf`) and a two-pane interactive HTML hub with cross-highlighting between departures and calling stations.
- **Photo-to-Image Workflow (`--image-only` & `--aspect`):** Slice dense station-board photos with `slice_photo.py`, cross-verify against official data, and emit clean PNG-only outputs framed to `portrait`, `landscape`, `poster`, or `W:H`.

---

## Quick Installation

### Install via `npx skills` (Claude Code, Codex, Cursor, Antigravity, etc.)
```bash
# Install the entire Transit Design Kit suite:
npx skills add seventhmoon/transit-design-kit

# Or install a single skill:
npx skills add seventhmoon/transit-design-kit --skill rail-route-map
npx skills add seventhmoon/transit-design-kit --skill rail-timetable
```

### Install as an Antigravity Plugin
```bash
agy plugin install https://github.com/seventhmoon/transit-design-kit
```

---

## CLI Quick Start

### 1. Render a Route Map
```bash
# Validate (with WCAG contrast check) & render SVG + HTML + PNG + PDF:
python3 skills/rail-route-map/scripts/validate_spec.py --strict --a11y skills/rail-route-map/examples/jr-west-kinki-network.route-map.json
python3 skills/rail-route-map/scripts/render_route_map.py skills/rail-route-map/examples/jr-west-kinki-network.route-map.json --all --check-overlaps

# Photo-to-image PNG-only export with aspect framing:
python3 skills/rail-route-map/scripts/render_route_map.py my-map.route-map.json --image-only --png my-map.png --scale 2.5 --aspect portrait

# Fetch live data from TfL Unified API or OSM Overpass and auto-snap to an octilinear grid:
python3 skills/rail-route-map/scripts/fetch_transit_data.py tfl --lines northern victoria --auto-layout -o london.route-map.json
```

### 2. Render a Timetable
```bash
python3 skills/rail-timetable/scripts/validate_timetable.py --strict --a11y skills/rail-timetable/examples/hankyu-umeda-dual-poster.timetable.json
python3 skills/rail-timetable/scripts/render_timetable.py skills/rail-timetable/examples/hankyu-umeda-dual-poster.timetable.json --all --scale 2.0
```

### 3. Bridge & Compose a Unified Station Pillar Poster
```bash
# Derive a stopping-pattern route map from a Jikokuhyo timetable:
python3 skills/rail-route-map/scripts/bridge_timetable.py from-timetable \
  skills/rail-timetable/examples/tokaido-odoriko-jikokuhyo.timetable.json \
  -o tokaido-derived.route-map.json --layout vertical_corridor

# Combine a timetable SVG and route-map SVG into one poster + linked interactive HTML hub:
python3 skills/rail-route-map/scripts/compose_station_poster.py \
  --timetable-svg station.timetable.svg \
  --routemap-svg station.route-map.svg \
  --title "Station Guide — Timetable & Route Map" \
  --png station-poster.png --html station-hub.html
```

---

## Visual Preview Gallery

### Route Maps (`rail-route-map`)
| JR West Kinki Stopping Network | Nankai Vertical Corridor | Hankyu Horizontal Split-Pillar |
| :---: | :---: | :---: |
| ![JR West](./assets/previews/jr-west-kinki-network.svg) | ![Nankai](./assets/previews/nankai-main-corridor.svg) | ![Hankyu](./assets/previews/hankyu-kyoto-strip.svg) |

| London Central Frequency (`tph`) | Taoyuan Airport MRT Dual Spine | Tokyo Metro 6.5 Urban Corridor |
| :---: | :---: | :---: |
| ![London Frequency](./assets/previews/london-central-frequency.svg) | ![Taoyuan MRT](./assets/previews/taoyuan-airport-mrt.svg) | ![Tokyo Metro 6.5](./assets/previews/tokyo-metro-65-corridor.svg) |

### Timetables (`rail-timetable`)
| Hankyu Umeda Dual Poster (`駅時刻表`) | Tokaido *Odoriko* Jikokuhyo (`列車時刻表`) | Odakyu Morning Overtake *Dia* (`ダイヤグラム`) |
| :---: | :---: | :---: |
| ![Hankyu Timetable](./assets/previews/hankyu-umeda-dual-poster.svg) | ![Tokaido Jikokuhyo](./assets/previews/tokaido-odoriko-jikokuhyo.svg) | ![Odakyu Dia](./assets/previews/odakyu-morning-overtake-dia.svg) |

| Swiss SBB *Netzgrafik* | DB Frankfurt *Abfahrtsplan* | JR Shinjuku Last-Train Tree (`終電案内図`) |
| :---: | :---: | :---: |
| ![SBB Netzgrafik](./assets/previews/sbb-zurich-netzgrafik.svg) | ![DB Abfahrtsplan](./assets/previews/db-frankfurt-abfahrt.svg) | ![JR Last Train](./assets/previews/jr-shinjuku-last-train.svg) |

---

## Repository Layout

```text
transit-design-kit/
├── plugin.json                         # Unified Antigravity plugin manifest (v1.0.0)
├── skills/
│   ├── rail-route-map/                 # 9 route-map engines, 37 presets, 17 examples, JSON Schema
│   └── rail-timetable/                 # 9 timetable engines, 39 presets, 13 examples, JSON Schema
├── assets/previews/                    # 30 strict-XML SVG showcase previews
├── tests/
│   ├── test_route_map.py               # Route-map geometry, security, bridge & regression tests
│   └── test_timetable.py               # Timetable security, photo-slicer & regression tests
└── .github/workflows/ci.yml            # Python 3.10–3.12 automated CI
```

## Development & Testing
```bash
python3 -m unittest discover -s tests -v
```

## License
MIT — see [LICENSE](./LICENSE).
