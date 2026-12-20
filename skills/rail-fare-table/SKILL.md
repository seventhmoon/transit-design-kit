---
name: rail-fare-table
description: >-
  Designs and renders publication-grade railway, metro, and transit fare tables
  (運賃表), zone fare & cap matrices, and Shinkansen/Limited Express surcharge charts
  in SVG, PDF, high-DPI PNG, interactive HTML, and editable JSON. Supports 3 fare
  engines (ticket_machine_board, zone_matrix, distance_surcharge_table) across 12
  authentic Japanese & international presets (JR East/West/Central, Tokyo Metro,
  Osaka Metro, Hankyu, Nankai, Kintetsu, TfL London, Berlin VBB, Swiss SBB, HK MTR).
  Activate whenever the user asks to draw, design, digitize, or export a train fare
  board, 運賃表, zone fare chart, daily/weekly cap matrix, or Shinkansen fare table.
---

# Rail & Transit Fare Table Designer (`rail-fare-table`)

Generate clean, deterministic vector railway fare boards (`運賃表`), zone cap matrices, and Shinkansen / Limited Express surcharge tables using **100% Python 3 standard library**.

## Layout Engines & Presets

| Goal | `layout.type` | Recommended `style.preset` |
| :--- | :--- | :--- |
| **Overhead Ticket-Machine Fare Board (`運賃表`)** | `ticket_machine_board` | `jr_east`, `jr_west`, `jr_central`, `tokyo_metro`, `osaka_metro`, `hankyu`, `nankai`, `kintetsu` |
| **Zone Fare & Daily/Weekly Cap Matrix** | `zone_matrix` | `tfl_london`, `berlin_vbb`, `sbb_swiss`, `hk_mtr` |
| **Shinkansen / Limited Express Base + Surcharge Table** | `distance_surcharge_table` | `jr_central`, `jr_east`, `jr_west` |

## Workflow

1. **Verify Live Fares**: Never guess current fares from memory—verify current Paper/IC/Peak/Off-Peak/Cap tariffs from the operator's official website (or transcribe carefully from a user-attached ticket-machine photo).
2. **Author & Validate `<name>.fare.json`**:
   ```bash
   python3 <path/to/skill>/scripts/validate_fare.py --strict --a11y <name>.fare.json
   ```
3. **Render Outputs**:
   ```bash
   python3 <path/to/skill>/scripts/render_fare_table.py <name>.fare.json --all --scale 2.0
   # Or PNG-only for photo-to-image requests:
   python3 <path/to/skill>/scripts/render_fare_table.py <name>.fare.json --image-only --png <name>.png --scale 2.5
   ```
4. **Visual QA**: Always inspect the rendered `.png` with `read_file` to verify alignment, currency symbols, and zero text overlap.
