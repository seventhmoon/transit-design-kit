"""Standalone zero-CDN Interactive HTML Timetable Viewer (`html_viewer.py`).

Security & UX features:
  - Strict Content-Security-Policy (blocks all outbound network / external script execution)
  - XSS-hardened `<script>` JSON serialization (`safe_json_for_script`) & hex color sanitization
  - Clickable Train-Type filter pills across Station Matrix, Jikokuhyo, and Dia views
  - Instant search box (filter by destination, hour, train number, or train name)
  - Clean SVG download button & hover inspector card
"""

from __future__ import annotations
import html
from typing import Any, Dict, List

from .svg_primitives import safe_json_for_script, sanitize_color


def build_interactive_html(svg_text: str, spec: Dict[str, Any], style: Dict[str, Any]) -> str:
    meta = spec.get("meta") or {}
    title = (
        meta.get("title")
        or f"{meta.get('station', '')} {meta.get('line', '')} Timetable".strip()
        or "Interactive Railway Timetable"
    )
    subtitle = " · ".join(
        [
            str(x)
            for x in (
                meta.get("line", ""),
                meta.get("direction", ""),
                meta.get("day_type", ""),
                meta.get("effective_date", ""),
            )
            if x
        ]
    )

    layout_type = style.get("layout_type", "station_matrix")
    train_types = spec.get("train_types") or {}
    destinations = spec.get("destinations") or {}
    symbols = spec.get("symbols") or {}

    type_pills: List[Dict[str, str]] = []
    for tid, cfg in train_types.items():
        if isinstance(cfg, dict):
            type_pills.append(
                {
                    "id": str(tid),
                    "name": str(cfg.get("name", tid)),
                    "color": sanitize_color(cfg.get("color"), "#334155"),
                }
            )

    trains_lookup: Dict[str, Dict[str, Any]] = {}
    st_names = {
        str(st["id"]): str(st.get("name", st["id"]))
        for st in (spec.get("stations") or [])
        if isinstance(st, dict) and st.get("id")
    }
    for tr in spec.get("trains") or []:
        tid = str(tr.get("id") or tr.get("number") or "")
        if tid:
            stops_preview = []
            for sid, tv in (tr.get("times") or tr.get("stops") or {}).items():
                ts = (tv.get("dep") or tv.get("arr") or "") if isinstance(tv, dict) else str(tv)
                if ts and ts not in ("ﾚ", "レ", "pass", "..", "・・"):
                    stops_preview.append(f"{st_names.get(sid, sid)} {ts}")
            trains_lookup[tid] = {
                "number": str(tr.get("number", "")),
                "name": str(tr.get("name", "")),
                "type": str((train_types.get(tr.get("type", ""), {}) or {}).get("name", tr.get("type", "Local"))),
                "stops": " → ".join(stops_preview[:8]) + (" …" if len(stops_preview) > 8 else ""),
            }

    inline_svg = svg_text
    if inline_svg.lstrip().startswith("<?xml"):
        inline_svg = inline_svg.split("?>", 1)[1].lstrip()

    payload_json = safe_json_for_script(
        {
            "layout": layout_type,
            "trainTypes": {
                str(k): ({"name": str(v.get("name", k))} if isinstance(v, dict) else {"name": str(v)})
                for k, v in train_types.items()
            },
            "destinations": {str(k): str(v) for k, v in destinations.items()},
            "symbols": {str(k): str(v) for k, v in symbols.items()},
            "trains": trains_lookup,
            "defaultDest": str(meta.get("default_destination", "")),
        }
    )

    accent_safe = sanitize_color(style.get("accent_color"), "#008940")

    pills_html = "".join(
        f'<button class="pill" data-filter-type="{html.escape(p["id"], quote=True)}">'
        f'<span class="swatch" style="background:{p["color"]}"></span>'
        f'{html.escape(p["name"], quote=True)}</button>'
        for p in type_pills
    )

    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data: blob:;">
<title>{html.escape(str(title), quote=True)}</title>
<style>
  :root {{
    --bg: #0f172a;
    --panel: #1e293b;
    --border: #334155;
    --text: #f8fafc;
    --muted: #94a3b8;
    --accent: {accent_safe};
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; background: #f1f5f9; color: #0f172a;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Hiragino Sans', 'Noto Sans JP', sans-serif;
    display: flex; flex-direction: column; height: 100vh; overflow: hidden;
  }}
  header {{
    background: var(--bg); color: var(--text); padding: 10px 18px;
    display: flex; flex-wrap: wrap; align-items: center; gap: 10px;
    border-bottom: 3px solid var(--accent); z-index: 10;
  }}
  .brand h1 {{ margin: 0; font-size: 16px; font-weight: 800; }}
  .brand p {{ margin: 2px 0 0; font-size: 11.5px; color: var(--muted); }}
  .search-in {{
    background: var(--panel); color: var(--text); border: 1px solid var(--border);
    border-radius: 6px; padding: 5px 10px; font-size: 12px; width: 180px; outline: none;
  }}
  .search-in:focus {{ border-color: #38bdf8; }}
  .controls {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-left: auto; }}
  .pill {{
    background: var(--panel); color: var(--text); border: 1px solid var(--border);
    border-radius: 999px; padding: 4px 10px; font-size: 11.5px; font-weight: 600;
    cursor: pointer; display: inline-flex; align-items: center; gap: 6px;
  }}
  .pill:hover {{ border-color: #64748b; }}
  .pill.active {{ background: #ffffff; color: #0f172a; border-color: #ffffff; }}
  .swatch {{ width: 9px; height: 9px; border-radius: 50%; display: inline-block; }}
  .btn {{
    background: var(--panel); color: var(--text); border: 1px solid var(--border);
    border-radius: 6px; padding: 5px 10px; font-size: 11.5px; font-weight: 600; cursor: pointer;
  }}
  .btn:hover {{ background: #334155; }}
  #viewport {{
    flex: 1; overflow: auto; display: flex; justify-content: center; align-items: flex-start;
    padding: 20px; position: relative;
  }}
  #stage {{
    background: #ffffff; box-shadow: 0 10px 30px rgba(15,23,42,0.12);
    border-radius: 8px; transform-origin: top center; transition: transform 0.12s ease-out;
  }}
  #stage svg {{ display: block; max-width: 100%; height: auto; }}
  #inspector {{
    position: fixed; bottom: 18px; right: 18px; background: rgba(15, 23, 42, 0.95);
    color: #f8fafc; padding: 12px 16px; border-radius: 10px; font-size: 12.5px;
    max-width: 360px; box-shadow: 0 10px 25px rgba(0,0,0,0.25);
    border-left: 4px solid var(--accent); display: none; z-index: 20;
  }}
  #inspector .ins-title {{ font-size: 15px; font-weight: 800; margin-bottom: 4px; }}
  #inspector .ins-meta {{ color: #cbd5e1; line-height: 1.45; font-size: 12px; }}
  .dimmed {{ opacity: 0.14 !important; }}
  .upcoming {{ filter: drop-shadow(0 0 4px rgba(245, 158, 11, 0.85)); }}
  .clock-in {{
    background: var(--panel); color: var(--text); border: 1px solid var(--border);
    border-radius: 6px; padding: 4px 7px; font-size: 11.5px; font-weight: 700; outline: none;
  }}
  @media print {{
    body {{ height: auto; overflow: visible; background: #ffffff; }}
    header, #inspector {{ display: none !important; }}
    #viewport {{ padding: 0; overflow: visible; display: block; }}
    #stage {{ box-shadow: none; border-radius: 0; transform: none !important; }}
    #stage svg {{ width: 100%; height: auto; max-height: 100vh; }}
    .dimmed {{ opacity: 1 !important; }}
  }}
</style>
</head>
<body>
<header>
  <div class="brand">
    <h1>{html.escape(str(title), quote=True)}</h1>
    <p>{html.escape(subtitle, quote=True)}</p>
  </div>
  <input id="searchBox" class="search-in" type="text" placeholder="Filter dest / train / hour..." autocomplete="off">
  <div class="controls">
    {pills_html}
    <input id="clockTime" class="clock-in" type="time" title="Simulate clock time to highlight next departures">
    <button class="btn" id="clockNow" title="Highlight departures from current local time">Now</button>
    <button class="btn" id="resetFilter">All</button>
    <button class="btn" id="zoomOut">−</button>
    <button class="btn" id="zoomReset">100%</button>
    <button class="btn" id="zoomIn">+</button>
    <button class="btn" id="printPoster" title="Print or Save as PDF">Print</button>
    <button class="btn" id="dlSvg">SVG ↓</button>
  </div>
</header>
<div id="viewport">
  <div id="stage">{inline_svg}</div>
</div>
<div id="inspector">
  <div class="ins-title" id="insTitle"></div>
  <div class="ins-meta" id="insMeta"></div>
</div>
<script>
const DATA = {payload_json};
let scale = 1.0;
let activeType = null;
let searchQuery = '';
let simMinutes = null;
const stage = document.getElementById('stage');
const svgEl = stage.querySelector('svg');
const ins = document.getElementById('inspector');
const insTitle = document.getElementById('insTitle');
const insMeta = document.getElementById('insMeta');
const searchBox = document.getElementById('searchBox');
const clockTime = document.getElementById('clockTime');

function parseOpMinutes(hrStr, mnStr) {{
  const h = parseInt(hrStr, 10);
  const m = parseInt(mnStr, 10);
  if (Number.isNaN(h) || Number.isNaN(m)) return null;
  return (h < 4 ? h + 24 : h) * 60 + m;
}}

document.getElementById('printPoster').onclick = () => window.print();

function setZoom(z) {{
  scale = Math.max(0.4, Math.min(3.0, z));
  stage.style.transform = `scale(${{scale}})`;
  document.getElementById('zoomReset').textContent = Math.round(scale * 100) + '%';
}}
document.getElementById('zoomIn').onclick = () => setZoom(scale + 0.15);
document.getElementById('zoomOut').onclick = () => setZoom(scale - 0.15);
document.getElementById('zoomReset').onclick = () => setZoom(1.0);

document.getElementById('dlSvg').onclick = () => {{
  const clone = svgEl.cloneNode(true);
  clone.querySelectorAll('.dimmed').forEach(el => el.classList.remove('dimmed'));
  const blob = new Blob(['<?xml version="1.0" encoding="UTF-8"?>\\n' + clone.outerHTML], {{type: 'image/svg+xml'}});
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'timetable.svg';
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}};

function refreshVisibility() {{
  const upcomingList = [];
  document.querySelectorAll('.tt-cell').forEach(el => {{
    el.classList.remove('upcoming');
    const tp = el.dataset.type || '';
    const dst = el.dataset.dest || '';
    const hr = el.dataset.hour || '';
    const mn = el.dataset.minute || '';
    const dName = dst ? (DATA.destinations[dst] || dst) : (DATA.defaultDest || '');
    const tName = (DATA.trainTypes[tp] && DATA.trainTypes[tp].name) || tp;
    const matchType = !activeType || tp === activeType;
    const hay = `${{hr}}:${{mn}} ${{dst}} ${{dName}} ${{tName}}`.toLowerCase();
    const matchSearch = !searchQuery || hay.includes(searchQuery);
    let matchClock = true;
    if (simMinutes !== null) {{
      const cellMin = parseOpMinutes(hr, mn);
      if (cellMin !== null) {{
        matchClock = cellMin >= simMinutes;
        if (matchType && matchSearch && matchClock) {{
          upcomingList.push({{ el, diff: cellMin - simMinutes, hr, mn, tName, dName }});
        }}
      }}
    }}
    el.classList.toggle('dimmed', !(matchType && matchSearch && matchClock));
  }});
  if (simMinutes !== null && upcomingList.length > 0) {{
    upcomingList.sort((a, b) => a.diff - b.diff);
    upcomingList.slice(0, 3).forEach(item => item.el.classList.add('upcoming'));
    const nxt = upcomingList[0];
    insTitle.textContent = `Next: ${{nxt.hr}}:${{nxt.mn}} (in ${{nxt.diff}} min)`;
    insMeta.textContent = `Type: ${{nxt.tName}}  ·  Bound for: ${{nxt.dName}}`;
    ins.style.display = 'block';
  }}
  document.querySelectorAll('.tt-train-col, .tt-dia-line').forEach(el => {{
    const tp = el.dataset.type || '';
    const tid = el.dataset.trainId || '';
    const info = DATA.trains[tid] || {{}};
    const matchType = !activeType || !tp || tp === activeType;
    const hay = `${{tid}} ${{info.number || ''}} ${{info.name || ''}} ${{info.type || ''}} ${{info.stops || ''}}`.toLowerCase();
    const matchSearch = !searchQuery || hay.includes(searchQuery);
    el.classList.toggle('dimmed', !(matchType && matchSearch));
  }});
}}

function applyFilter(typeId) {{
  activeType = (activeType === typeId) ? null : typeId;
  document.querySelectorAll('.pill[data-filter-type]').forEach(b => {{
    b.classList.toggle('active', b.dataset.filterType === activeType);
  }});
  refreshVisibility();
}}
document.querySelectorAll('.pill[data-filter-type]').forEach(b => {{
  b.onclick = () => applyFilter(b.dataset.filterType);
}});
searchBox.addEventListener('input', () => {{
  searchQuery = searchBox.value.trim().toLowerCase();
  refreshVisibility();
}});
clockTime.addEventListener('input', () => {{
  const parts = clockTime.value.split(':');
  simMinutes = parts.length === 2 ? parseOpMinutes(parts[0], parts[1]) : null;
  refreshVisibility();
}});
document.getElementById('clockNow').onclick = () => {{
  const now = new Date();
  const hh = String(now.getHours()).padStart(2, '0');
  const mm = String(now.getMinutes()).padStart(2, '0');
  clockTime.value = `${{hh}}:${{mm}}`;
  simMinutes = parseOpMinutes(hh, mm);
  refreshVisibility();
}};
document.getElementById('resetFilter').onclick = () => {{
  activeType = null;
  searchQuery = '';
  simMinutes = null;
  searchBox.value = '';
  clockTime.value = '';
  applyFilter(null);
  ins.style.display = 'none';
}};

document.querySelectorAll('.tt-cell').forEach(el => {{
  el.addEventListener('mouseenter', () => {{
    const hr = el.dataset.hour;
    const mn = el.dataset.minute;
    const tp = el.dataset.type;
    const dst = el.dataset.dest;
    const tName = (DATA.trainTypes[tp] && DATA.trainTypes[tp].name) || tp;
    const dName = dst ? (DATA.destinations[dst] || dst) : (DATA.destinations['無印'] || DATA.destinations['No mark'] || DATA.defaultDest || 'Principal Terminus');
    insTitle.textContent = (mn === '—') ? `${{hr}}:xx — Non-stop Passing Train` : `Departure ${{hr}}:${{mn}}`;
    insMeta.textContent = `Type: ${{tName}}  ·  Bound for: ${{dName}}`;
    ins.style.display = 'block';
  }});
}});

document.querySelectorAll('.tt-train-col, .tt-dia-line').forEach(el => {{
  el.addEventListener('mouseenter', () => {{
    const tid = el.dataset.trainId;
    const info = DATA.trains[tid];
    if (!info) return;
    insTitle.textContent = `${{info.number}} ${{info.name}} (${{info.type}})`.trim();
    insMeta.textContent = info.stops;
    ins.style.display = 'block';
  }});
}});
</script>
</body>
</html>
"""
