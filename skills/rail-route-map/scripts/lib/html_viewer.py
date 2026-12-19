"""Self-contained zero-CDN interactive HTML viewer for transit route maps."""

from __future__ import annotations
import html
import json
from typing import Any, Dict, List

from .render_corridor import _normalize_stops
from .render_network import _resolve_line_stop_map
from .svg_primitives import sanitize_color


def build_interactive_html(svg_text: str, spec: Dict[str, Any], style: Dict[str, Any]) -> str:
    """Wrap rendered SVG in a standalone offline pan/zoom/filter/search HTML application."""
    meta = spec.get("meta") or {}
    title = meta.get("title", "Interactive Transit Route Map")
    subtitle = meta.get("subtitle", "")

    # Collect station metadata (including branch stations!)
    station_map: Dict[str, Dict[str, Any]] = {}
    for s in spec.get("stations") or []:
        station_map[s["id"]] = dict(s)
    for br in (spec.get("branches") or []) + ((spec.get("corridor") or {}).get("tail_branches") or []):
        for bs in br.get("stations") or []:
            if isinstance(bs, dict) and bs["id"] not in station_map:
                station_map[bs["id"]] = dict(bs)

    services = spec.get("services") or []
    lines = [ln for ln in (spec.get("lines") or []) if not ln.get("context")]

    # Build lookup of which services/lines serve each station
    station_services: Dict[str, List[Dict[str, str]]] = {sid: [] for sid in station_map}
    filter_items: List[Dict[str, Any]] = []

    if services:
        filter_mode = "service"
        for sv in services:
            sv_id = sv.get("id", "")
            sname = f"{sv.get('sublabel', '')} {sv.get('name', sv_id)}".strip()
            scol = sanitize_color(sv.get("color"), "#334155")
            stops = _normalize_stops(sv)
            filter_items.append({"id": sv_id, "label": sname, "color": scol, "stops": list(stops.keys())})
            for sid, stype in stops.items():
                station_services.setdefault(sid, []).append(
                    {"name": sname, "color": scol, "type": stype}
                )
    else:
        filter_mode = "line"
        for ln in lines:
            lid = ln.get("id", "")
            lsym = ln.get("symbol", "")
            lname = f"[{lsym}] {ln.get('name', lid)}".strip() if lsym else ln.get("name", lid)
            if ln.get("tph") is not None:
                lname += f" ({ln['tph']} tph)"
            lcol = sanitize_color(ln.get("color"), "#334155")
            l_sids: List[str] = list(ln.get("stations") or [])
            merged_stop_map: Dict[str, str] = {}
            if l_sids:
                smap, _ = _resolve_line_stop_map(ln, {}, l_sids)
                merged_stop_map.update(smap)
            for seg in ln.get("segments") or []:
                seg_st = [str(x) for x in (seg.get("stations") or [])]
                for sid in seg_st:
                    if sid not in l_sids:
                        l_sids.append(sid)
                smap_seg, _ = _resolve_line_stop_map(ln, seg, seg_st)
                for sid, stype in smap_seg.items():
                    if merged_stop_map.get(sid) != "stop":
                        merged_stop_map[sid] = stype

            active_stops = [sid for sid in l_sids if merged_stop_map.get(sid, "stop") != "pass"]
            filter_items.append({"id": lid, "label": lname, "color": lcol, "stops": active_stops})
            for sid in l_sids:
                stype = merged_stop_map.get(str(sid), "stop")
                station_services.setdefault(str(sid), []).append(
                    {"name": lname, "color": lcol, "type": stype}
                )

    stations_payload = {}
    for sid, s in station_map.items():
        codes = []
        if s.get("code"):
            codes.append(str(s["code"]))
        for c in s.get("codes") or []:
            codes.append(c["code"] if isinstance(c, dict) else str(c))
        if s.get("three_letter_code"):
            codes.append(str(s["three_letter_code"]))
        transfers = [
            (t.get("name") or t.get("sublabel") or t.get("symbol", "")) if isinstance(t, dict) else str(t)
            for t in (s.get("transfers") or [])
        ]
        sec_parts = [
            x
            for x in (s.get("name_en"), s.get("name_secondary"), s.get("name_multilingual"))
            if x and x != s.get("name")
        ]
        stations_payload[sid] = {
            "id": sid,
            "name": str(s.get("name", sid)),
            "secondary": " · ".join(str(x) for x in sec_parts),
            "codes": codes,
            "transfers": transfers,
            "served_by": station_services.get(sid, []),
        }

    # Strip XML declaration before embedding inline SVG
    inline_svg = svg_text
    if inline_svg.lstrip().startswith("<?xml"):
        inline_svg = inline_svg.split("?>", 1)[1].lstrip()

    # Build adjacency graph for interactive Origin -> Destination journey highlighting
    adjacency: Dict[str, List[Dict[str, str]]] = {}
    def _add_adj(u_id: str, v_id: str, svc_id: str, svc_label: str, svc_col: str) -> None:
        if u_id == v_id:
            return
        adjacency.setdefault(u_id, []).append({"to": v_id, "id": svc_id, "label": svc_label, "color": svc_col})
        adjacency.setdefault(v_id, []).append({"to": u_id, "id": svc_id, "label": svc_label, "color": svc_col})

    if services:
        for fi in filter_items:
            seq = fi["stops"]
            for i in range(len(seq) - 1):
                _add_adj(seq[i], seq[i + 1], fi["id"], fi["label"], fi["color"])
    else:
        for ln in lines:
            lid = ln.get("id", "")
            lcol = sanitize_color(ln.get("color"), "#334155")
            lsym = ln.get("symbol", "")
            lname = f"[{lsym}] {ln.get('name', lid)}".strip() if lsym else ln.get("name", lid)
            seqs: List[List[str]] = []
            if ln.get("segments"):
                for seg in ln["segments"]:
                    seqs.append([str(x) for x in (seg.get("stations") or [])])
            elif ln.get("stations"):
                st_l = [str(x) for x in ln["stations"]]
                if ln.get("loop") and len(st_l) >= 3 and st_l[0] != st_l[-1]:
                    st_l.append(st_l[0])
                seqs.append(st_l)
            for seq in seqs:
                for i in range(len(seq) - 1):
                    _add_adj(seq[i], seq[i + 1], lid, lname, lcol)
        for tc in spec.get("transfer_clusters") or []:
            t_sids = [str(x) for x in (tc.get("stations") or [])]
            for i in range(len(t_sids)):
                for j in range(i + 1, len(t_sids)):
                    _add_adj(t_sids[i], t_sids[j], "__transfer__", "Transfer", "#64748B")

    payload_json = (
        json.dumps(
            {
                "filterMode": filter_mode,
                "filters": filter_items,
                "stations": stations_payload,
                "adjacency": adjacency,
            },
            ensure_ascii=False,
        )
        .replace("</", "<\\/")
        .replace("<!--", "<\\!--")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data: blob:; font-src data: local; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none';"/>
<title>{html.escape(title)}</title>
<style>
  :root {{
    --bg: #0f172a;
    --panel: rgba(15, 23, 42, 0.90);
    --border: rgba(148, 163, 184, 0.22);
    --text: #f8fafc;
    --muted: #94a3b8;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; height: 100vh; overflow: hidden; display: flex; flex-direction: column;
    background: #e2e8f0; color: var(--text);
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Hiragino Sans', 'Noto Sans JP', sans-serif;
  }}
  header {{
    background: var(--bg); padding: 10px 16px; display: flex; flex-wrap: wrap;
    align-items: center; gap: 12px; border-bottom: 1px solid var(--border); z-index: 20;
  }}
  .brand {{ display: flex; flex-direction: column; margin-right: 8px; }}
  .brand h1 {{ margin: 0; font-size: 15px; font-weight: 800; letter-spacing: -0.01em; }}
  .brand span {{ font-size: 11px; color: var(--muted); }}
  .search-wrap {{ position: relative; }}
  .search-wrap input {{
    background: #1e293b; color: #fff; border: 1px solid var(--border); border-radius: 6px;
    padding: 6px 10px; font-size: 12.5px; width: 210px; outline: none;
  }}
  .search-wrap input:focus {{ border-color: #38bdf8; }}
  .search-results {{
    position: absolute; top: 34px; left: 0; width: 250px; max-height: 240px; overflow-y: auto;
    background: #1e293b; border: 1px solid var(--border); border-radius: 6px; display: none;
    box-shadow: 0 10px 25px rgba(0,0,0,0.35); z-index: 50;
  }}
  .search-item {{
    padding: 7px 10px; font-size: 12px; cursor: pointer; border-bottom: 1px solid rgba(255,255,255,0.05);
  }}
  .search-item:hover {{ background: #334155; }}
  .chips {{ display: flex; flex-wrap: wrap; gap: 6px; flex: 1; align-items: center; }}
  .chip {{
    border: 1px solid var(--border); background: #1e293b; color: #e2e8f0;
    padding: 4px 9px; border-radius: 999px; font-size: 11.5px; font-weight: 600;
    cursor: pointer; display: inline-flex; align-items: center; gap: 5px; transition: all 0.15s;
  }}
  .chip:hover {{ background: #334155; }}
  .chip.active {{ background: #f8fafc; color: #0f172a; border-color: #fff; }}
  .swatch {{ width: 9px; height: 9px; border-radius: 50%; display: inline-block; }}
  .controls {{ display: flex; gap: 6px; margin-left: auto; }}
  .btn {{
    background: #1e293b; color: #f8fafc; border: 1px solid var(--border);
    border-radius: 6px; padding: 5px 10px; font-size: 12px; font-weight: 700; cursor: pointer;
  }}
  .btn:hover {{ background: #334155; }}
  #viewport {{
    flex: 1; position: relative; overflow: hidden; cursor: grab;
    background: radial-gradient(circle at center, #f1f5f9 0%, #cbd5e1 100%);
  }}
  #viewport.dragging {{ cursor: grabbing; }}
  #stage {{
    transform-origin: 0 0; position: absolute; top: 0; left: 0;
    box-shadow: 0 12px 40px rgba(15, 23, 42, 0.18); border-radius: 4px; background: #fff;
  }}
  #stage svg {{ display: block; }}
  #tooltip {{
    position: fixed; pointer-events: none; display: none; z-index: 40;
    background: var(--panel); backdrop-filter: blur(8px); color: #fff;
    border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px;
    min-width: 190px; max-width: 290px; box-shadow: 0 10px 25px rgba(0,0,0,0.3); font-size: 12px;
  }}
  #tooltip .tt-title {{ font-size: 14px; font-weight: 800; margin-bottom: 2px; }}
  #tooltip .tt-sub {{ font-size: 11px; color: var(--muted); margin-bottom: 6px; }}
  #tooltip .tt-codes {{ display: flex; gap: 4px; flex-wrap: wrap; margin-bottom: 6px; }}
  #tooltip .tt-code {{
    background: #334155; padding: 1px 6px; border-radius: 4px; font-size: 10.5px; font-weight: 700;
  }}
  #tooltip .tt-sec {{ border-top: 1px solid var(--border); padding-top: 5px; margin-top: 5px; font-size: 11px; }}
  .dimmed {{ opacity: 0.13 !important; }}
  @keyframes pulseRing {{
    0% {{ filter: drop-shadow(0 0 0px #0ea5e9); }}
    50% {{ filter: drop-shadow(0 0 10px #0284c7); }}
    100% {{ filter: drop-shadow(0 0 0px #0ea5e9); }}
  }}
  .highlighted-station {{ animation: pulseRing 1.2s ease-in-out 3; }}
  #journey-bar {{
    position: fixed; bottom: 16px; left: 50%; transform: translateX(-50%);
    display: none; align-items: center; gap: 10px; z-index: 45;
    background: var(--panel); backdrop-filter: blur(8px); color: #f8fafc;
    border: 1px solid var(--border); border-radius: 10px; padding: 9px 14px;
    box-shadow: 0 10px 30px rgba(0,0,0,0.35); font-size: 12.5px; max-width: 90vw;
  }}
  #journey-bar .jb-pill {{
    display: inline-flex; align-items: center; gap: 4px; padding: 2px 7px;
    border-radius: 999px; font-size: 11px; font-weight: 700; color: #fff;
  }}
</style>
</head>
<body>
<header>
  <div class="brand">
    <h1>{html.escape(title)}</h1>
    <span>{html.escape(subtitle or "Scroll to zoom · Drag to pan · Click station to highlight stops or trace a journey")}</span>
  </div>
  <div class="search-wrap">
    <input id="search" type="text" placeholder="Search station or code..." autocomplete="off"/>
    <div id="search-results" class="search-results"></div>
  </div>
  <div id="chips" class="chips"></div>
  <div class="controls">
    <button class="btn" id="btn-zoom-in" title="Zoom In">+</button>
    <button class="btn" id="btn-zoom-out" title="Zoom Out">−</button>
    <button class="btn" id="btn-fit" title="Reset View">Fit</button>
    <button class="btn" id="btn-dl" title="Download Clean SVG">SVG ↓</button>
  </div>
</header>
<div id="viewport">
  <div id="stage">{inline_svg}</div>
</div>
<div id="tooltip"></div>
<div id="journey-bar"></div>
<script>
const DATA = {payload_json};
const viewport = document.getElementById('viewport');
const stage = document.getElementById('stage');
const svg = stage.querySelector('svg');
const tooltip = document.getElementById('tooltip');

let scale = 1, tx = 0, ty = 0, dragging = false, sx = 0, sy = 0;

function applyTransform() {{
  stage.style.transform = `translate(${{tx}}px, ${{ty}}px) scale(${{scale}})`;
}}

function fitToScreen() {{
  const vw = viewport.clientWidth, vh = viewport.clientHeight;
  const sw = parseFloat(svg.getAttribute('width')) || 1000;
  const sh = parseFloat(svg.getAttribute('height')) || 700;
  scale = Math.min((vw - 48) / sw, (vh - 48) / sh, 1.5);
  tx = (vw - sw * scale) * 0.5;
  ty = (vh - sh * scale) * 0.5;
  applyTransform();
}}

window.addEventListener('resize', fitToScreen);
fitToScreen();

viewport.addEventListener('wheel', (e) => {{
  e.preventDefault();
  const rect = viewport.getBoundingClientRect();
  const mx = e.clientX - rect.left, my = e.clientY - rect.top;
  const factor = Math.exp(-e.deltaY * 0.0014);
  const next = Math.min(8, Math.max(0.15, scale * factor));
  tx = mx - (mx - tx) * (next / scale);
  ty = my - (my - ty) * (next / scale);
  scale = next;
  applyTransform();
}}, {{ passive: false }});

viewport.addEventListener('mousedown', (e) => {{
  dragging = true; sx = e.clientX - tx; sy = e.clientY - ty;
  viewport.classList.add('dragging');
}});
window.addEventListener('mousemove', (e) => {{
  if (!dragging) return;
  tx = e.clientX - sx; ty = e.clientY - sy;
  applyTransform();
}});
window.addEventListener('mouseup', () => {{
  dragging = false; viewport.classList.remove('dragging');
}});

document.getElementById('btn-zoom-in').onclick = () => {{
  const vw = viewport.clientWidth * 0.5, vh = viewport.clientHeight * 0.5;
  const next = Math.min(8, scale * 1.28);
  tx = vw - (vw - tx) * (next / scale); ty = vh - (vh - ty) * (next / scale);
  scale = next; applyTransform();
}};
document.getElementById('btn-zoom-out').onclick = () => {{
  const vw = viewport.clientWidth * 0.5, vh = viewport.clientHeight * 0.5;
  const next = Math.max(0.15, scale / 1.28);
  tx = vw - (vw - tx) * (next / scale); ty = vh - (vh - ty) * (next / scale);
  scale = next; applyTransform();
}};
document.getElementById('btn-fit').onclick = fitToScreen;
document.getElementById('btn-dl').onclick = () => {{
  const clone = svg.cloneNode(true);
  clone.querySelectorAll('.dimmed, .highlighted-station').forEach(el => {{
    el.classList.remove('dimmed', 'highlighted-station');
  }});
  const blob = new Blob(['<?xml version="1.0" encoding="UTF-8"?>\\n' + clone.outerHTML], {{type: 'image/svg+xml'}});
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = objUrl;
  a.download = 'route-map.svg';
  a.click();
  setTimeout(() => URL.revokeObjectURL(objUrl), 1000);
}};

function escHtml(val) {{
  return String(val == null ? '' : val)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}}

function safeColor(val) {{
  const s = String(val == null ? '' : val).trim();
  return /^#(?:[0-9a-fA-F]{{3}}|[0-9a-fA-F]{{6}})$/.test(s) ? s : '#334155';
}}

function cssEsc(val) {{
  return (window.CSS && CSS.escape) ? CSS.escape(String(val)) : String(val).replace(/["\\\\\\]]/g, '\\\\$&');
}}

// Build filter chips using safe DOM nodes (no innerHTML injection)
const chipsEl = document.getElementById('chips');
let activeFilter = null;
if (DATA.filters.length > 1) {{
  const allBtn = document.createElement('button');
  allBtn.className = 'chip active';
  allBtn.textContent = DATA.filterMode === 'service' ? 'All Services' : 'All Lines';
  allBtn.onclick = () => setFilter(null, allBtn);
  chipsEl.appendChild(allBtn);

  DATA.filters.forEach(f => {{
    const btn = document.createElement('button');
    btn.className = 'chip';
    const sw = document.createElement('span');
    sw.className = 'swatch';
    sw.style.backgroundColor = safeColor(f.color);
    btn.appendChild(sw);
    btn.appendChild(document.createTextNode(String(f.label || '')));
    btn.onclick = () => setFilter(f, btn);
    chipsEl.appendChild(btn);
  }});
}}

function setFilter(filterObj, btnEl) {{
  clearJourney(false);
  activeFilter = filterObj;
  chipsEl.querySelectorAll('.chip').forEach(c => c.classList.remove('active'));
  if (btnEl) btnEl.classList.add('active');
  const attr = DATA.filterMode === 'service' ? 'data-service-id' : 'data-line-id';
  const stopSet = filterObj ? new Set(filterObj.stops) : null;

  svg.querySelectorAll(`[${{attr}}]`).forEach(el => {{
    if (!filterObj || el.getAttribute(attr) === filterObj.id) el.classList.remove('dimmed');
    else el.classList.add('dimmed');
  }});
  svg.querySelectorAll('[data-station-id]').forEach(el => {{
    const sid = el.getAttribute('data-station-id');
    const ownSvc = el.getAttribute(attr);
    if (!filterObj) {{
      el.classList.remove('dimmed');
    }} else if (ownSvc) {{
      el.classList.toggle('dimmed', ownSvc !== filterObj.id);
    }} else {{
      el.classList.toggle('dimmed', !stopSet.has(sid));
    }}
  }});
}}

// Interactive Station Stop & Origin->Destination Journey Highlighting
const journeyBar = document.getElementById('journey-bar');
let journeyOrigin = null;
let journeyDest = null;

function clearJourney(resetDim = true) {{
  journeyOrigin = null;
  journeyDest = null;
  journeyBar.style.display = 'none';
  journeyBar.textContent = '';
  if (resetDim) {{
    svg.querySelectorAll('.dimmed').forEach(el => el.classList.remove('dimmed'));
  }}
}}

function findShortestJourney(startId, endId) {{
  const adj = DATA.adjacency || {{}};
  const queue = [{{ node: startId, path: [startId], edges: [] }}];
  const visited = new Set([startId]);
  while (queue.length) {{
    const cur = queue.shift();
    if (cur.node === endId) return cur;
    for (const edge of (adj[cur.node] || [])) {{
      if (!visited.has(edge.to)) {{
        visited.add(edge.to);
        queue.push({{ node: edge.to, path: [...cur.path, edge.to], edges: [...cur.edges, edge] }});
      }}
    }}
  }}
  return null;
}}

function highlightByStationClick(sid) {{
  const info = DATA.stations[sid];
  if (!info) return;
  const attr = DATA.filterMode === 'service' ? 'data-service-id' : 'data-line-id';

  if (journeyOrigin === sid && !journeyDest) {{
    clearJourney(true);
    return;
  }}

  if (!journeyOrigin || journeyDest) {{
    journeyOrigin = sid;
    journeyDest = null;
    const servingIds = new Set(
      DATA.filters.filter(f => (f.stops || []).includes(sid)).map(f => f.id)
    );
    const reachableStations = new Set([sid]);
    DATA.filters.forEach(f => {{
      if (servingIds.has(f.id)) (f.stops || []).forEach(st => reachableStations.add(st));
    }});
    svg.querySelectorAll(`[${{attr}}]`).forEach(el => {{
      el.classList.toggle('dimmed', !servingIds.has(el.getAttribute(attr)));
    }});
    svg.querySelectorAll('[data-station-id]').forEach(el => {{
      const sId = el.getAttribute('data-station-id');
      const ownSvc = el.getAttribute(attr);
      if (ownSvc) el.classList.toggle('dimmed', !servingIds.has(ownSvc));
      else el.classList.toggle('dimmed', !reachableStations.has(sId));
    }});

    journeyBar.textContent = '';
    const msg = document.createElement('span');
    msg.textContent = 'From: ' + info.name + ' · Showing ' + servingIds.size + ' stopping ' + (DATA.filterMode === 'service' ? 'service(s)' : 'line(s)') + ' · Click another station to trace a journey';
    const clr = document.createElement('button');
    clr.className = 'btn';
    clr.textContent = 'Clear';
    clr.onclick = () => clearJourney(true);
    journeyBar.appendChild(msg);
    journeyBar.appendChild(clr);
    journeyBar.style.display = 'flex';
    return;
  }}

  // Second station clicked: compute shortest journey
  journeyDest = sid;
  const destInfo = DATA.stations[sid];
  const origInfo = DATA.stations[journeyOrigin];
  const res = findShortestJourney(journeyOrigin, journeyDest);
  journeyBar.textContent = '';
  if (!res) {{
    const msg = document.createElement('span');
    msg.textContent = `No rail connection found between ${{origInfo.name}} and ${{destInfo.name}}.`;
    const clr = document.createElement('button');
    clr.className = 'btn';
    clr.textContent = 'Clear';
    clr.onclick = () => clearJourney(true);
    journeyBar.appendChild(msg);
    journeyBar.appendChild(clr);
    journeyBar.style.display = 'flex';
    return;
  }}

  const pathSet = new Set(res.path);
  const usedIds = new Set(res.edges.map(e => e.id).filter(id => id !== '__transfer__'));
  svg.querySelectorAll(`[${{attr}}]`).forEach(el => {{
    el.classList.toggle('dimmed', !usedIds.has(el.getAttribute(attr)));
  }});
  svg.querySelectorAll('[data-station-id]').forEach(el => {{
    const sId = el.getAttribute('data-station-id');
    el.classList.toggle('dimmed', !pathSet.has(sId));
  }});

  const summary = document.createElement('span');
  const hopCount = res.edges.filter(e => e.id !== '__transfer__').length;
  summary.textContent = `${{origInfo.name}} → ${{destInfo.name}} (${{hopCount}} stop${{hopCount === 1 ? '' : 's'}}) via `;
  journeyBar.appendChild(summary);

  const seenLegs = [];
  res.edges.forEach(e => {{
    if (e.id === '__transfer__') return;
    if (!seenLegs.length || seenLegs[seenLegs.length - 1].id !== e.id) seenLegs.push(e);
  }});
  seenLegs.forEach(leg => {{
    const pill = document.createElement('span');
    pill.className = 'jb-pill';
    pill.style.backgroundColor = safeColor(leg.color);
    pill.textContent = leg.label;
    journeyBar.appendChild(pill);
  }});
  const clr = document.createElement('button');
  clr.className = 'btn';
  clr.textContent = 'Clear';
  clr.onclick = () => clearJourney(true);
  journeyBar.appendChild(clr);
  journeyBar.style.display = 'flex';
}}

// Station hover tooltips (strictly escaped) + click-to-highlight
svg.querySelectorAll('[data-station-id]').forEach(el => {{
  el.addEventListener('click', (e) => {{
    e.stopPropagation();
    const sid = el.getAttribute('data-station-id');
    if (sid) highlightByStationClick(sid);
  }});
  el.addEventListener('mousemove', (e) => {{
    const sid = el.getAttribute('data-station-id');
    const info = DATA.stations[sid];
    if (!info) return;
    let htmlStr = `<div class="tt-title">${{escHtml(info.name)}}</div>`;
    if (info.secondary) htmlStr += `<div class="tt-sub">${{escHtml(info.secondary)}}</div>`;
    if (info.codes && info.codes.length) {{
      htmlStr += `<div class="tt-codes">` + info.codes.map(c => `<span class="tt-code">${{escHtml(c)}}</span>`).join('') + `</div>`;
    }}
    if (info.served_by && info.served_by.length) {{
      const items = info.served_by.map(sv => {{
        if (sv.type === 'pass') {{
          return `<span style="color:#64748b">─ ${{escHtml(sv.name)}} (passes)</span>`;
        }}
        const mark = sv.type === 'conditional' ? '◎' : '●';
        return `<span style="color:${{safeColor(sv.color)}};font-weight:700">${{mark}}</span> ${{escHtml(sv.name)}}`;
      }}).join('<br/>');
      htmlStr += `<div class="tt-sec">${{items}}</div>`;
    }}
    if (info.transfers && info.transfers.length) {{
      htmlStr += `<div class="tt-sec" style="color:#cbd5e1">⇄ ${{info.transfers.map(escHtml).join(' · ')}}</div>`;
    }}
    tooltip.innerHTML = htmlStr;
    tooltip.style.display = 'block';
    tooltip.style.left = Math.min(window.innerWidth - 300, e.clientX + 14) + 'px';
    tooltip.style.top = Math.min(window.innerHeight - 180, e.clientY + 14) + 'px';
  }});
  el.addEventListener('mouseleave', () => {{ tooltip.style.display = 'none'; }});
}});

// Search box (DOM-safe rendering + CSS.escape selector lookup)
const searchIn = document.getElementById('search');
const searchRes = document.getElementById('search-results');
const stationList = Object.values(DATA.stations);

searchIn.addEventListener('input', () => {{
  const q = searchIn.value.trim().toLowerCase();
  if (!q) {{ searchRes.style.display = 'none'; return; }}
  const matches = stationList.filter(s =>
    s.name.toLowerCase().includes(q) ||
    (s.secondary && s.secondary.toLowerCase().includes(q)) ||
    s.codes.some(c => c.toLowerCase().includes(q))
  ).slice(0, 12);
  if (!matches.length) {{ searchRes.style.display = 'none'; return; }}
  searchRes.textContent = '';
  matches.forEach(m => {{
    const row = document.createElement('div');
    row.className = 'search-item';
    const strong = document.createElement('strong');
    strong.textContent = m.name;
    row.appendChild(strong);
    if (m.secondary) {{
      row.appendChild(document.createTextNode(` (${{m.secondary}}) `));
    }} else {{
      row.appendChild(document.createTextNode(' '));
    }}
    if (m.codes.length) {{
      const span = document.createElement('span');
      span.style.color = '#38bdf8';
      span.textContent = m.codes.join(' ');
      row.appendChild(span);
    }}
    row.onclick = () => focusStation(m.id);
    searchRes.appendChild(row);
  }});
  searchRes.style.display = 'block';
}});

function focusStation(sid) {{
  searchRes.style.display = 'none';
  const nodes = svg.querySelectorAll(`[data-station-id="${{cssEsc(sid)}}"]`);
  if (!nodes.length) return;
  const target = nodes[0];
  const bbox = target.getBBox();
  const cx = bbox.x + bbox.width * 0.5, cy = bbox.y + bbox.height * 0.5;
  scale = Math.max(scale, 1.35);
  tx = viewport.clientWidth * 0.5 - cx * scale;
  ty = viewport.clientHeight * 0.5 - cy * scale;
  applyTransform();
  nodes.forEach(n => {{
    n.classList.remove('highlighted-station');
    void n.offsetWidth;
    n.classList.add('highlighted-station');
  }});
}}
</script>
</body>
</html>
"""
