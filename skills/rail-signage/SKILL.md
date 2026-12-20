---
name: rail-signage
description: >-
  Designs and renders print-grade vector railway signage in SVG, PDF, high-DPI PNG,
  and interactive HTML: authentic Station Nameplates (駅名標 — JR East/West/Central,
  Tokyo Metro, Hankyu, TfL Roundel, NYC Vignelli, HK MTR), Platform Train Formation
  & Car-Boarding Guides (編成表 — Green Car, Reserved, Non-Reserved, Women-Only,
  Wheelchair, platform escalators/elevators), and Overhead Concourse Wayfinding
  Signs (案内サイン). Activate whenever the user asks to generate a station sign,
  駅名標, TfL roundel, subway plaque, train consist/formation diagram, or platform
  directional sign.
---

# Rail & Transit Signage Designer (`rail-signage`)

Generate crisp, authentic vector station nameplates (`駅名標`), train formation diagrams (`編成表`), and overhead concourse wayfinding signs (`案内サイン`) using **100% Python 3 standard library**.

## Layout Engines & Presets

| Goal | `layout.type` | Recommended `style.preset` |
| :--- | :--- | :--- |
| **Station Platform Nameplate (`駅名標` / Roundel / Plaque)** | `station_nameplate` | `jr_east`, `jr_west`, `jr_central`, `tokyo_metro`, `hankyu`, `tfl_roundel`, `nyc_vignelli`, `hk_mtr` |
| **Train Formation & Car-Boarding Guide (`編成表・乗車位置`)** | `train_formation` | `shinkansen`, `jr_east`, `jr_west`, `jr_central`, `hankyu` |
| **Concourse / Platform Overhead Wayfinding Sign (`案内サイン`)** | `wayfinding_sign` | `dark_wayfinding`, `jr_east`, `jr_west` |

## Workflow

1. **Author & Validate `<name>.signage.json`**:
   ```bash
   python3 <path/to/skill>/scripts/validate_signage.py --strict <name>.signage.json
   ```
2. **Render Outputs**:
   ```bash
   python3 <path/to/skill>/scripts/render_signage.py <name>.signage.json --all --scale 2.0
   # Or PNG-only:
   python3 <path/to/skill>/scripts/render_signage.py <name>.signage.json --image-only --png <name>.png --scale 2.5
   ```
3. **Visual QA**: Inspect the rendered `.png` with `read_file` before presenting to the user.
