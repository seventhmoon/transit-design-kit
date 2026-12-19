# Photo, Screenshot & Scanned PDF Digitization Guide

When the user attaches a **photo of a station timetable**, a **platform `発車標` screen**, a **bus stop pole schedule**, or a **scanned PDF leaflet** and wants a clean generated image (PNG/SVG/PDF), follow this high-accuracy workflow.

---

## 1. Choose the Right Digitization Mode

| User Intent | Mode | How to Proceed |
| :--- | :--- | :--- |
| *"Digitize / clean up / restore this photo"* | **Mode A: Faithful Restoration** | Match the original layout (`station_matrix`, `abfahrtsplan`, `clockface_spine`, `departure_board`, etc.) and closest operator preset, keeping every minute, symbol, and footnote intact. |
| *"Convert this photo into JR East / Tokyu / TfL style"* or *"Translate to English"* | **Mode B: Style Transfer / Redesign** | Extract the exact schedule from the photo, optionally translate headers/destinations/notes to English or bilingual, and re-render under the requested preset or layout engine. |

---

## 2. Slice Dense Photos Before Reading (`slice_photo.py`)

Never transcribe a dense 3000–4000px station wall photo from a single downscaled view — tiny 2-digit minutes (`07`, `19`), superscripts (`特踊`, `Q渋`), and box vs. circle markers (`[36]` vs `●`) are easily misread.

Run the zero-dependency slicer first:

```bash
# Tall single-panel wall board (4 overlapping horizontal strips):
python3 <path/to/skill>/scripts/slice_photo.py /path/to/photo.jpg --strips 4 --overlap 0.12 -o ./strips

# Wide dual Weekday/Holiday poster or multi-column Abfahrtsplan (4x2 grid):
python3 <path/to/skill>/scripts/slice_photo.py /path/to/photo.jpg --strips 4 --cols 2 --overlap 0.12 -o ./strips

# Sideways phone photo (rotate 90° clockwise before slicing):
python3 <path/to/skill>/scripts/slice_photo.py /path/to/photo.jpg --rotate 90 --strips 4 -o ./strips
```

Then inspect each generated `strip_XX_*.png` with `read_file` in top-to-bottom order:
1. **Header strip**: station name, station code, line name, direction, day type (`平日` / `土休日`), revision date (`ダイヤ改正`).
2. **Hour/departure strips**: transcribe hour-by-hour, noting train-type colors, boxes/capsules, destination abbreviations, and special marks (`●`, `◆`, `■`, `—`).
3. **Footer/legend strip**: capture every train-type definition, destination code, and operational footnote.

---

## 3. Anti-Hallucination Rule for Glare, Blur, or Occlusion

- **Never guess** an unreadable, glared-out, or cropped-off minute from memory.
- If the station and line are identifiable, **cross-check** the unreadable cell against the operator's official live timetable page (see `references/data-research-playbook.md`).
- If it cannot be verified, omit or mark it clearly and **explicitly list any unreadable/uncertain cells** in your reply to the user.

---

## 4. Image-First Export & Side-by-Side Checksum QA

When the user asks to generate an **image**, always emit a high-DPI PNG (`--scale 2.0`, or `--scale 3.0` for very dense multi-panel boards) alongside the editable `.timetable.json` and `.svg`:

```bash
python3 <path/to/skill>/scripts/render_timetable.py <name>.timetable.json --all --scale 2.0
```

Before presenting the final image, inspect the rendered `.png` with `read_file` and run this **4-point checksum** against the source photo:
1. **Hour Span**: First hour row and last hour row match the photo.
2. **Departure Count per Row**: Spot-check row counts (especially peak hours like `7`, `8`, `18`) to catch skipped or duplicated minutes.
3. **Visual Grammar**: Express boxes/fills (`[36]`), passing dashes (`—`), origin dots (`●`), and destination codes match.
4. **Legibility**: Zero overlapping labels, crisp contrast (`validate_timetable.py --strict --a11y`), and clean legend wrapping.
