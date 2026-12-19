"""Swiss SBB *Netzgrafik* (`netzgrafik`) — Integrated Clockface Hub-and-Spoke Timetable Diagram.

Combines schematic route topology with clockface departure/arrival minutes (`:02`, `:58`) printed
directly at the ends of every route line radiating from timed-transfer symmetry hubs (*Knotenbahnhof*
`:00 / :30`), with line stroke thickness encoding frequency (`tph`).
"""

from __future__ import annotations
import math
from collections import defaultdict
from typing import Any, Dict, List, Tuple

from .svg_primitives import (
    SvgCanvas,
    contrast_text_color,
    esc,
    estimate_text_width,
    fmt,
    sanitize_color,
)


def render_netzgrafik(spec: Dict[str, Any], style: Dict[str, Any]) -> SvgCanvas:
    meta = spec.get("meta") or {}
    title = meta.get("title", "Integrated Clockface Network Timetable (Netzgrafik)")
    subtitle = meta.get("subtitle", "Symmetrischer Taktfahrplan · Timed-Transfer Hub Minutes")
    effective_date = meta.get("effective_date", "")
    footnotes: List[str] = meta.get("footnotes") or ([] if not meta.get("footnote") else [str(meta["footnote"])])

    hubs: List[Dict[str, Any]] = spec.get("hubs") or []
    routes: List[Dict[str, Any]] = spec.get("routes") or []

    grid_size = float(style.get("grid_size", 110.0))
    xs = [float(h.get("x", 0.0)) for h in hubs] or [0.0, 6.0]
    ys = [float(h.get("y", 0.0)) for h in hubs] or [0.0, 4.0]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)

    outer_pad = 24.0
    header_h = 74.0
    margin_x = 120.0
    margin_y = 74.0
    footer_h = 56.0 + len(footnotes) * 15.0

    plot_w = max(560.0, (max_x - min_x) * grid_size)
    plot_h = max(320.0, (max_y - min_y) * grid_size)
    canvas_w = outer_pad * 2 + margin_x * 2 + plot_w
    canvas_h = outer_pad + header_h + margin_y * 2 + plot_h + footer_h + outer_pad

    canvas = SvgCanvas(canvas_w, canvas_h, style, title=title)

    header_bg = sanitize_color(style.get("header_bg"), "#111827")
    header_text = sanitize_color(style.get("header_text"), "#FFFFFF")
    accent = sanitize_color(style.get("accent_color"), "#EB0000")
    text_primary = sanitize_color(style.get("text_primary"), "#111827")
    text_secondary = sanitize_color(style.get("text_secondary"), "#475569")

    # 1. Header Banner
    inner_w = canvas_w - outer_pad * 2
    canvas.add(
        "header",
        f'<rect x="{fmt(outer_pad)}" y="{fmt(outer_pad)}" width="{fmt(inner_w)}" height="{fmt(header_h - 10)}" '
        f'rx="6" fill="{esc(header_bg)}"/>'
        f'<rect x="{fmt(outer_pad)}" y="{fmt(outer_pad)}" width="{fmt(inner_w)}" height="6" rx="3" fill="{esc(accent)}"/>'
        f'<text x="{fmt(outer_pad + 18)}" y="{fmt(outer_pad + 30)}" font-size="19.5" font-weight="800" fill="{esc(header_text)}">{esc(title)}</text>'
        f'<text x="{fmt(outer_pad + 18)}" y="{fmt(outer_pad + 50)}" font-size="11.0" font-weight="600" fill="{esc(header_text)}" fill-opacity="0.86">{esc(subtitle)}</text>',
    )
    if effective_date:
        canvas.add(
            "header",
            f'<text x="{fmt(outer_pad + inner_w - 16)}" y="{fmt(outer_pad + 36)}" text-anchor="end" '
            f'font-size="10.2" font-weight="700" fill="{esc(header_text)}" fill-opacity="0.86">{esc(effective_date)}</text>',
        )

    hub_xy: Dict[str, Tuple[float, float]] = {}
    hub_by_id: Dict[str, Dict[str, Any]] = {}
    for h in hubs:
        hid = str(h["id"])
        px = outer_pad + margin_x + (float(h.get("x", 0.0)) - min_x) * grid_size
        py = outer_pad + header_h + margin_y + (float(h.get("y", 0.0)) - min_y) * grid_size
        hub_xy[hid] = (px, py)
        hub_by_id[hid] = h

    # Group parallel routes sharing the same unordered hub pair so they fan cleanly side-by-side!
    pair_routes: Dict[Tuple[str, str], List[int]] = defaultdict(list)
    for ri, rt in enumerate(routes):
        u, v = str(rt["from"]), str(rt["to"])
        key = (u, v) if u <= v else (v, u)
        pair_routes[key].append(ri)

    # 2. Draw Route Lines, Clockface Minute Callouts (:02 / :58), & Inline Line Badges (IC 1)
    for key, r_idxs in pair_routes.items():
        n_par = len(r_idxs)
        spacing = 24.0
        for slot_i, ri in enumerate(r_idxs):
            rt = routes[ri]
            u, v = str(rt["from"]), str(rt["to"])
            if u not in hub_xy or v not in hub_xy:
                continue
            x1, y1 = hub_xy[u]
            x2, y2 = hub_xy[v]
            dx, dy = x2 - x1, y2 - y1
            length = math.hypot(dx, dy) or 1.0
            ux, uy = dx / length, dy / length
            nx, ny = -uy, ux  # left normal

            # Canonical normal direction so parallel routes never cross each other
            if u > v:
                off = -((slot_i - (n_par - 1) * 0.5) * spacing)
            else:
                off = (slot_i - (n_par - 1) * 0.5) * spacing

            ax, ay = x1 + nx * off, y1 + ny * off
            bx, by = x2 + nx * off, y2 + ny * off

            col = sanitize_color(rt.get("color"), "#EB0000")
            tph = float(rt.get("tph", 1.0))
            sw = 5.4 if tph >= 4 else (4.0 if tph >= 2 else 2.6)
            dash = ' stroke-dasharray="6,4"' if tph < 1 else ""
            code = str(rt.get("code", rt.get("line", "")))
            dep_u = str(rt.get("dep_from", ""))
            arr_u = str(rt.get("arr_from", ""))
            dep_v = str(rt.get("dep_to", ""))
            arr_v = str(rt.get("arr_to", ""))
            dur = str(rt.get("duration", ""))

            canvas.add(
                "lines",
                f'<line class="tt-dia-line" data-train-id="{esc(code or str(ri))}" data-type="{esc(rt.get("type", "ic"))}" '
                f'x1="{fmt(ax)}" y1="{fmt(ay)}" x2="{fmt(bx)}" y2="{fmt(by)}" '
                f'stroke="{esc(col)}" stroke-width="{fmt(sw)}" stroke-linecap="round"{dash}/>',
            )

            # Midpoint line badge (e.g. `IC 1`) + optional travel duration
            mx, my = (ax + bx) * 0.5, (ay + by) * 0.5
            if code:
                bw = max(32.0, estimate_text_width(code, 9.0, bold=True) + 10.0)
                canvas.add(
                    "cells",
                    f'<rect x="{fmt(mx - bw / 2)}" y="{fmt(my - 9)}" width="{fmt(bw)}" height="18" rx="3.5" fill="{esc(col)}" stroke="#FFFFFF" stroke-width="1.4"/>'
                    f'<text x="{fmt(mx)}" y="{fmt(my + 3.2)}" text-anchor="middle" font-size="8.8" font-weight="800" fill="{contrast_text_color(col)}">{esc(code)}</text>',
                )
                if dur:
                    canvas.add(
                        "annotations",
                        f'<text x="{fmt(mx)}" y="{fmt(my + 18)}" text-anchor="middle" font-size="7.8" font-weight="700" fill="{esc(text_secondary)}">{esc(dur)}</text>',
                    )

            # Clockface minute callouts near each hub end (offset cleanly outside hub pill!)
            end_inset = min(length * 0.28, 62.0)
            p_u = (ax + ux * end_inset, ay + uy * end_inset)
            p_v = (bx - ux * end_inset, by - uy * end_inset)

            for pt, d_txt, a_txt in ((p_u, dep_u, arr_u), (p_v, dep_v, arr_v)):
                if not d_txt and not a_txt:
                    continue
                # Place dep on +normal side, arr on -normal side of line
                if d_txt:
                    lx = pt[0] + nx * 11.0
                    ly = pt[1] + ny * 11.0
                    canvas.add(
                        "annotations",
                        f'<rect x="{fmt(lx - 13)}" y="{fmt(ly - 6.5)}" width="26" height="12.5" rx="2.5" fill="#FFFFFF" fill-opacity="0.92"/>'
                        f'<text class="tt-min" x="{fmt(lx)}" y="{fmt(ly + 3.2)}" text-anchor="middle" font-size="8.8" font-weight="900" fill="{esc(col)}">{esc(d_txt)}</text>',
                    )
                if a_txt:
                    lx = pt[0] - nx * 11.0
                    ly = pt[1] - ny * 11.0
                    canvas.add(
                        "annotations",
                        f'<rect x="{fmt(lx - 13)}" y="{fmt(ly - 6.5)}" width="26" height="12.5" rx="2.5" fill="#FFFFFF" fill-opacity="0.92"/>'
                        f'<text class="tt-min" x="{fmt(lx)}" y="{fmt(ly + 3.2)}" text-anchor="middle" font-size="8.4" font-weight="700" fill="{esc(text_secondary)}">{esc(a_txt)}</text>',
                    )

    # 3. Draw Timed-Transfer Hub Nodes (Knotenbahnhof)
    for h in hubs:
        hid = str(h["id"])
        px, py = hub_xy[hid]
        name = str(h.get("name", hid))
        sym = str(h.get("symmetry", ""))  # e.g. ":00 / :30"
        is_major = bool(h.get("major", True))

        w_box = max(72.0, estimate_text_width(name, 11.2, bold=True) + 22.0)
        h_box = 36.0 if sym else 26.0
        fill_c = "#111827" if is_major else "#FFFFFF"
        txt_c = "#FFFFFF" if is_major else "#111827"
        stroke_c = accent if is_major else "#334155"

        canvas.add(
            "labels",
            f'<rect x="{fmt(px - w_box / 2)}" y="{fmt(py - h_box / 2)}" width="{fmt(w_box)}" height="{fmt(h_box)}" '
            f'rx="6" fill="{fill_c}" stroke="{esc(stroke_c)}" stroke-width="{fmt(2.2 if is_major else 1.6)}"/>'
            f'<text x="{fmt(px)}" y="{fmt(py - (2.0 if sym else -4.0))}" text-anchor="middle" '
            f'font-size="11.2" font-weight="800" fill="{txt_c}">{esc(name)}</text>'
            + (
                f'<text class="tt-min" x="{fmt(px)}" y="{fmt(py + 12.0)}" text-anchor="middle" '
                f'font-size="8.6" font-weight="700" fill="{"#FDE047" if is_major else accent}">Knoten {esc(sym)}</text>'
                if sym
                else ""
            ),
        )

    # 4. Bottom Legend
    fy = canvas_h - outer_pad - footer_h + 18.0
    canvas.add(
        "legend",
        f'<line x1="{fmt(outer_pad)}" y1="{fmt(fy - 14)}" x2="{fmt(canvas_w - outer_pad)}" y2="{fmt(fy - 14)}" stroke="#E2E8F0" stroke-width="1"/>'
        f'<text x="{fmt(outer_pad + 8)}" y="{fmt(fy)}" font-size="9.4" font-weight="700" fill="{esc(text_primary)}">'
        f'Clockface Key:  Bold colored minute = Departure (:02)  ·  Muted grey minute = Arrival (:58)  ·  Line thickness = Frequency (1 / 2 / 4 tph)</text>',
    )
    for fi, fn in enumerate(footnotes):
        canvas.add(
            "legend",
            f'<text x="{fmt(outer_pad + 8)}" y="{fmt(fy + 18 + fi * 15)}" font-size="8.6" fill="{esc(text_secondary)}">{esc(fn)}</text>',
        )

    return canvas
