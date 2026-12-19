# Japanese Railway Timetable Style Catalog & Operator Conventions

Japanese railway timetables (`時刻表`) have evolved four distinct visual grammars optimized for split-second commuter readability on station platforms and pocket guides.

---

## 1. The Four Station Timetable Cell Grammars (`station_matrix`)

### A. JR East / JR Regional Grammar (`cell_layout: "jr_east"`)
- **Used by**: `jr_east`, `jr_central`, `jr_hokkaido`, `jr_shikoku`, `shinkansen`
- **Anatomy**:
  - **Top Superscript**: Short train-type / liner code (`特踊` *Odoriko*, `特S踊` *Saphir Odoriko*, `特湘` *Shonan*, `快` *Rapid*, `特快` *Special Rapid*; blank = *Local*).
  - **Center Minute**: Bold 2-digit minute (`00`–`59`), underlined on JR East web boards (`underline_minutes: true`), *italicized* for seasonal/non-daily workings, followed by attention symbols (`●` departing from this station `当駅始発`, `◆` non-daily operation, `■` date-dependent time change).
  - **Bottom Subscript**: 1-kanji destination code (`小` Odawara, `平` Hiratsuka, `国` Kozu, `沼` Numazu, `伊` Ito; blank = principal line terminus).

### B. Tokyu / Minatomirai / Kanto Through-Service Grammar (`cell_layout: "tokyu_mm"`)
- **Used by**: `minatomirai`, `tokyu`, `odakyu`, `keio`, `seibu`, `tobu`, `keisei`, `sotetsu`
- **Anatomy**:
  - **Solid Colored Hour Squares**: Tall condensed white hour numerals (`4`–`24`) inside solid navy/brand squares on Weekdays (`#2B539B`) and crimson/orange squares on Saturdays & Holidays (`#C83E37`).
  - **Top Superscript**: Multi-color `[Prefix][Destination][Mark]` directly above the minute — e.g., `渋` (Shibuya), `Q渋` (red `Q` for reserved *Q SEAT* car + Shibuya), `武■` (Musashi-kosugi + red `■` 8-car / last connection notice).
  - **Boxed vs. Colored Numerals**:
    - **Local (`各停`)**: Bold condensed black (`#111827`), `box_style: "none"`.
    - **Express (`急行`)**: Bold condensed red (`#DC2626`), `box_style: "none"`.
    - **Commuter Ltd. Exp. / F-Liner Ltd. Exp. (`通勤特急・特急`)**: Bold condensed orange (`#EA580C`) inside a crisp `1.6px` rectangular orange frame (`box_style: "outlined"`).
  - **Non-Stop Passing Dashes (`—`)**: At stations skipped by daytime Limited Express / F-Liner trains (such as *Bashamichi* `MM04`), an orange horizontal dash `—` is printed in the exact clockface slot so riders see the passing rhythm.

### C. Kansai Private Rail & JR West Capsule Grammar (`cell_layout: "kansai_filled"`)
- **Used by**: `hankyu`, `hanshin`, `jr_west`, `kintetsu`, `nankai`, `keihan`, `keikyu`, `meitetsu`, `jr_kyushu`, `nishitetsu`
- **Anatomy**:
  - High-contrast **solid filled colored capsules** (`box_style: "filled"`) with white numerals for *Limited Express* / *Rapid Ltd. Exp.*, **outlined colored frames** (`box_style: "outlined"`) for *Commuter Ltd. Exp.* / *Semi-Express*, and crisp black numerals for *Local*.
  - Frequently displayed as a **Dual Side-by-Side Wall Poster** (`panels: [Weekday, Holiday]`, `shared_center_hours: true`) with **Weekdays (`平日`)** on the left, a shared **`時` (Hour)** column down the center, and **Saturdays & Holidays (`土・休日`)** on the right.

### D. Urban Subway Ring-Badge Grammar (`cell_layout: "subway_ring"`)
- **Used by**: `tokyo_metro`, `toei_subway`, `osaka_metro`, `yokohama_subway`
- **Anatomy**:
  - Prominent official **Station Numbering Ring / Pill** (`G11`, `M16`, `E27`, `B18`) in the line's official hex color inside the dark station header, solid hour squares, and crisp high-frequency peak rows (up to 18–20 trains/hour) with red-framed `終` last-train boxes at `23`–`24`時.

---

## 2. Preset Catalog & Official Brand Hex Accents (All 29 Presets)

| Group | Preset Name | Operator / Format | Header / Accent Hex | Default Cell / Layout |
| :--- | :--- | :--- | :--- | :--- |
| **JR Group** | `jr_east` | JR East (東日本旅客鉄道) | `#3A3A3A` / `#008940` | `jr_east` (`station_matrix`) |
| | `jr_west` | JR West (西日本旅客鉄道) | `#0072BC` / `#0072BC` | `kansai_filled` (`station_matrix`) |
| | `jr_central` | JR Central (東海旅客鉄道) | `#F37021` / `#F37021` | `jr_east` (`station_matrix`) |
| | `jr_kyushu` | JR Kyushu (九州旅客鉄道) | `#E50012` / `#E50012` | `kansai_filled` (`station_matrix`) |
| | `jr_hokkaido` | JR Hokkaido (北海道旅客鉄道) | `#14532D` / `#03C13C` | `jr_east` (`station_matrix`) |
| | `jr_shikoku` | JR Shikoku (四国旅客鉄道) | `#009AC8` / `#009AC8` | `jr_east` (`station_matrix`) |
| | `shinkansen` | Shinkansen (新幹線) | `#003893` / `#005BAC` | `line_jikokuhyo` |
| **Private Rail** | `minatomirai` | Yokohama Minatomirai Railway | `#1E4388` / `#2B539B` | `tokyu_mm` (`station_matrix`) |
| | `tokyu` | Tokyu Railways (東急電鉄) | `#DA0442` / `#DA0442` | `tokyu_mm` (`station_matrix`) |
| | `odakyu` | Odakyu Electric Railway (小田急) | `#0068B7` / `#2282C6` | `tokyu_mm` (`station_matrix`) |
| | `keio` | Keio Corporation (京王電鉄) | `#DD0077` / `#DD0077` | `tokyu_mm` (`station_matrix`) |
| | `seibu` | Seibu Railway (西武鉄道) | `#0067B8` / `#0067B8` | `tokyu_mm` (`station_matrix`) |
| | `tobu` | Tobu Railway (東武鉄道) | `#0F6CC3` / `#0F6CC3` | `tokyu_mm` (`station_matrix`) |
| | `keisei` | Keisei Electric Railway (京成電鉄) | `#005AAA` / `#005AAA` | `tokyu_mm` (`station_matrix`) |
| | `keikyu` | Keikyu Corporation (京浜急行) | `#E8334A` / `#00B2E5` | `kansai_filled` (`station_matrix`) |
| | `sotetsu` | Sotetsu (相模鉄道 — Navyblue) | `#00337C` / `#00337C` | `tokyu_mm` (`station_matrix`) |
| | `meitetsu` | Meitetsu (名古屋鉄道) | `#D6001C` / `#D6001C` | `kansai_filled` (`station_matrix`) |
| | `kintetsu` | Kintetsu Railway (近畿日本鉄道) | `#A6192E` / `#A6192E` | `kansai_filled` (`station_matrix`) |
| | `nankai` | Nankai Electric Railway (南海電鉄) | `#0068B7` / `#ED6D00` | `kansai_filled` (`station_matrix`) |
| | `keihan` | Keihan Electric Railway (京阪電鉄) | `#00704A` / `#00704A` | `kansai_filled` (`station_matrix`) |
| | `hankyu` | Hankyu Railway (阪急電鉄) | `#7A1237` / `#7A1237` | `kansai_filled` (`station_matrix`) |
| | `hanshin` | Hanshin Electric Railway (阪神電鉄) | `#003B82` / `#F37021` | `kansai_filled` (`station_matrix`) |
| | `nishitetsu` | Nishitetsu (西日本鉄道) | `#0068B7` / `#E60012` | `kansai_filled` (`station_matrix`) |
| **Subways & Books** | `tokyo_metro` | Tokyo Metro (東京メトロ) | `#0F172A` / `#00A7DB` | `subway_ring` (`station_matrix`) |
| | `toei_subway` | Toei Subway (都営地下鉄) | `#14532D` / `#009944` | `subway_ring` (`station_matrix`) |
| | `osaka_metro` | Osaka Metro (大阪メトロ) | `#004098` / `#E5171F` | `subway_ring` (`station_matrix`) |
| | `yokohama_subway` | Yokohama Municipal Subway | `#005BAC` / `#0072BC` | `subway_ring` (`station_matrix`) |
| | `jtb_jikokuhyo` | Paper *Jikokuhyo* Book (`列車時刻表`) | `#1E293B` / `#991B1B` | `line_jikokuhyo` (`#FFFDF7` paper) |
| | `sujishi_dia` | Operational Stringline *Dia* (`運行図表`) | `#0F172A` / `#15803D` | `train_diagram` (`#86EFAC` grid) |


---

## 4. International & Concourse Specialist Presets (+10 Presets · 39 Total)

| Preset | Default Layout | Header / Background | Accent | Visual Signature |
| :--- | :--- | :--- | :--- | :--- |
| `db_abfahrt` | `abfahrtsplan` | `#111827` / `#FEF08A` | `#EC0016` | Iconic Deutsche Bahn yellow departure poster (`Abfahrt`) |
| `db_ankunft` | `abfahrtsplan` | `#1E293B` / `#FFFFFF` | `#005CA9` | Crisp white German/European arrival poster (`Ankunft`) |
| `sbb_abfahrt` | `abfahrtsplan` | `#EB0000` / `#FEF08A` | `#EB0000` | Swiss SBB red-header yellow station departure poster |
| `tfl_metro_headway` | `headway_card` | `#0019A8` / `#FFFFFF` | `#DC2626` | London Underground headway bar + First/Last train card |
| `hk_mtr_headway` | `headway_card` | `#AC2E44` / `#FFFFFF` | `#007DC5` | Hong Kong MTR bilingual headway timeline + `始発・終電` table |
| `sbb_netzgrafik` | `netzgrafik` | `#111827` / `#FFFFFF` | `#EB0000` | Swiss SBB *Symmetrischer Taktfahrplan* hub-and-spoke diagram |
| `jr_last_train` | `last_train_tree` | `#1E293B` / `#0F172A` | `#F59E0B` | Dark-navy JR concourse `終電案内図` last-train reachability poster |
| `tfl_pocket` | `clockface_spine` | `#1E293B` / `#FFFFFF` | `#0019A8` | UK/TfL pocket clockface schedule + vertical journey-time spine |
| `jr_led_board` | `departure_board` | `#111827` / `#090D16` | `#008940` | Dark LED/LCD Japanese concourse `発車標` with glowing pills |
| `solari_flap` | `departure_board` | `#09090B` / `#18181B` | `#F59E0B` | European Solari di Udine mechanical split-flap departure board |
