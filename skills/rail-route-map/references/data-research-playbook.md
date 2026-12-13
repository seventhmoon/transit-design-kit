# Transit Data Research & Live Open-Data Playbook

When a user asks for a route map of a real-world railway line, operator, or metropolitan region without providing raw station/service JSON, **always verify against official operator websites and open transit data feeds**. Never rely solely on model pretraining weights — railway timetables revise 1–2 times per year (`ダイヤ改正` every March in Japan; May & December National Rail timetable changes in the UK/Europe), new infill stations open (*Cambridge South*, *Brent Cross West*, *Minoh-Kayano*, *Beaulieu Park*), and service tiers get renamed or merged.

---

## 0. Authoritative Source Hierarchy (Check in This Order)

### Tier 1: GTFS Feeds via Bundled `gtfs_extract.py` (Deterministic)
Whenever the user provides a GTFS `.zip`/folder — or an official open-data GTFS zip can be downloaded cleanly via `curl` (from Mobility Database `mobilitydatabase.org`, `gtfs.de`, `transport.data.gouv.fr`, `opentransportdata.swiss`, `transit.land`, US agency portals, or Japanese GTFS-JP open feeds) — extract exact stop sequences and distinct stopping patterns with zero external packages:

```bash
# List matching routes & official hex colors in a GTFS feed:
python3 <skill>/scripts/gtfs_extract.py /path/to/gtfs.zip

# Extract ordered stations + clustered Express/Semi-Fast/Local stopping patterns for a route:
python3 <skill>/scripts/gtfs_extract.py /path/to/gtfs.zip --route "Thameslink" --max-patterns 10
```

### Tier 2: Zero-Key Public Open-Data APIs & Machine-Readable Portals
Query official open APIs directly before scraping HTML:
- **United Kingdom (London, Elizabeth Line, Overground, DLR, Tram, Thameslink)**:
  - **TfL Unified Open Data API** (no API key required for low-volume GET):
    `curl -sL "https://api.tfl.gov.uk/Line/<line-id>/Route/Sequence/all"` (e.g., `thameslink`, `elizabeth`, `victoria`, `piccadilly`, `dlr`, `mildmay`). Returns exact ordered `naptanIds`, station coordinates, and every active route branch!
  - Cross-check National Rail 3-letter CRS codes (`STP`, `ZFD`, `BFR`, `LBG`, `ECR`, `GTW`, `BTN`) and exact fast/semi-fast skip-stop patterns against official TOC timetable PDFs/tables (e.g., `timetables.thameslinkrailway.com`, `nationalrail.co.uk`) and structured MediaWiki timetable tables (`en.wikipedia.org/w/api.php?action=parse&page=<Line>&prop=wikitext&format=json`) citing current timetable tables.
- **Japan (JR Group, Private Railways, Metro/Toei/Municipal Subways)**:
  - Official operator `路線図・停車駅ご案内` (Route & Stopping-Station Guide) PDFs/PNGs on `jreast.co.jp`, `westjr.co.jp`, `jr-central.co.jp`, `jrkyushu.co.jp`, `jrhokkaido.co.jp`, `jr-shikoku.co.jp`, `tokyometro.jp`, `kotsu.metro.tokyo.jp`, `subway.osakametro.co.jp`, `hankyu.co.jp`, `nankai.co.jp`, `keihan.co.jp`, `kintetsu.co.jp`, `odakyu.jp`, `tokyu.co.jp`.
  - **ODPT (`odpt.org`)** / **GTFS-JP** / **MLIT National Land Numerical Information (`nlftp.mlit.go.jp`)** when open feeds or user API keys are configured.
- **Hong Kong / Singapore / Taiwan**:
  - Hong Kong MTR open CSVs on `data.gov.hk` (`mtr_lines_and_stations.csv`).
- **Europe & Global Fallback**:
  - National GTFS/NeTEx portals (`transport.data.gouv.fr`, `gtfs.de`, `opentransportdata.swiss`, `ndovloket.nl`).
  - **OpenStreetMap Overpass API** (`relation["type"="route"]["route"~"train|subway|light_rail"]`) for physical station sequences and coordinates (note: always verify Express vs. Local skip-stop rules against the operator's current timetable, as OSM relations sometimes group only physical infrastructure).

> **Guardrail:** If an operator webpage is behind a CAPTCHA or anti-bot gate (e.g., Imperva/Cloudflare challenge), never attempt to bypass it — immediately pivot to an official open-data API, GTFS feed, or alternate public timetable source.

---

## 1. Verify the Requested Time Period & Service Regime

Stopping patterns and train frequencies vary substantially by time of day and timetable revision (`ダイヤ改正`):
- **Default to Weekday Off-Peak / Daytime (`平日日中`)** unless the user asks for Rush Hour / Peak (`朝夕ラッシュ`) or All-Service Composite (showing every service class operated across the full timetable, as on Japanese in-car/website route diagrams like Nankai and Hankyu).
- State the service regime clearly in `meta.subtitle` (e.g., `"Weekday Off-Peak · December 2026"` or `"All Service Types · Stopping Pattern Diagram"`).

---

## 2. Collect Authoritative Station Metadata

For every station in scope, verify:
1. **Exact sequential order** along the trunk and every branch (watch out for skipped station numbers! For example, Nankai Main Line skips `NK02` and `NK04` on Nankai Main trains because `Imamiyaebisu NK02` and `Haginochaya NK04` only have platforms on the parallel Koya Line tracks, and Hankyu Kobe/Takarazuka vs. Kyoto lines skip `HK02` Nakatsu on Kyoto Line tracks because Kyoto Line has no platforms there!).
2. **Official station code(s)**: e.g., `NK01`, `HK06`, `G01`, `M16`, `JY17`, `CA68`. At multi-line subway interchanges (Tokyo Metro / Toei / Osaka Metro), populate `codes` with each visiting line's exact code and color.
3. **Language / Romanization preference**:
   - Follow the user's requested language(s) (e.g., English-only, Japanese-only, Bilingual Kanji + English, Traditional Chinese + Japanese).
   - Use official operator Hepburn romanization (`Shin-Imamiya`, `Ōsaka-Umeda`, `Nishinomiya-Kitaguchi`, `Tengachaya`).

---

## 3. Distinguish Common Service-Stopping Edge Cases

When building `vertical_corridor` or `horizontal_strip` maps:
- **Variant / Sub-class Stops (`"conditional"`)**:
  - Examples: Nankai `rapi:t α` (skips Sakai & Kishiwada) vs. `rapi:t β` (stops at Sakai & Kishiwada); seasonal sightseeing stops; weekend-only stops; or part-day stops.
  - Encode these as `"conditional"` (`○`) and explain the exact rule in `meta.conditional_note`.
- **One-way Peak Services**:
  - Example: Hankyu Kobe/Takarazuka morning inbound-only Semi-Express (`準急`) or Commuter Express.
  - In `horizontal_strip`, set `"pattern": "chevron_left"` (or `"chevron_right"`) to indicate one-way operation just like official Japanese door-header strips.
- **Through-Running Partner Operators (`直通運転`)**:
  - Examples: Hankyu Kyoto/Senri Line ↔ Osaka Metro Sakaisuji Line (`Tenjimbashisuji 6-chome K11`); Hankyu Kobe Line ↔ Kobe Kosoku Line (`HS35–HS36`); Osaka Metro Midosuji Line ↔ Kita-Osaka Kyuko (`Esaka M11`); Tokyo Metro Fukutoshin Line ↔ Tokyu Toyoko / Tobu Tojo / Seibu Ikebukuro.
  - Include key through-running boundary hubs or set `"muted": true` on partner-operator station pillars in `horizontal_strip`.

---

## 4. Designing Clean Schematic Grid Coordinates (`octilinear_network` & `frequency_network`)

When assigning `(x, y)` coordinates for schematic network maps:
1. **Anchor Major Geographic Spines First**:
   - Place the primary river, bay coastline, or loop line first (e.g., JR Yamanote / Osaka Loop stadium ring, Osaka Metro Midosuji vertical spine at `x = 6`, or London River Thames horizontal/45° ribbon).
2. **Enforce Octilinear Deltas (`0°`, `45°`, `90°`)**:
   - Between adjacent stations `(x1, y1)` and `(x2, y2)` on a straight corridor, keep either `y1 == y2` (horizontal), `x1 == x2` (vertical), or `|x2 - x1| == |y2 - y1|` (exact `45°` diagonal).
   - When a line needs to bend between two stations, add an intermediate octilinear knee in `"waypoints": { "stA->stB": [[kx, ky]] }` so you control the exact bend location.
3. **Expand Dense Central Cores, Compress Outer Suburbs**:
   - Just like Harry Beck's London Underground diagram and the JR West / Tokyo Subway maps, allocate `1.5–2.0` grid units between crowded downtown interchanges so station capsules and bilingual names breathe comfortably, and `0.8–1.0` grid units between outer suburban stops.
4. **Split Trunk vs. Branch Frequencies (`frequency_network`)**:
   - When a trunk of `16 tph` divides into two `8 tph` branches, define the line using `"segments"` with per-segment `"tph"` values so the rendered stroke width visibly steps down after the junction.
