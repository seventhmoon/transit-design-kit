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

### 4. Tokyo Metro & Toei Subway (`preset: "tokyo_subway"`)
- **Numbering**: Circular white badge with thick colored ring (`G 01`, `M 17`, `E 28`).
- **Tokyo Metro (9 Lines)**:
  - `G` Ginza: `#FF9500` · `M`/`Mb` Marunouchi: `#F62E36` · `H` Hibiya: `#B5B5AC` · `T` Tozai: `#009BBF` · `C` Chiyoda: `#00BB85` · `Y` Yurakucho: `#C1A470` · `Z` Hanzomon: `#8F76D6` · `N` Namboku: `#00AC9B` · `F` Fukutoshin: `#9C5E31`.
- **Toei Subway (4 Lines)**:
  - `A` Asakusa: `#EC6E65` · `I` Mita: `#0067B0` · `S` Shinjuku: `#B0C124` · `E` Oedo: `#CE045B`.

### 5. Osaka Metro (`preset: "osaka_metro"`)
- **Numbering**: Solid colored rounded pills (`M16`, `C16`, `T20`) inline along thick orthogonal grid lines, solid vs. dashed (`out_of_gate: true`) white transfer frames, and muted grey (`#CBD5E1`) background JR/private rail context lines.
- **Osaka Metro (9 Lines)**:
  - `M` Midosuji: `#E5171F` · `T` Tanimachi: `#522886` · `Y` Yotsubashi: `#0078BA` · `C` Chuo: `#019A66` · `S` Sennichimae: `#E44D93` · `K` Sakaisuji: `#814721` · `N` Nagahori Tsurumi-ryokuchi: `#8EC31F` · `I` Imazatosuji: `#EE7B1A` · `P` New Tram: `#00A0DE`.

### 6. London TfL & Frequency Schematic (`preset: "london_frequency"`)
- **London Underground**: Bakerloo `#B36305` · Central `#E32017` · Circle `#FFD300` · District `#00782A` · Hammersmith & City `#F3A9BB` · Jubilee `#A0A5A9` · Metropolitan `#9B0056` · Northern `#000000` · Piccadilly `#003688` · Victoria `#0098D4` · Waterloo & City `#95CDBA`.
- **Other TfL & Rail**: Elizabeth Line `#6950A1` · DLR `#00A4A7` (`cased`) · Tramlink `#84B817` · London Overground — Lioness `#FAA61A`, Mildmay `#0077AD`, Windrush `#ED1B00`, Weaver `#823A62`, Suffragette `#5BBD72`, Liberty `#5D6061` (`cased`) · Thameslink `#D9468F` · Great Western `#0A493E` · South Western `#24398C` · Southeastern `#389BFF`.
