#!/usr/bin/env python3
"""Unified Station Pillar / Concourse Poster Composer & Linked Interactive HTML Hub.

Combines a rendered `rail-timetable` SVG and a `rail-route-map` SVG into:
  1. One publication-grade vector poster (.svg / .png / .pdf) with a shared station
     header and proportionally matched side-by-side or stacked panels.
  2. A standalone offline two-pane Interactive HTML Station Hub (.html) where
     clicking a service/train type or station cross-highlights between the timetable
     and the route map.

Usage:
  python3 compose_station_poster.py \
      --timetable-svg station.timetable.svg \
      --routemap-svg station.route-map.svg \
      --title "Mill Hill East — Northern Line Guide" \
      --subtitle "Departure Timetable & Platform Route Map" \
      --svg combined.svg --png combined.png --html combined.html
"""

from __future__ import annotations
import argparse
import html
import re
import sys
from pathlib import Path
from typing import Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from export_map import _validate_scale, export_pdf, export_png  # noqa: E402
from lib.svg_primitives import esc, fmt, sanitize_color  # noqa: E402


def _extract_svg_box_and_inner(svg_text: str, prefix: str) -> Tuple[float, float, str]:
    """Extract (width, height, inner_svg_with_scoped_ids) from an SVG string."""
    m = re.search(r'<svg[^>]*\bwidth="([0-9.]+)"[^>]*\bheight="([0-9.]+)"[^>]*>', svg_text)
    if not m:
        raise ValueError("Input SVG is missing numeric width/height attributes.")
    w, h = float(m.group(1)), float(m.group(2))
    body = svg_text[m.end() :]
    close_idx = body.rfind("</svg>")
    if close_idx != -1:
        body = body[:close_idx]

    # Scope internal IDs (e.g. shadow-soft, pinstripe-*, canvas-bg) to avoid collisions
    ids = set(re.findall(r'\bid="([^"]+)"', body))
    for old_id in sorted(ids, key=len, reverse=True):
        new_id = f"{prefix}-{old_id}"
        body = body.replace(f'id="{old_id}"', f'id="{new_id}"')
        body = body.replace(f"url(#{old_id})", f"url(#{new_id})")
        body = body.replace(f'href="#{old_id}"', f'href="#{new_id}"')
    return (w, h, body)


def compose_svg_poster(
    timetable_svg: str,
    routemap_svg: str,
    title: str = "Station Timetable & Route Map",
    subtitle: str = "",
    accent: str = "#0F172A",
    arrangement: str = "side-by-side",
) -> str:
    """Compose timetable and route-map SVGs into one clean vector poster."""
    tt_w, tt_h, tt_inner = _extract_svg_box_and_inner(timetable_svg, "tt")
    rm_w, rm_h, rm_inner = _extract_svg_box_and_inner(routemap_svg, "rm")
    safe_accent = sanitize_color(accent, "#0F172A")

    pad = 24.0
    gap = 20.0
    header_h = 74.0 if subtitle else 58.0

    if arrangement == "stacked":
        target_w = max(tt_w, rm_w)
        s_tt = target_w / tt_w
        s_rm = target_w / rm_w
        tt_dw, tt_dh = tt_w * s_tt, tt_h * s_tt
        rm_dw, rm_dh = rm_w * s_rm, rm_h * s_rm
        total_w = target_w + 2 * pad
        total_h = header_h + pad + tt_dh + gap + rm_dh + pad
        tt_x, tt_y = pad, header_h + pad
        rm_x, rm_y = pad, header_h + pad + tt_dh + gap
    else:
        # Match both panels to a harmonious shared height
        target_h = max(tt_h, rm_h)
        s_tt = target_h / tt_h
        s_rm = target_h / rm_h
        tt_dw, tt_dh = tt_w * s_tt, tt_h * s_tt
        rm_dw, rm_dh = rm_w * s_rm, rm_h * s_rm
        total_w = pad + tt_dw + gap + rm_dw + pad
        total_h = header_h + pad + target_h + pad
        tt_x, tt_y = pad, header_h + pad
        rm_x, rm_y = pad + tt_dw + gap, header_h + pad

    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{fmt(total_w)}" height="{fmt(total_h)}" '
        f'viewBox="0 0 {fmt(total_w)} {fmt(total_h)}" role="img" aria-label="{esc(title)}">',
        f"  <title>{esc(title)}</title>",
        f'  <rect id="canvas-bg" x="0" y="0" width="{fmt(total_w)}" height="{fmt(total_h)}" fill="#F1F5F9"/>',
        f'  <rect x="0" y="0" width="{fmt(total_w)}" height="{fmt(header_h)}" fill="{esc(safe_accent)}"/>',
        f'  <text x="{fmt(pad)}" y="{fmt(34.0 if subtitle else 38.0)}" font-family="Inter, -apple-system, Hiragino Sans, Noto Sans JP, sans-serif" '
        f'font-size="22" font-weight="800" fill="#FFFFFF">{esc(title)}</text>',
    ]
    if subtitle:
        parts.append(
            f'  <text x="{fmt(pad)}" y="56" font-family="Inter, -apple-system, Hiragino Sans, Noto Sans JP, sans-serif" '
            f'font-size="12.5" font-weight="500" fill="#CBD5E1">{esc(subtitle)}</text>'
        )

    # Panel cards
    parts.append(
        f'  <rect x="{fmt(tt_x - 4)}" y="{fmt(tt_y - 4)}" width="{fmt(tt_dw + 8)}" height="{fmt(tt_dh + 8)}" '
        f'rx="10" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.2"/>'
    )
    parts.append(
        f'  <rect x="{fmt(rm_x - 4)}" y="{fmt(rm_y - 4)}" width="{fmt(rm_dw + 8)}" height="{fmt(rm_dh + 8)}" '
        f'rx="10" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.2"/>'
    )
    parts.append(f'  <g id="panel-timetable" transform="translate({fmt(tt_x)},{fmt(tt_y)}) scale({fmt(s_tt)})">')
    parts.append(tt_inner)
    parts.append("  </g>")
    parts.append(f'  <g id="panel-routemap" transform="translate({fmt(rm_x)},{fmt(rm_y)}) scale({fmt(s_rm)})">')
    parts.append(rm_inner)
    parts.append("  </g>")
    parts.append("</svg>")
    return "\n".join(parts)


def build_linked_station_html(
    timetable_svg: str,
    routemap_svg: str,
    title: str = "Interactive Station Hub",
    subtitle: str = "",
) -> str:
    """Build a standalone offline two-pane HTML hub linking Timetable and Route Map SVGs."""
    tt_inline = timetable_svg.split("?>", 1)[1].lstrip() if timetable_svg.lstrip().startswith("<?xml") else timetable_svg
    rm_inline = routemap_svg.split("?>", 1)[1].lstrip() if routemap_svg.lstrip().startswith("<?xml") else routemap_svg

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data: blob:; font-src data: local; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none';"/>
<title>{html.escape(title)}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; height: 100vh; display: flex; flex-direction: column; overflow: hidden;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Hiragino Sans', 'Noto Sans JP', sans-serif;
    background: #0f172a; color: #f8fafc;
  }}
  header {{
    padding: 10px 18px; display: flex; align-items: center; justify-content: space-between;
    border-bottom: 1px solid rgba(148,163,184,0.22); background: #0f172a;
  }}
  header h1 {{ margin: 0; font-size: 16px; font-weight: 800; }}
  header p {{ margin: 2px 0 0; font-size: 11.5px; color: #94a3b8; }}
  .btn {{
    background: #1e293b; color: #f8fafc; border: 1px solid rgba(148,163,184,0.25);
    border-radius: 6px; padding: 6px 11px; font-size: 12px; font-weight: 700; cursor: pointer;
  }}
  .btn:hover {{ background: #334155; }}
  main {{
    flex: 1; display: grid; grid-template-columns: 1fr 1fr; gap: 12px; padding: 12px;
    background: #cbd5e1; overflow: hidden;
  }}
  @media (max-width: 960px) {{ main {{ grid-template-columns: 1fr; overflow-y: auto; }} }}
  .pane {{
    background: #fff; border-radius: 10px; box-shadow: 0 8px 24px rgba(15,23,42,0.12);
    display: flex; flex-direction: column; overflow: hidden;
  }}
  .pane-bar {{
    padding: 7px 12px; background: #f8fafc; border-bottom: 1px solid #e2e8f0;
    color: #334155; font-size: 12px; font-weight: 700; display: flex; justify-content: space-between;
  }}
  .pane-body {{
    flex: 1; overflow: auto; padding: 10px; display: flex; justify-content: center; align-items: flex-start;
  }}
  .pane-body svg {{ max-width: 100%; height: auto; }}
  .dimmed {{ opacity: 0.14 !important; transition: opacity 0.15s; }}
</style>
</head>
<body>
<header>
  <div>
    <h1>{html.escape(title)}</h1>
    <p>{html.escape(subtitle or "Click any train type or station to cross-highlight between Timetable and Route Map")}</p>
  </div>
  <button class="btn" id="btn-reset">Reset Highlight</button>
</header>
<main>
  <section class="pane" id="pane-tt">
    <div class="pane-bar"><span>Timetable</span><span id="tt-status">All services</span></div>
    <div class="pane-body">{tt_inline}</div>
  </section>
  <section class="pane" id="pane-rm">
    <div class="pane-bar"><span>Route Map</span><span id="rm-status">All stations</span></div>
    <div class="pane-body">{rm_inline}</div>
  </section>
</main>
<script>
const ttSvg = document.querySelector('#pane-tt svg');
const rmSvg = document.querySelector('#pane-rm svg');
const ttStatus = document.getElementById('tt-status');
const rmStatus = document.getElementById('rm-status');

function resetAll() {{
  document.querySelectorAll('.dimmed').forEach(el => el.classList.remove('dimmed'));
  ttStatus.textContent = 'All services';
  rmStatus.textContent = 'All stations';
}}

document.getElementById('btn-reset').onclick = resetAll;

// Cross-highlight by train/service type between timetable and route map
if (ttSvg && rmSvg) {{
  ttSvg.querySelectorAll('[data-type], [data-train-type]').forEach(el => {{
    el.style.cursor = 'pointer';
    el.addEventListener('click', () => {{
      const t = el.getAttribute('data-type') || el.getAttribute('data-train-type');
      if (!t) return;
      rmSvg.querySelectorAll('[data-service-id], [data-line-id]').forEach(r => {{
        const sid = r.getAttribute('data-service-id') || r.getAttribute('data-line-id');
        r.classList.toggle('dimmed', sid !== t);
      }});
      ttStatus.textContent = 'Filter: ' + t;
      rmStatus.textContent = 'Service: ' + t;
    }});
  }});

  rmSvg.querySelectorAll('[data-station-id]').forEach(el => {{
    el.addEventListener('click', () => {{
      const sid = el.getAttribute('data-station-id');
      if (!sid) return;
      const matches = ttSvg.querySelectorAll('[data-station-id]');
      if (matches.length) {{
        matches.forEach(m => m.classList.toggle('dimmed', m.getAttribute('data-station-id') !== sid));
      }}
      rmStatus.textContent = 'Station: ' + sid;
    }});
  }});
}}
</script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compose a rail-timetable SVG and rail-route-map SVG into a unified station poster & linked HTML hub."
    )
    parser.add_argument("--timetable-svg", type=Path, required=True, help="Rendered timetable .svg file")
    parser.add_argument("--routemap-svg", type=Path, required=True, help="Rendered route-map .svg file")
    parser.add_argument("--title", default="Station Timetable & Route Map", help="Unified header title")
    parser.add_argument("--subtitle", default="", help="Optional unified header subtitle")
    parser.add_argument("--accent", default="#0F172A", help="Header background hex color")
    parser.add_argument("--arrangement", choices=["side-by-side", "stacked"], default="side-by-side")
    parser.add_argument("--svg", type=Path, help="Output combined poster .svg path")
    parser.add_argument("--png", type=Path, help="Output combined poster .png path")
    parser.add_argument("--pdf", type=Path, help="Output combined poster .pdf path")
    parser.add_argument("--html", type=Path, help="Output linked interactive two-pane .html hub path")
    parser.add_argument("--scale", type=float, default=2.0, help="PNG scale factor (default: 2.0)")
    args = parser.parse_args()

    if not args.timetable_svg.exists() or not args.routemap_svg.exists():
        print("ERROR: Both --timetable-svg and --routemap-svg must exist.", file=sys.stderr)
        return 1
    if args.png:
        _validate_scale(args.scale)

    tt_svg = args.timetable_svg.read_text(encoding="utf-8")
    rm_svg = args.routemap_svg.read_text(encoding="utf-8")

    poster_svg = compose_svg_poster(
        tt_svg,
        rm_svg,
        title=args.title,
        subtitle=args.subtitle,
        accent=args.accent,
        arrangement=args.arrangement,
    )

    svg_out = args.svg or (args.png.with_suffix(".svg") if args.png else Path("station-poster.svg"))
    svg_out.parent.mkdir(parents=True, exist_ok=True)
    svg_out.write_text(poster_svg, encoding="utf-8")
    print(f"Composed Poster SVG  -> {svg_out}")

    if args.html:
        args.html.parent.mkdir(parents=True, exist_ok=True)
        args.html.write_text(
            build_linked_station_html(tt_svg, rm_svg, title=args.title, subtitle=args.subtitle),
            encoding="utf-8",
        )
        print(f"Composed Linked HTML -> {args.html}")

    if args.pdf:
        backend = export_pdf(svg_out, args.pdf)
        print(f"Exported Poster PDF  -> {args.pdf} (via {backend})")

    if args.png:
        backend = export_png(svg_out, args.png, scale=args.scale)
        print(f"Exported Poster PNG  -> {args.png} ({args.scale}x via {backend})")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
