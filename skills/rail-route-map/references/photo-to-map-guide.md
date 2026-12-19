# Photo & Reference Image → Route Map Guide

Use this playbook whenever the user attaches a **camera photo, screenshot, station-board picture, or PDF route map** and asks to generate a clean route map image (`.png`) or vector export.

---

## 1. Classify the User's Intent First

| Intent | Example Prompt | What to Extract from the Photo | What to Verify Externally |
| :--- | :--- | :--- | :--- |
| **A. Digitize / Clean Redraw / Translate** | *"Redraw this station map cleanly as an image"*, *"Translate this Japanese route map into English"* | Exact station order, stopping pattern (`●`/`○`/skip), branch splits, travel minutes, origin highlight (`当駅`), directional arrows (`▶`/`◀`), transfer chips, notes | Cross-check blurry, glared, or cropped station names and service tiers against official operator websites / GTFS / open data (`Step 2`). |
| **B. Style-Transfer Reference** | *"Draw the Elizabeth Line in the style of this photo"* | Visual grammar only: layout family, track bundling, badge shape, palette roles, header/legend structure, orientation/aspect ratio | Source 100% of the target line's stations, stops, and official colors from live data (`Step 2`). |
| **C. Restyle / Upgrade** | *"Convert this bus PDF into a JR West rail route map"* | Route topology, stops, branches, and fare/service tiers from the attachment | Map into the requested rail preset's visual grammar while preserving every stop & branch accurately. |

---

## 2. Match Photo Anatomy to the Best Layout Engine

| What You See in the Photo | Best `layout.type` | Starting `style.preset` |
| :--- | :--- | :--- |
| Tall platform pillar sticker with **"You Are Here" (`当駅`)**, cumulative travel minutes (`38`, `69`), or a split-and-rejoin diamond | `platform_guide` | `jr_east_platform` |
| Tall vertical poster with **wide Express+Local pills (`[ A1 ]`)** vs compact Local pills (`(A2)`), facility icons (`TAX`, `Nursing`), ghosted future stations | `dual_spine` | `taoyuan_airport_mrt` |
| Vertical parallel colored service stripes with `●` / `○` stop dots and 90° curved branch turnoffs | `vertical_corridor` | `nankai`, `odakyu`, `keisei`, `keikyu`, `meitetsu`, `nishitetsu` |
| Wide over-door / website horizontal comb of service bars with **white split-pillar boxes** or **dot-matrix + directional triangles (`▶`/`◀`)** | `horizontal_strip` | `hankyu`, `keihan`, `hanshin`, `keio`, `tobu`, `seibu`, `sotetsu` |
| Single-line in-car LCD / over-door ribbon with station codes & inter-station minutes | `in_car_lcd` | `in_car_lcd` |
| Smooth curved double-cased line overlaid on **desaturated city streets, parks, rivers & existing rail ticks** with an editorial masthead | `urban_corridor` | `tokyo_metro_corridor` |
| 2D `0°/45°/90°` multi-line schematic network (with or without Express/Local stopping dots, loops, or hubs) | `octilinear_network` | `jr_west`, `jr_east`, `jr_central`, `osaka_metro`, `tokyo_subway`, `tfl_tube`, `nyc_subway`, etc. |
| Line thickness encodes trains per hour (`tph`) | `frequency_network` | `london_frequency` |
| Geographic coastline/island map with Limited Express travel-time cards | `geographic_overlay` | `jr_regional` |

---

## 3. Avoid Common Photo-to-Map Pitfalls

1. **Camera white-balance & glare color drift:**
   - Fluorescent station lighting and glass reflections shift real colors (e.g., JR green looks yellow-olive, navy looks charcoal).
   - **Rule:** For recognized operators, always use the official hex codes in [`style-catalog.md`](./style-catalog.md) instead of eyedropping a sunlit/glared photo. For custom or uncatalogued signs, normalize the background to crisp `#FFFFFF` (or clean tint like `#F8FAFC`) and ensure text/badge contrast meets WCAG readability.
2. **OCR errors on angled/cropped CJK & Latin station names:**
   - Station pillars are often shot at an angle or partially obscured by passengers/poles.
   - **Rule:** Never guess a blurred Kanji, Kana, Hangul, or English spelling. Verify the complete station sequence against the operator's official page or open data before locking the `.route-map.json`.
3. **Subtle service semantics in photos:**
   - Actively scan the photo for: hollow conditional stop circles (`○` / `◎`), directional-only stops (`▶` / `◀`), peak-only or seasonal extensions, under-construction stations (`under_construction: true`), out-of-gate walking transfers (`out_of_gate: true`), and accessibility/facility icons (`step_free`, `airport`, `hsr`, `ferry`).
4. **Output format & aspect ratio hygiene:**
   - When the user asks to **"generate an image"** (or "PNG only"), emit a crisp high-DPI PNG using `--image-only --scale 2.0` (or `3.0` for dense print posters) and match the photo's framing with `--aspect portrait`, `--aspect landscape`, `--aspect poster`, or `--aspect W:H` so the output is immediately shareable without cluttering the folder with unused `.svg`/`.html` files.

```bash
python3 <path/to/skill>/scripts/render_route_map.py <spec>.route-map.json \
  --image-only --png <output>.png --scale 2.5 --aspect portrait --check-overlaps
```

---

## 4. Mandatory Side-by-Side Photo-vs-Render QA

Before delivering the final PNG, inspect it with `read_file` alongside the original input photo and verify:

- [ ] **Topology & reading direction match** (north/south or left/right orientation, branch split angles, loop closure).
- [ ] **Every station & stop tier matches** (no dropped stations, accurate `●` vs `○` vs skip).
- [ ] **Special photo markers preserved** (`当駅` origin highlight, cumulative minutes, `▶`/`◀` arrows, facility icons, future/under-construction styling).
- [ ] **Zero label collisions or clipped borders** (`--check-overlaps` clean and visually verified at zoom).
- [ ] **Crisp readability** on mobile/desktop screens without muddying thin strokes or small CJK characters.
