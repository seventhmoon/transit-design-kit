# Live Railway Timetable Data Research Playbook

Always source real-world railway schedules from live official operator timetable pages, official station poster PDFs/JPGs, or GTFS feeds before authoring `.timetable.json`.

---

## 1. Official Japanese Operator Timetable Sources

1. **JR East (`timetables.jreast.co.jp`)**:
   - Clean static HTML tables (`<table class="result_03">`) with `<tr id="time_4">` .. `<tr id="time_0">` and `<div class="timetable_time" data-train="..." data-dest="..." data-misc="...">`.
   - Individual train pages (`../../train/.../*.html`) provide exact arrival/departure times at every station for `line_jikokuhyo` and `train_diagram` specs!
   - Legend blocks right below `</table>` decode every `data-train`, `data-dest`, and `data-misc` abbreviation.
2. **Minatomirai Line / Tokyu / Kanto Through-Service Posters (`mm21railway.co.jp`, `tokyu.co.jp`)**:
   - Many private railways publish high-resolution station poster JPGs or PDFs (e.g., `mm21railway.co.jp/station/timestable/<station>/<station>_wy.jpg` for Weekday and `_hy.jpg` for Holiday) alongside HTML destination legends.
   - Download and inspect the poster image with `read_file` to capture exact express box framing, passing `—` dashes, Q SEAT `Q` prefixes, and `■` notes.
3. **JR West (`mynet.jr-odekake.net`), Hankyu, Hanshin, Kintetsu, Nankai, Osaka Metro**:
   - Provide Weekday (`平日`) and Saturday/Holiday (`土・休日`) HTML/PDF station departure boards with color-coded service tiers and 1-kanji destination abbreviations.
   - When an operator site is behind an anti-bot or CAPTCHA wall, never attempt to bypass it; pivot to official PDFs, public open-data feeds (ODPT / GTFS-JP), or secondary timetable portals via `search_web`.

---

## 2. Automated GTFS Extraction (`gtfs_timetable.py`)

For any operator publishing GTFS or GTFS-JP (e.g., Japanese municipal buses/railways on `gtfs-data.jp`, European NeTEx/GTFS feeds, North American/Asian metro GTFS `.zip` feeds), run the bundled zero-dependency extractor:

```bash
# 1. Station Departure Matrix (駅時刻表)
python3 skills/rail-timetable/scripts/gtfs_timetable.py feed.zip \
  --route "Yamanote" --stop "Shinagawa" --direction 0 \
  --mode station_matrix --preset jr_east -o shinagawa.timetable.json

# 2. Full-Line Train-by-Station Jikokuhyo (列車時刻表)
python3 skills/rail-timetable/scripts/gtfs_timetable.py feed.zip \
  --route "Tokaido" --direction 0 \
  --mode line_jikokuhyo --preset jtb_jikokuhyo -o tokaido-line.timetable.json

# 3. Graphical Train Operation Diagram / Dia (ダイヤグラム)
python3 skills/rail-timetable/scripts/gtfs_timetable.py feed.zip \
  --route "Odawara" --direction 0 \
  --mode train_diagram --preset sujishi_dia -o odawara-dia.timetable.json
```

---

## 3. Railway Chronology & Midnight Rollover Checklist

- **Extended Hours (`24時` / `0時`)**: Japanese private railways frequently label the midnight hour as `24` (e.g., `24:03`, `24:22` on Minatomirai / Tokyu / Hankyu), whereas JR East labels it `0` (`0:04`) at the bottom of the table after `23`. `station_matrix` preserves the exact row order in `hours` (`4..23, 0` or `4..24`), and `parse_time_to_minutes` automatically rolls `00:00–02:59` forward to `24:00–26:59` so late-night `train_diagram` stringlines never wrap backward to morning!
- **Default Terminus (`無印`)**: In almost all Japanese station timetables, departures bound for the line's primary terminus omit the destination character (`無印 = ...`). Always record `"無印": "<Primary Terminus>"` in `destinations` and `meta.default_destination` so both the printed footer legend and the interactive HTML hover inspector decode unmarked trains accurately.
