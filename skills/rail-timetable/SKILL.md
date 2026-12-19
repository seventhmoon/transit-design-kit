---
name: rail-timetable
description: >-
  Designs and renders publication-grade Japanese and international railway, metro, subway,
  and transit timetables in SVG, vector PDF, high-DPI PNG, interactive HTML, and editable
  JSON. Supports 9 timetable layout engines — Station Departure Wall Timetables (駅時刻表),
  Full-Line Train-by-Station Jikokuhyo Tables (列車時刻表), Graphical Train Operation Dia
  (ダイヤグラム), European DB/SBB Abfahrtsplan posters, Metro Headway & First/Last Train
  Cards, Swiss SBB Netzgrafik clockface diagrams, Japanese Last-Train Reachability Trees
  (終電案内図), UK/TfL Pocket Clockface Spines, and Digital LED/Solari Departure Boards
  (発車標) — across 39 authentic Japanese & international presets. Activate whenever the
  user asks to draw, design, generate, format, or export a train, subway, metro, or bus
  timetable, departure board, Jikokuhyo, Netzgrafik, headway card, or train diagram.
---

# Rail & Transit Timetable Designer (`rail-timetable`)

Produce clean, deterministic, typographically authentic railway and transit timetables tailored to the exact **format** (station departure wall matrix, dual Weekday/Holiday poster, line train-by-station *Jikokuhyo*, or graphical *Dia* stringline diagram), **scope** (single station/platform, full corridor, or peak overtake window), and **Japanese railway operator style** requested by the user.

Never hand-write raw SVG coordinates or fragile HTML tables from scratch for multi-hour or multi-train timetables. Always author a structured `.timetable.json` specification, validate it with [`validate_timetable.py`](./scripts/validate_timetable.py), compile it deterministically with [`render_timetable.py`](./scripts/render_timetable.py), and perform a mandatory visual QA pass on the rendered PNG.

---

## Workflow

### Step 1: Select Timetable Format & Operator Preset

Match the user's goal to one of the **9 layout engines** and **39 Japanese & international operator presets** (see [Style Catalog](./references/style-catalog.md) for authentic cell typography and official hex palettes):

| Timetable Goal | `layout.type` | Recommended `style.preset` | Signature Typography & Visual Grammar |
| :--- | :--- | :--- | :--- |
| **Station Departure Timetable (`駅時刻表`) — Single Panel** | `station_matrix` | **JR**: `jr_east`, `jr_central`, `jr_hokkaido`, `jr_shikoku`<br>**Private**: `minatomirai`, `tokyu`, `odakyu`, `keio`, `seibu`, `tobu`, `keisei`, `sotetsu`<br>**Subway**: `tokyo_metro`, `toei_subway`, `osaka_metro`, `yokohama_subway` | **JR East (`cell_layout: "jr_east"`)**: superscript train type (`特踊`, `特湘`), underlined bold minutes + `●`/`◆`/`■` marks, subscript destination (`小`, `平`).<br>**Tokyu / Minatomirai (`cell_layout: "tokyu_mm"`)**: solid colored hour squares (`4`–`24`), condensed numerals, destination above minute (`渋`, `Q渋`), rectangular outlined express boxes (`[36]`), and horizontal `—` passing-train dashes.<br>**Subway (`cell_layout: "subway_ring"`)**: circular/pill station-number badge (`G11`, `M16`) + high-contrast hour blocks. |
| **Dual Weekday + Holiday Station Wall Poster (`平日・土休日並記駅時刻表`)** | `station_matrix` *(with `panels: [weekday, holiday]`)* | `hankyu`, `hanshin`, `jr_west`, `kintetsu`, `nankai`, `keihan`, `keikyu`, `meitetsu`, `jr_kyushu`, `nishitetsu` | Side-by-side **Weekday (`平日`)** and **Saturday/Holiday (`土・休日`)** columns (optional `shared_center_hours: true` central `時` column), solid filled or outlined colored minute capsules (`kansai_filled`), and unified 3-section bottom legend. |
| **Line Train-by-Station Table (`列車時刻表` / *Jikokuhyo*)** | `line_jikokuhyo` | `jtb_jikokuhyo`, `shinkansen`, `jr_east`, `jr_west` | Classic book-style **Trains (columns) × Stations (rows)** table with `営業キロ km`, bilingual station names, automatic `着` (arr) / `発` (dep) sub-rows, train numbers (`3023M`), named liner headers (*Odoriko 3*, *Saphir Odoriko 1*), vector **`ﾚ`** non-stop pass check-hooks, `||` alternate-route marks, and `・・` non-operating dots. |
| **Graphical Train Operation Diagram (`ダイヤグラム` / *Dia*)** | `train_diagram` | `sujishi_dia` | Authentic Japanese *Sujishi* **Time (X) × Distance `km` (Y)** ruling grid (hour / 10-min / 2-min green lines), color/weight-coded diagonal stringlines (`スジ`), horizontal dwell steps showing express overtakes (`緩急接続・待避`), and collision-avoiding rotated train number/name tags. |
| **European Station Departure / Arrival Poster (*Abfahrtsplan*)** | `abfahrtsplan` | `db_abfahrt`, `db_ankunft`, `sbb_abfahrt` | Iconic DB yellow `Abfahrt` / white `Ankunft` and SBB red-header chronological multi-column posters with train badges (`ICE 577`, `EC 113`), intermediate calling-point arrival times, platform numbers, and coach sectors (`A–G`). |
| **High-Frequency Metro Headway & First/Last Train Card** | `headway_card` | `tfl_metro_headway`, `hk_mtr_headway` | Color-coded `05:00–01:00` headway interval timeline bars (`1.9–2.1m AM Peak`, `3.1–3.6m Daytime`) paired with a structured **First & Last Train (`始発・終電`)** summary table per direction. |
| **Swiss Integrated Clockface Diagram (*Netzgrafik*)** | `netzgrafik` | `sbb_netzgrafik` | Hub-and-spoke *Symmetrischer Taktfahrplan* diagram with `:00 / :30` *Knotenbahnhof* hub boxes, frequency-weighted route lines (`1 / 2 / 4 tph`), inline service badges (`IC 1`, `IR 70`), and bold departure / muted arrival clockface minutes at every hub end. |
| **Japanese Concourse Last-Train Reachability Tree (`終電案内図`)** | `last_train_tree` | `jr_last_train` | Dark-navy concourse poster radiating from the origin station into color-coded suburban corridors, showing exact latest departure time pills (`0:25`, `23:45`), arrival times, and distinct visual styling for direct vs. transfer-required (`乗換`) connections. |
| **UK / TfL Pocket Clockface Summary & Journey-Time Spine** | `clockface_spine` | `tfl_pocket` | Two-column commuter pocket guide pairing compact **First / Every-Hour Clockface (`:01 :16 :31 :46`) / Last** schedules on the left with a vertical **Average Journey-Time Spine** (supporting split branches like Charing Cross & Bank) on the right. |
| **Digital Station Platform Board (`発車標` / Solari Split-Flap)** | `departure_board` | `jr_led_board`, `solari_flap` | Live-style concourse LED/LCD `発車標` (glowing service pills, bilingual destinations, car formations, stopping-station marquee) or classic European **Solari di Udine** mechanical split-flap board with midpoint hinge lines. |

If the user has not specified whether they want a **single-station departure board (`駅時刻表`)**, a **line train-by-station table (`列車時刻表`)**, or a **graphical *Dia* (`ダイヤグラム`)**, ask briefly before assembling large schedules.

---

### Step 2: Gather & Verify Live Timetable Data (Photo/Scan, GTFS, or Official Websites)

**Never invent departure times from pretraining memory** for real-world stations or trains — Japanese `ダイヤ改正` (annual March timetable revisions) and seasonal adjustments change exact minutes, destinations, and train types.

Verify timetable data in this priority order:
1. **User-Attached Photo, Screenshot, or Scanned PDF** (see [Photo Digitization Guide](./references/photo-digitization.md)):
   - For dense station wall boards or high-resolution phone photos, **slice into overlapping high-res strips first** using [`slice_photo.py`](./scripts/slice_photo.py) before transcribing:
     ```bash
     python3 <path/to/skill>/scripts/slice_photo.py <photo.jpg> --strips 4 --overlap 0.12 -o ./strips
     ```
   - Read each strip with `read_file` at full legibility. Never guess glared-out or blurry minutes — cross-verify online or explicitly flag uncertain cells to the user.
   - Support both **Faithful Restoration** (glare-free vector/PNG matching the original board) and **Style Transfer / Bilingual Redesign** (re-rendering the photo's schedule in any of the 39 presets or 9 layouts).
2. **GTFS Feeds**: If a GTFS `.zip` or folder is available, run [`gtfs_timetable.py`](./scripts/gtfs_timetable.py) (supports 6 modes: `station_matrix`, `line_jikokuhyo`, `train_diagram`, `headway_card`, `abfahrtsplan`, `departure_board`):
   ```bash
   python3 <path/to/skill>/scripts/gtfs_timetable.py <feed.zip> --route "<name>" --stop "<station>" --mode station_matrix -o draft.timetable.json
   ```
3. **Official Operator Timetable Pages & Posters**: Fetch the station's current HTML timetable or official PDF/JPG poster (recipes in [Data Research Playbook](./references/data-research-playbook.md)) and parse every hour row, train-type class, destination abbreviation, and footnote accurately.
4. **Custom / Fictional / Simulation Timetables**: Construct clockface (`パターンダイヤ`, e.g., 15-min or 20-min Takt) schedules with realistic overtake dwell times and consistent destination codes.

---

### Step 3: Author & Validate `<name>.timetable.json`

1. Read [Schema Reference](./references/schema.md) (and inspect the closest template in [`examples/`](./examples/)) to build `<name>.timetable.json`.
2. Save `<name>.timetable.json` alongside the rendered outputs so the user keeps a clean, editable specification.
3. Validate chronologically and structurally before rendering:

```bash
python3 <path/to/skill>/scripts/validate_timetable.py --strict --a11y <name>.timetable.json
```

Fix any out-of-order minutes within an hour row, invalid hex colors, or unknown station IDs.

---

### Step 4: Render SVG, Interactive HTML, Vector PDF, and 2x Retina PNG

Run [`render_timetable.py`](./scripts/render_timetable.py):

```bash
# Emit .svg, .html, .png (2x retina), and .pdf in one command:
python3 <path/to/skill>/scripts/render_timetable.py <name>.timetable.json --all --scale 2.0

# Emit image-only high-DPI PNG (ideal for photo-to-image requests; optional --aspect framing):
python3 <path/to/skill>/scripts/render_timetable.py <name>.timetable.json \
  --image-only --png <name>.png --scale 2.5 --aspect portrait

# Or re-theme an existing timetable under any of the 29 Japanese company presets:
python3 <path/to/skill>/scripts/render_timetable.py <name>.timetable.json --preset jr_west --svg <name>-jrwest.svg
```

All scripts use **100% Python 3 standard library** (zero `pip install` required).

---

### Step 5: Mandatory Visual Typography & Layout QA

Always inspect the rendered `.png` visually with `read_file` before presenting outputs to the user:
1. **Header & Footer Clearance**: Station title, line, direction, effective date, and operator name must never overlap; bottom legend items must wrap cleanly inside the legend frame.
2. **Cell Legibility**: Superscript destination/type codes (`特踊`, `Q渋`), framed/filled boxes (`[36]`), and attention marks (`●`, `■`, `◆`) must sit cleanly inside each hour row without touching neighbors (increase `layout.cell_width` or `layout.row_height` if needed).
3. **Jikokuhyo & Dia Precision**: Confirm `着`/`発` split rows align with arrival/departure timestamps, `ﾚ` pass glyphs appear only on skipped intermediate stations, and *Dia* stringlines show clean overtake plateaus without overlapping rotated train tags.
4. **Photo-Input Checksum QA**: When digitizing a user photo/PDF, compare the rendered `.png` against the source photo to confirm first/last hour, departure counts per peak row, express marks, and legend fidelity.
5. Re-run `render_timetable.py` after any adjustment and re-verify the PNG.

---

## Bundled References & Examples

- **[Photo Digitization Guide](./references/photo-digitization.md)** — High-accuracy photo/scan/PDF transcription, `slice_photo.py` tiling, and side-by-side checksum QA.
- **[Schema Reference](./references/schema.md)** & **[JSON Schema](./references/timetable.schema.json)** — Full JSON specification & IDE schema for all 9 layout engines.
- **[Style Catalog & Operator Conventions](./references/style-catalog.md)** — Cell micro-typography rules and official palettes across all 39 presets.
- **[Data Research Playbook](./references/data-research-playbook.md)** — How to extract exact schedules from JR East, private railway posters, ODPT, and GTFS feeds (6 modes supported in `gtfs_timetable.py`).
- **[Runnable Examples](./examples/)** — Thirteen complete `.timetable.json` showcase specifications.
