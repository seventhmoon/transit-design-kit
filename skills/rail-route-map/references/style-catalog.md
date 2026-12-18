# Transit Route Map Style Catalog & Official Operator Palettes

This reference catalogs the visual grammar, station numbering conventions, and official hex color palettes across major Japanese and British/international railway and subway map traditions.

---

## Part 1: Cartographic Taxonomy — Choosing the Right Map Type

Train route maps fall into **three distinct informational paradigms**:

1. **Topological Network Schematics (`octilinear_network`)** — *JR West Kinki Map, JR Central, JR East Numbering Map, Tokyo Metro + Toei Subway, Osaka Metro*
   - **Shows**: Line topology, line colors & letter symbols, all stations (or major stations), station numbers, multi-line interchange hubs, fare/IC zones, and simplified rivers/bays.
   - **Omits**: Which intermediate stations Rapid/Express trains skip and how many trains run per hour.
   - **Best when**: Navigating transfers across an entire city, metro system, or multi-line regional operator.

2. **Service Stopping-Pattern Diagrams (`vertical_corridor`, `horizontal_strip`, `in_car_lcd`)** — *Nankai Electric Railway, Hankyu Railway, Keihan, Odakyu, Tokyo Metro Tozai/Fukutoshin door strips*
   - **Shows**: Every service class (`Local`, `Semi-Express`, `Sub-Express`, `Rapid`, `Express`, `Commuter Ltd. Exp.`, `Limited Express` / named liners) as its own parallel colored/patterned band, explicitly marking every stop (`●`), conditional/peak/variant stop (`○`), skipped station, through-running partner line, and branch divergence.
   - **Best when**: Explaining a trunk railway corridor or single operator's lines where express tiers skip different subsets of stations.

3. **Frequency-Encoded Network Maps (`frequency_network`)** — *London Frequency Map, high-frequency metro/S-Bahn service-level schematics*
   - **Shows**: Off-peak or peak service intensity directly via **line stroke thickness** (`1 tph` hairline up to `24+ tph` wide trunk ribbon), dashed/dotted strokes for irregular or peak-only routes, mid-line turnback/frequency drops, one-way loops, and major termini (`=`).
   - **Best when**: Comparing real "turn-up-and-go" waiting times across multi-operator metropolitan rail networks where a thin 1-tph commuter branch and a 24-tph metro line otherwise look identical on a standard map.

---

## Part 2: Official Operator Palettes & Numbering Systems

### 1. Nankai Electric Railway (`preset: "nankai"`)
- **Station Numbering**: Circular ring badge with `NK` prefix (`NK01` Namba .. `NK32` Kansai Airport, `NK45` Wakayamashi, `NK51–NK87` Koya Line, `SB01–SB06` / `NK88–NK92` Semboku Line).
- **Line & Service Colors**:
  - Nankai Main Line: `#0068B7` · Airport Line: `#ED6D00` · Koya Line: `#009944` · Semboku Line: `#00A0E9`
  - Service Bands (slowest → fastest): Local (`普通`) `#5A6670` · Semi-Express (`準急`) `#0075C2` · Sub-Express (`区間急行`) `#00A95F` · Airport Express (`空港急行`) `#F39800` · Express (`急行`) `#EA5514` · Rapid Express (`快速急行`) `#D94E28` · Ltd. Exp. SOUTHERN / RINKAN / KOYA (`サザン` / `こうや`) `#E6002D` · Ltd. Exp. `rapi:t` (`ラピート`) `#C8161D` · Sightseeing `GRAN TENKU` `#6B1D2F`.

### 2. Hankyu Railway (`preset: "hankyu"`)
- **Corporate Accent**: Hankyu Maroon `#7A1237`.
- **Station Numbering**: `HK` prefix (`HK01` Osaka-Umeda; Kobe Line `HK01–HK30`, Takarazuka Line `HK41–HK56`, Kyoto Line `HK61–HK98`; through-running Osaka Metro Sakaisuji `K11–K20`, Kobe Kosoku `HS35–HS36`).
- **Service Bar Hierarchy & Patterns**:
  - Rapid Limited Express *Kyo-Train Garaku* (`快速特急`): `#6A2C91` (`solid`)
  - Limited Express (`特急`): `#D94E28` (`solid`)
  - Commuter Limited Express (`通勤特急`): `#D94E28` (`pinstripe` — vertical white pinstripes)
  - Semi-Limited Express (`準特急`): `#D94E28` (`dotted_center` — white center dots)
  - Express (`急行`): `#EAA825` (`solid`)
  - Rapid (`快速`): `#2B83C6` (`solid`)
  - Semi-Express (`準急`): `#3D9970` (`solid` or `chevron_left` for one-way morning peak)
  - Local (`普通`): `#18181B` (`solid`)

### 3. JR Group (Japan Railways — All 6 Passenger Companies)

#### JR East (`preset: "jr_east"`, Corporate Green `#008940`)
- **Numbering**: 2-letter `J*` colored square badges (`JY17`) + **3-Letter Dark Hub Badges** (`TYO` Tokyo, `SJK` Shinjuku, `SBY` Shibuya, `IKB` Ikebukuro, `UEN` Ueno, `SGW` Shinagawa, `AKB` Akihabara, `SMB` Shimbashi, `YHM` Yokohama, `OMY` Omiya).
- **Major Metropolitan Line Symbols & Hex Colors**:
  - `JY` Yamanote Line (Loop): `#9ACD32` · `JK` Keihin-Tohoku / Negishi: `#00B2E5`
  - `JC` Chuo Line (Rapid): `#F15A22` · `JB` Chuo-Sobu Line (Local): `#FFD400`
  - `JA` Saikyo Line: `#00AC9A` · `JS` Shonan-Shinjuku Line: `#E21F26`
  - `JT` Tokaido Line: `#F68B1E` · `JO` Yokosuka / Sobu Rapid: `#0070B9`
  - `JE` Keiyo Line: `#C9242B` · `JJ` Joban Line (Rapid): `#00B261` · `JL` Joban (Local): `#868F98` · `JM` Musashino: `#F15A22` · `JN` Nambu: `#FFD400` · `JH` Yokohama: `#7FC342`
  - Tohoku / Hokkaido / Joetsu / Hokuriku Shinkansen (`track_style: "shinkansen"`): `#008940` / `#005BAC`.

#### JR Central (`preset: "jr_central"`, Corporate Orange `#F37021`)
- **Numbering**: Inline colored pills `CA00–CA83` directly along thick line bands + TOICA IC boundary.
- **Line Symbols & Hex Colors**:
  - Tokaido Shinkansen (`track_style: "shinkansen"`): `#005BAC`
  - `CA` Tokaido Main Line: `#F58220` · `CB` Gotemba Line: `#388E3C` · `CC` Minobu Line: `#6A1B9A` · `CD` Iida Line: `#5C9BD1` · `CE` Taketoyo Line: `#8D5B4C` · `CF` Chuo Main Line: `#2E6DA4` · `CG` Takayama Main Line: `#9E2A2B` · `CI` Taita Line: `#B59F3B` · `CJ` Kansai Main Line: `#00897B`.

#### JR West (`preset: "jr_west"`, Corporate Blue `#0072BC`)
- **Numbering**: Single-letter square line badges `[A]`..`[W]` (with optional station numbers `JR-A47` for Osaka) + dark charcoal hub boxes + ICOCA blue zone.
- **Kinki Urban Network Symbols & Hex Colors**:
  - `A` Hokuriku / Biwako / JR Kyoto / JR Kobe / Sanyo: `#0072BC` · `B` Kosei: `#00A8E5` · `C` Kusatsu: `#5B8930` · `D` Nara: `#A55B2A` · `E` Sagano / San-in: `#7E6B9F` · `F` Osaka Higashi: `#3F729B` · `G` JR Takarazuka / Fukuchiyama: `#F6B400` · `H` JR Tozai / Gakkentoshi: `#E5177B` · `O` Osaka Loop Line (Loop): `#E60012` · `P` JR Yumesaki: `#1E3A8A` · `Q` Yamatoji: `#009944` · `R` Hanwa: `#F39800` · `S` Kansai-Airport: `#0072BC` · `U` Man-yo Mahoroba: `#9E1F32` · `W` Kinokuni: `#009E96` · Sanyo/Hokuriku Shinkansen: `#1D4ED8`.

#### JR Hokkaido, JR Kyushu & JR Shikoku (`preset: "jr_regional"`)
- **JR Hokkaido** (`#03C13C`): `01` Sapporo central badge; `H` Hakodate/Muroran South (`#0072BC`), `A` Hakodate North (`#F39800`), `S` Otaru (`#D93A49`), `AP` New Chitose Airport (`#00A0E9`), `K` Sekisho/Nemuro (`#52A630`), `F` Furano (`#9C5E31`), `B` Senmo (`#D9468F`), `W` Soya (`#7E57C2`); use `service_cards` for named Limited Expresses (*Hokuto*, *Kamui*, *Lilac*, *Ozora*, *Tokachi*, *Soya*).
- **JR Kyushu** (`#E50012`): Northern Kyushu `J*` badges — `JA`/`JB` Kagoshima Main (`#E50012`), `JC` Fukuhoku-Yutaka (`#F59E0B`), `JD` Kashii (`#0099D9`), `JE` Wakamatsu (`#0072BC`), `JF` Nippo Main (`#0089D0`), `JK` Chikuhi (`#7C3AED`), Kyushu Shinkansen (`#E50012`).
- **JR Shikoku** (`#009AC8`): Island-wide 1-letter badges — `Y`/`U` Yosan & Uchiko (`#F39800`), `D` Dosan (`#009944` North / `#E50012` South), `K` Kotoku (`#7DBE31`), `T` Tokushima (`#005BAC`), `N` Naruto (`#C2185B`), `M` Mugi (`#00A096`), `S` Yodo (`#6D4C41`), `B` Seto-Ohashi (`#0072BC`).

### 4. Tokyo Metro & Toei Subway (`preset: "tokyo_subway"`, `"tokyo_metro"`, `"toei_subway"`, `"tokyo_metro_corridor"`)
- **Numbering**: Circular white badge with thick colored ring (`G 01`, `M 17`, `E 28`, or `6.5 / 01` on urban corridor proposals).
- **Urban Planning Corridor Sheet (`preset: "tokyo_metro_corridor"`, `layout.type: "urban_corridor"`)**: Dual-tile Tokyo Metro masthead (`#00A7DB` + `#004098`), top-right double-ring circular route medallion (`M / 6.5`), smooth Catmull-Rom double-cased hero ribbon (`track_width: 9.6` + white center divider) over warm off-white city land (`#F4F5F2`), sage parks (`#DCEAD6`), pale rivers/bay (`#CBE5F6`), fine arterial roads (`#DFE3E8`), and alternating slate/white existing railway lines (`#94A3B8`).
- **Tokyo Metro (9 Lines)**:
  - `G` Ginza: `#FF9500` · `M`/`Mb` Marunouchi: `#F62E36` · `H` Hibiya: `#B5B5AC` · `T` Tozai: `#009BBF` · `C` Chiyoda: `#00BB85` · `Y` Yurakucho: `#C1A470` · `Z` Hanzomon: `#8F76D6` · `N` Namboku: `#00AC9B` · `F` Fukutoshin: `#9C5E31`.
- **Toei Subway (4 Lines)**:
  - `A` Asakusa: `#EC6E65` · `I` Mita: `#0067B0` · `S` Shinjuku: `#B0C124` · `E` Oedo: `#CE045B`.

### 5. Osaka Metro (`preset: "osaka_metro"`)
- **Numbering**: Solid colored rounded pills (`M16`, `C16`, `T20`) inline along thick orthogonal grid lines, solid vs. dashed (`out_of_gate: true`) white transfer frames, and muted grey (`#CBD5E1`) background JR/private rail context lines.
- **Osaka Metro (9 Lines)**:
  - `M` Midosuji: `#E5171F` · `T` Tanimachi: `#522886` · `Y` Yotsubashi: `#0078BA` · `C` Chuo: `#019A66` · `S` Sennichimae: `#E44D93` · `K` Sakaisuji: `#814721` · `N` Nagahori Tsurumi-ryokuchi: `#8EC31F` · `I` Imazatosuji: `#EE7B1A` · `P` New Tram: `#00A0DE`.

### 6. All Remaining Japanese Major Private Railways (大手私鉄 — All 16 Covered)

Together with **Nankai** (`nankai`), **Hankyu** (`hankyu`), and **Tokyo Metro** (`tokyo_metro` / `tokyo_subway`), the presets below complete all **16 Major Japanese Private Railways (`大手私鉄`)** plus **Toei Subway** (`toei_subway`):

| Operator | Preset | Default Layout | Corporate Accent | Station Prefix & Official Key Line / Service Colors |
| :--- | :--- | :--- | :--- | :--- |
| **Tobu Railway** (東武鉄道) | `tobu` | `horizontal_strip` | `#0F6CC3` | `TS` Skytree `#0F6CC3`, `TN` Nikko `#FFA500`, `TD` Urban Park `#3EB3E6`, `TI` Isesaki `#E60012`, `TJ` Tojo `#004098` |
| **Seibu Railway** (西武鉄道) | `seibu` | `horizontal_strip` | `#0067B8` | `SI` Ikebukuro `#F17022`, `SS` Shinjuku `#00A5DE`, `SK` Kokubunji `#00A650`, `ST` Tamako `#F59E0B` |
| **Keisei Electric Railway** (京成電鉄) | `keisei` | `vertical_corridor` | `#005AAA` | `KS` Main `#005AAA`, Narita Sky Access `#FF8C00`, Skyliner `#003893`, Rapid Ltd. Exp. `#009944`, Ltd. Exp. `#E60012`, Rapid `#EC6D98` |
| **Keio Corporation** (京王電鉄) | `keio` | `horizontal_strip` | `#DD0077` | `KO` Keio `#DD0077`, `IN` Inokashira `#003893`; Keio Liner `#003893`, Special Exp. `#DD0077`, Express `#009944`, Rapid `#0072BC` |
| **Odakyu Electric Railway** (小田急電鉄) | `odakyu` | `vertical_corridor` | `#2282C6` | `OH` Odawara `#2282C6`, `OE` Enoshima `#2282C6`, `OT` Tama `#2282C6`; Romancecar `#E60012`, Rapid Exp. `#F39800`, Exp. `#E60012`, Semi-Exp. `#009944` |
| **Tokyu Railways** (東急電鉄) | `tokyu` | `octilinear_network` | `#DA0442` | `TY` Toyoko `#DA0442`, `MG` Meguro `#009CD2`, `DT` Den-en-toshi `#20A288`, `OM` Oimachi `#F18C43`, `IK` Ikegami `#EE86A7`, `TM` Tamagawa `#AE0378`, `SH` Shin-Yokohama `#890D84`, `SG` Setagaya `#FCC70D` |
| **Keikyu Corporation** (京浜急行電鉄) | `keikyu` | `vertical_corridor` | `#E8334A` | `KK` Main / Airport / Kurihama `#00B2E5`; Airport Kaitoku & Kaitoku `#009944`, Ltd. Exp. `#E60012`, Express `#0072BC`, Local `#4B5563` |
| **Sotetsu** (相模鉄道) | `sotetsu` | `horizontal_strip` | `#00337C` | `SO` Main / Izumino / Shin-Yokohama (Yokohama Navyblue `#00337C`); Ltd. Exp. `#E60012`, Express `#F39800`, Rapid `#0072BC`, Local `#00337C` |
| **Meitetsu** (名古屋鉄道) | `meitetsu` | `vertical_corridor` | `#D6001C` | `NH` Nagoya Main `#D6001C`, `TA` Airport/Tokoname `#0068B7`, `IY` Inuyama `#009944`, `TB` Tsushima `#E67E22`; μSKY `#0068B7`, Rapid Ltd. Exp. `#D6001C`, Express `#0072BC`, Semi-Exp. `#009944` |
| **Kintetsu Railway** (近畿日本鉄道) | `kintetsu` | `octilinear_network` | `#A6192E` | `A` Namba/Nara `#E60012`, `B` Kyoto `#F39800`, `C` Keihanna `#7FC342`, `D` Osaka `#0072BC`, `E` Nagoya `#0072BC`, `F` Minami-Osaka `#009944`, `M` Shima/Yamada `#00A0E9` |
| **Keihan Electric Railway** (京阪電気鉄道) | `keihan` | `horizontal_strip` | `#00704A` | `KH` Main/Oto/Nakanoshima/Katano/Uji `#00704A`, `OT` Otsu `#0099D9`; Rapid Ltd. Exp. `#E6002D`, Ltd. Exp. `#E60012`, Rapid Exp. `#7A1237`, Express `#F39800`, Sub-Exp. `#0072BC`, Local `#18181B` |
| **Hanshin Electric Railway** (阪神電気鉄道) | `hanshin` | `horizontal_strip` (`dot_matrix`) | `#003B82` | `HS` Main / Kobe Kosoku (`circle_ring`) & Namba; Direct Ltd. Exp. `#E60012`, Hanshin Ltd. Exp. `#E4007F`, Sub-Ltd. Exp. `#7E318E` (`▶`), Sanyo S-Ltd. `#00997B`, Express `#F37021`, Sub-Express `#F5B800` (`▶`), Rapid Exp. `#0099D9`, Local `#003B82` |
| **Nishitetsu** (西日本鉄道) | `nishitetsu` | `vertical_corridor` | `#0068B7` | `T` Tenjin Omuta `#0068B7`, `D` Dazaifu `#E60012`, `A` Amagi `#009944`, `NK` Kaizuka `#F39800`; Ltd. Exp. `#E60012`, Express `#009944`, Local `#0068B7` |

*(Any of these 16 private railway presets can be combined with `layout.type: "vertical_corridor"`, `"horizontal_strip"`, `"octilinear_network"`, or `"in_car_lcd"`.)*

---

### 7. International Transit Presets

#### London TfL — Frequency (`preset: "london_frequency"`) & Classic Beck Tube (`preset: "tfl_tube"`)
- **London Underground**: Bakerloo `#B36305` · Central `#E32017` · Circle `#FFD300` · District `#00782A` · Hammersmith & City `#F3A9BB` · Jubilee `#A0A5A9` · Metropolitan `#9B0056` · Northern `#000000` · Piccadilly `#003688` · Victoria `#0098D4` · Waterloo & City `#95CDBA`.
- **Other TfL & Rail**: Elizabeth Line `#6950A1` · DLR `#00A4A7` (`cased`) · Tramlink `#84B817` · London Overground — Lioness `#FAA61A`, Mildmay `#0077AD`, Windrush `#ED1B00`, Weaver `#823A62`, Suffragette `#5BBD72`, Liberty `#5D6061` (`cased`) · Thameslink `#D9468F` · Great Western `#0A493E` · South Western `#24398C` · Southeastern `#389BFF`.

#### New York City MTA Subway (`preset: "nyc_subway"`)
- **Visual Grammar**: Bold trunk bands, circular filled route bullets (`1`, `A`, `N`), white/black express vs. local stop dots (ideal with 2D stopping-pattern mode).
- **Trunk Colors**: IRT Broadway–7th Ave (`1`/`2`/`3`) `#EE352E` · Lexington Ave (`4`/`5`/`6`) `#00933C` · Flushing (`7`) `#B933AD` · IND 8th Ave (`A`/`C`/`E`) `#0039A6` · 6th Ave (`B`/`D`/`F`/`M`) `#FF6319` · Crosstown (`G`) `#6CBE45` · BMT Nassau (`J`/`Z`) `#996633` · Canarsie (`L`) `#A7A9AC` · Broadway (`N`/`Q`/`R`/`W`) `#FCCC0A` · Shuttles (`S`) `#808183`.

#### Paris RATP / Île-de-France Mobilités (`preset: "paris_metro"`)
- **Visual Grammar**: Crisp white canvas, Seine river blue `#BFE6FF`, circular filled line badges (`M1`..`M14`, `A`..`E`), white-pill interchange capsules.
- **Selected Official Colors**: M1 `#FFCD00` · M2 `#003CA6` · M3 `#837902` · M4 `#CF009E` · M5 `#FF7E2E` · M6 `#6ECA97` · M7 `#FA9ABA` · M8 `#E19BDF` · M9 `#B6BD00` · M10 `#C9910D` · M11 `#704B1C` · M12 `#007852` · M13 `#6EC4E8` · M14 `#62259D` · RER A `#E3051C` · RER B `#5291CE` · RER C `#FFCE00` · RER D `#00814F` · RER E `#C04191`.

#### Berlin BVG / VBB U-Bahn & S-Bahn (`preset: "berlin_sbahn"`)
- **Visual Grammar**: Clean off-white canvas, bold square `U`/`S` badges, S-Bahn Ringbahn loop framing, Zone A/B/C rings.
- **Official Colors**: U1 `#7DAD4C` · U2 `#DA421E` · U3 `#16683D` · U4 `#F0D722` · U5 `#7E5330` · U6 `#8C6DAB` · U7 `#528DBA` · U8 `#224F86` · U9 `#F3791D` · S-Bahn Ring S41/S42 `#AD5937` / `#CB6418` · S1 `#DA6BA2` · S2 `#007734` · S3 `#0066AD` · S5 `#EB7405` · S7 `#816DA6` · S9 `#992746`.

#### Hong Kong MTR (`preset: "hk_mtr"`)
- **Visual Grammar**: Thick rounded tracks (`9 px`), Victoria Harbour blue `#BAE6FD`, bold white-pill interchange frames (`transfer_frame`), bilingual English + Traditional Chinese labels.
- **Official Colors**: Kwun Tong `#00AB4E` · Tsuen Wan `#ED1D24` · Island `#007DC5` · South Island `#CBD300` · Tseung Kwan O `#7D499D` · Tung Chung `#F7943E` · Disneyland Resort `#F173AC` · East Rail `#53B7E8` · Tuen Ma `#923011` · Airport Express `#00888A`.

#### Taipei Metro (`preset: "taipei_mrt"`) & Taoyuan Airport MRT (`preset: "taoyuan_airport_mrt"`)
- **Taipei Metro Visual Grammar**: Crisp white canvas, square station-code badges (`R10`, `BL12`, `G14`, `O07`, `BR10`, `Y11`), bilingual English + Traditional Chinese.
- **Taoyuan Airport MRT Visual Grammar (`dual_spine`)**: Dark header `#4B4F54`, cool-grey poster frame `#ECEFF1` with white rounded corridor card, Commuter Blue `#0072CE` + Express Purple `#8246AF` parallel spine, wide lavender-filled purple-bordered stadium pills (`#D8C4EB`) spanning both tracks at Express stops (`A1`, `A3`, `A8`, `A12`, `A13`) vs. narrow white blue-bordered pills on the Commuter track alone, ghosted `#CBD5E1` `under_construction` stations (`A14`, `A23`), facility chips (`checkin`, `tax_refund`, `nursing`, `lost_found`), and dotted-leader airport/rail transfer badges (`✈ T1`, `✈ T2`, `TRA`, `HSR`).
- **Official Colors**: `BR` Wenhu `#C48C31` · `R` Tamsui–Xinyi `#E3002C` · `G` Songshan–Xindian `#008659` · `O` Zhonghe–Xinlu `#F8B61C` · `BL` Bannan `#0070BD` · `Y` Circular `#FFDB00` · `A` Taoyuan Airport MRT Express `#8246AF` / Commuter `#0072CE`.

#### Singapore LTA MRT & LRT (`preset: "singapore_mrt"`)
- **Visual Grammar**: Inline colored pill station codes (`NS1`, `EW24`, `NE6`, `CC15`, `DT14`, `TE9`), bold interchange transfer frames.
- **Official Colors**: `NS` North–South `#D42E12` · `EW` East–West `#009645` · `NE` North East `#9900AA` · `CC` Circle `#FA9E0D` · `DT` Downtown `#005EC4` · `TE` Thomson–East Coast `#9D5B25` · `JR` Jurong Region `#0099AA` · `CR` Cross Island `#97C616` · `BP`/`SK`/`PG` LRT `#748477`.

#### Seoul Metropolitan Subway (`preset: "seoul_metro"`)
- **Visual Grammar**: Circular colored station-number rings (`201`, `133`, `328`), Han River blue `#BAE6FD`, thick tracks with white interchange rings.
- **Official Colors**: Line 1 `#0052A4` · Line 2 `#00A84D` · Line 3 `#EF7C1C` · Line 4 `#00A5DE` · Line 5 `#996CAC` · Line 6 `#CD7C2F` · Line 7 `#747F00` · Line 8 `#E6186C` · Line 9 `#BDB092` · AREX `#0090D2` · Shinbundang `#D4003B` · Suin–Bundang `#F5A200` · Gyeongui–Jungang `#77C4A3`.

#### Swiss SBB CFF FFS / European InterCity (`preset: "sbb_swiss"`)
- **Visual Grammar**: Swiss modernist clean grid, SBB Red `#EB0000` accent, dark high-contrast hub capsules (`Zürich HB`, `Bern`, `Basel SBB`, `Genève`), crisp `IC`/`IR`/`S` badges.
- **Official Colors**: SBB Red `#EB0000` · IC/EC Trunk `#D6001C` · IR Regional `#00529B` · S-Bahn Accent `#008B47` · Alpine Private Rail (RhB/MGB) `#C8102E` / `#1D4ED8`.
