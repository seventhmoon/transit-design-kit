"""JR East-inspired Platform Stopping & Travel-Time Guide (`platform_guide`) layout engine.

Features:
  - Platform number & direction header banner (`1·2 | 高崎線 上り | 大宮・東京・新宿・横浜方面`)
  - Origin-centric "You Are Here" highlight bar (`当駅`) with downward travel arrow
  - Cumulative travel-minute circles directly on each stopping track (e.g. `38`, `69`, `84`)
  - Optional 45-degree split-and-rejoin parallel corridor diamond (e.g. Shonan-Shinjuku vs Ueno-Tokyo)
  - Optional center loop inside the diamond (e.g. Yamanote Line)
  - Full-width dark hub bars spanning parallel tracks with white minute circles on top
  - Thin companion/feeder transfer lines running alongside the main corridor
  - Optional bottom tail branches splitting left/right at 45 degrees
"""

from __future__ import annotations
import math
from typing import Any, Dict, List, Optional, Set, Tuple

from .svg_primitives import (
    SvgCanvas,
    contrast_text_color,
    esc,
    estimate_text_width,
    fillet_polyline_path,
    fmt,
    has_cjk,
)


def _parse_stop_entry(val: Any) -> Optional[Tuple[str, str]]:
    """Parse a stop entry into (stop_type, label_text) or None if not stopping.

    Supported formats:
      - int/float (e.g. 38) -> ('stop', '38')
      - 'origin' -> ('origin', '')
      - 'stop' / True -> ('stop', '')
      - 'conditional' / 'peak' / 'hollow' -> ('conditional', '')
      - {'minutes': 38, 'type': 'stop' | 'conditional'} -> (type, '38')
      - {'label': '38', 'type': 'stop'} -> (type, '38')
    """
    if val is None or val is False or val == "pass":
        return None
    if isinstance(val, bool):
        return ("stop", "") if val else None
    if isinstance(val, (int, float)):
        return ("stop", str(int(round(val))))
    if isinstance(val, str):
        v = val.strip()
        low = v.lower()
        if low in ("origin", "here", "current"):
            return ("origin", "")
        if low in ("stop", "solid", "all"):
            return ("stop", "")
        if low in ("conditional", "partial", "peak", "hollow", "limited"):
            return ("conditional", "")
        if v.isdigit():
            return ("stop", v)
        return ("stop", v)
    if isinstance(val, dict):
        stype = str(val.get("type", "stop")).lower()
        if stype in ("pass", "skip"):
            return None
        mins = val.get("minutes", val.get("label", ""))
        label = "" if mins is None else str(mins)
        return (stype, label)
    return None


def _service_stop_map(service: Dict[str, Any]) -> Dict[str, Tuple[str, str]]:
    raw = service.get("stops", {})
    out: Dict[str, Tuple[str, str]] = {}
    if isinstance(raw, dict):
        for sid, val in raw.items():
            parsed = _parse_stop_entry(val)
            if parsed:
                out[str(sid)] = parsed
    elif isinstance(raw, list):
        for item in raw:
            if isinstance(item, str):
                out[item] = ("stop", "")
            elif isinstance(item, dict) and "station" in item:
                parsed = _parse_stop_entry(item)
                if parsed:
                    out[str(item["station"])] = parsed
    for sid in service.get("conditional_stops", []) or []:
        if str(sid) in out:
            out[str(sid)] = ("conditional", out[str(sid)][1])
        else:
            out[str(sid)] = ("conditional", "")
    return out


def _draw_minute_dot(
    canvas: SvgCanvas,
    cx: float,
    cy: float,
    color: str,
    stype: str,
    label: str,
    radius: float,
    service_id: str,
    station_id: str,
    on_dark_hub: bool = False,
) -> None:
    data_attr = f' data-service-id="{esc(service_id)}" data-station-id="{esc(station_id)}"'
    if stype == "origin":
        canvas.add(
            "stations",
            f'<g{data_attr}>'
            f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(radius + 1.0)}" fill="#FFFFFF" '
            f'stroke="{esc(color)}" stroke-width="2.4"/>'
            f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(radius * 0.48)}" fill="{esc(color)}"/>'
            f"</g>",
        )
        return

    if stype == "conditional":
        stroke_c = "#FFFFFF" if on_dark_hub else color
        canvas.add(
            "stations",
            f'<g{data_attr}>'
            f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(radius)}" fill="#FFFFFF" '
            f'stroke="{esc(stroke_c)}" stroke-width="1.9" stroke-dasharray="2.6,1.6"/>'
            + (
                f'<text x="{fmt(cx)}" y="{fmt(cy + 2.8)}" text-anchor="middle" '
                f'font-size="{fmt(7.6 if len(label) <= 2 else 6.4)}" font-weight="800" fill="#1E293B">{esc(label)}</text>'
                if label
                else ""
            )
            + "</g>",
        )
        return

    # Standard stop with optional cumulative travel-minute numeral
    ring_stroke = "#1E293B" if on_dark_hub else color
    if label:
        fs = 8.0 if len(label) <= 2 else 6.6
        canvas.add(
            "stations",
            f'<g{data_attr}>'
            f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(radius)}" fill="#FFFFFF" '
            f'stroke="{esc(ring_stroke)}" stroke-width="1.8"/>'
            f'<text x="{fmt(cx)}" y="{fmt(cy + fs * 0.36)}" text-anchor="middle" '
            f'font-size="{fmt(fs)}" font-weight="800" fill="#111827">{esc(label)}</text>'
            f"</g>",
        )
    else:
        canvas.add(
            "stations",
            f'<g{data_attr}>'
            f'<circle cx="{fmt(cx)}" cy="{fmt(cy)}" r="{fmt(radius * 0.72)}" fill="#FFFFFF" '
            f'stroke="{esc(ring_stroke)}" stroke-width="2.0"/>'
            f"</g>",
        )


def render_platform_guide(spec: Dict[str, Any], style: Dict[str, Any]) -> SvgCanvas:
    """Compile a JR East-style platform stopping & cumulative travel-time diagram."""
    meta = spec.get("meta") or {}
    platform_num = str(meta.get("platform", "")).strip()
    title = meta.get("title", "Platform Route & Travel-Time Guide")
    subtitle = meta.get("subtitle", "")
    direction_label = meta.get("direction_label", "")
    origin_badge_text = meta.get("origin_badge", "当駅")
    footnote = meta.get("footnote", meta.get("conditional_note", ""))

    # Build station registry (top-level + tail_branches)
    stations_list: List[Dict[str, Any]] = spec.get("stations") or []
    station_by_id: Dict[str, Dict[str, Any]] = {s["id"]: s for s in stations_list}

    corridor = spec.get("corridor") or {}
    tail_branches: List[Dict[str, Any]] = corridor.get("tail_branches") or spec.get("branches") or []
    for tb in tail_branches:
        for bs in tb.get("stations") or []:
            if isinstance(bs, dict) and bs["id"] not in station_by_id:
                station_by_id[bs["id"]] = bs

    services: List[Dict[str, Any]] = spec.get("services") or []
    if not services:
        services = [
            {
                "id": "local",
                "name": "Local",
                "color": style.get("accent_color", "#F68B1E"),
                "stops": {s["id"]: "stop" for s in stations_list},
            }
        ]
    svc_stops = {sv["id"]: _service_stop_map(sv) for sv in services}

    # Resolve corridor sections: top, optional split {left, right, center_loop}, optional bottom
    top_ids: List[str] = [str(x) for x in (corridor.get("top") or []) if str(x) in station_by_id]
    split_cfg: Dict[str, Any] = corridor.get("split") or {}
    left_ids: List[str] = [str(x) for x in (split_cfg.get("left") or []) if str(x) in station_by_id]
    right_ids: List[str] = [str(x) for x in (split_cfg.get("right") or []) if str(x) in station_by_id]
    bottom_ids: List[str] = [str(x) for x in (corridor.get("bottom") or []) if str(x) in station_by_id]

    has_split = bool(left_ids and right_ids)
    if not top_ids and not has_split and not bottom_ids:
        # Simple linear platform guide using stations array directly
        tb_ids: Set[str] = set()
        for tb in tail_branches:
            for bs in tb.get("stations") or []:
                tb_ids.add(bs["id"] if isinstance(bs, dict) else str(bs))
        top_ids = [s["id"] for s in stations_list if s["id"] not in tb_ids]

    # Partition services into left vs right groups (if split is present)
    left_svcs: List[Dict[str, Any]] = []
    right_svcs: List[Dict[str, Any]] = []
    if has_split:
        for idx, sv in enumerate(services):
            grp = str(sv.get("group", "")).lower()
            if grp == "left":
                left_svcs.append(sv)
            elif grp == "right":
                right_svcs.append(sv)
            else:
                # Auto-detect by which arm has more stops
                smap = svc_stops[sv["id"]]
                lc = sum(1 for sid in left_ids if sid in smap)
                rc = sum(1 for sid in right_ids if sid in smap)
                if lc > rc or (lc == rc and idx < len(services) / 2):
                    left_svcs.append(sv)
                else:
                    right_svcs.append(sv)
        ordered_services = left_svcs + right_svcs
    else:
        ordered_services = list(services)
        left_svcs = []
        right_svcs = ordered_services

    # Dimensions & typography
    station_pitch = float(style.get("station_pitch", 27.0))
    band_pitch = float(style.get("band_pitch", 20.0))
    track_w = float(style.get("track_width", 13.5))
    dot_r = max(6.8, min(8.6, track_w * 0.58))
    corner_r = float(style.get("corner_radius", 14.0))
    accent_color = style.get("accent_color", "#008940")
    origin_color = style.get("origin_color", "#991B1B")
    hub_fill = style.get("hub_fill", "#1E293B")
    hub_text = style.get("hub_text", "#FFFFFF")
    text_primary = style.get("text_primary", "#111827")
    text_secondary = style.get("text_secondary", "#475569")

    n_svc = len(ordered_services)
    n_left = len(left_svcs)
    n_right = len(right_svcs)
    trunk_w = max(band_pitch, (n_svc - 1) * band_pitch + track_w)

    center_loop = split_cfg.get("center_loop") if has_split else None
    default_split_gap = 205.0 if center_loop else 120.0
    split_gap = float(style.get("split_gap", default_split_gap)) if has_split else 0.0

    # Measure label widths on left & right sides
    def _st_label_w(sid: str) -> float:
        st = station_by_id.get(sid, {})
        w1 = estimate_text_width(st.get("name", sid), 11.5, bold=bool(st.get("hub") or st.get("origin")))
        w2 = estimate_text_width(st.get("name_secondary", ""), 8.8) if st.get("name_secondary") else 0.0
        return w1 + (w2 + 8.0 if w2 else 0.0) + 18.0

    left_label_w = max([_st_label_w(sid) for sid in left_ids] + [110.0]) if has_split else 95.0
    right_label_w = max(
        [_st_label_w(sid) for sid in (top_ids + right_ids + bottom_ids)] + [140.0]
    )

    companion_lines: List[Dict[str, Any]] = spec.get("companion_lines") or []
    left_comp_count = sum(1 for c in companion_lines if str(c.get("side", "left")).lower() == "left")
    right_comp_count = sum(1 for c in companion_lines if str(c.get("side", "right")).lower() == "right")

    left_margin = 36.0 + left_label_w + (left_comp_count * 24.0 if left_comp_count else 0.0)
    right_margin = 36.0 + right_label_w + (right_comp_count * 24.0 if right_comp_count else 0.0)

    # X geometry
    left_arm_w = max(0.0, (n_left - 1) * band_pitch + track_w) if n_left else 0.0
    right_arm_w = max(0.0, (n_right - 1) * band_pitch + track_w) if n_right else 0.0

    if has_split:
        total_split_span = left_arm_w + split_gap + right_arm_w
        trunk_cx = left_margin + left_arm_w + split_gap * 0.5
        canvas_w = max(560.0, left_margin + total_split_span + right_margin)
    else:
        trunk_cx = left_margin + trunk_w * 0.5
        canvas_w = max(460.0, left_margin + trunk_w + right_margin)

    # Service band X positions in trunk vs split
    trunk_x: Dict[str, float] = {}
    for i, sv in enumerate(ordered_services):
        trunk_x[sv["id"]] = trunk_cx - (n_svc - 1) * band_pitch * 0.5 + i * band_pitch

    split_x: Dict[str, float] = {}
    if has_split:
        left_inner_target = trunk_cx - split_gap * 0.5 - track_w * 0.5
        right_inner_target = trunk_cx + split_gap * 0.5 + track_w * 0.5
        # Keep uniform shift for left arm and right arm so parallel bands stay 100% equidistant
        left_shift = left_inner_target - trunk_x[left_svcs[-1]["id"]] if left_svcs else 0.0
        right_shift = right_inner_target - trunk_x[right_svcs[0]["id"]] if right_svcs else 0.0
        for sv in left_svcs:
            split_x[sv["id"]] = trunk_x[sv["id"]] + left_shift
        for sv in right_svcs:
            split_x[sv["id"]] = trunk_x[sv["id"]] + right_shift
    else:
        split_x = dict(trunk_x)

    # Y coordinate layout
    header_h = 84.0
    group_header_h = 62.0
    y_cursor = header_h + group_header_h + 18.0

    station_y: Dict[str, float] = {}
    station_zone: Dict[str, str] = {}  # 'top' | 'left' | 'right' | 'bottom' | 'tail_left' | 'tail_right'

    # Top trunk
    for sid in top_ids:
        station_y[sid] = y_cursor
        station_zone[sid] = "top"
        y_cursor += station_pitch

    y_top_end = station_y[top_ids[-1]] if top_ids else y_cursor

    # Split diamond section
    diag_dy = 0.0
    y_split_start = y_cursor
    y_split_end = y_cursor
    if has_split:
        max_shift = max(abs(split_x[sv["id"]] - trunk_x[sv["id"]]) for sv in ordered_services)
        diag_dy = max(46.0, min(92.0, max_shift * 0.78))
        y_split_start = y_top_end + diag_dy + 16.0
        n_arm_rows = max(len(left_ids), len(right_ids))
        arm_span = max(station_pitch * 2, (n_arm_rows - 1) * station_pitch * 1.18)
        if center_loop:
            n_loop = max(len(center_loop.get("stations_left") or []), len(center_loop.get("stations_right") or []))
            arm_span = max(arm_span, n_loop * 22.0 + 36.0)
        for i, sid in enumerate(left_ids):
            t = i / max(1, len(left_ids) - 1) if len(left_ids) > 1 else 0.5
            station_y[sid] = y_split_start + t * arm_span
            station_zone[sid] = "left"
        for i, sid in enumerate(right_ids):
            t = i / max(1, len(right_ids) - 1) if len(right_ids) > 1 else 0.5
            station_y[sid] = y_split_start + t * arm_span
            station_zone[sid] = "right"
        y_split_end = y_split_start + arm_span
        y_cursor = y_split_end + diag_dy + 18.0

    # Bottom rejoined trunk
    for sid in bottom_ids:
        station_y[sid] = y_cursor
        station_zone[sid] = "bottom"
        y_cursor += station_pitch

    y_bottom_end = station_y[bottom_ids[-1]] if bottom_ids else (y_split_end if has_split else y_top_end)

    # Tail branches at the bottom (splitting left & right)
    tail_branch_geo: List[Dict[str, Any]] = []
    max_tail_y = y_bottom_end
    if tail_branches:
        tail_diag_dy = 36.0
        tail_dx = 54.0
        for tb in tail_branches:
            side = str(tb.get("side", "left")).lower()
            tb_sids = [bs["id"] if isinstance(bs, dict) else str(bs) for bs in (tb.get("stations") or [])]
            if not tb_sids:
                continue
            tb_svcs = [sv for sv in ordered_services if sv["id"] in (tb.get("services") or [])]
            if not tb_svcs:
                # Auto-pick services that stop on this tail branch
                tb_svcs = [sv for sv in ordered_services if any(sid in svc_stops[sv["id"]] for sid in tb_sids)]
            if not tb_svcs:
                tb_svcs = ordered_services[:1] if side == "left" else ordered_services[-1:]
            sign = -1.0 if side == "left" else 1.0
            bx_center = trunk_cx + sign * (trunk_w * 0.5 + tail_dx)
            bx_map: Dict[str, float] = {}
            for i, sv in enumerate(tb_svcs):
                bx_map[sv["id"]] = bx_center - (len(tb_svcs) - 1) * band_pitch * 0.5 + i * band_pitch
            ty = y_bottom_end + tail_diag_dy + 12.0
            for sid in tb_sids:
                station_y[sid] = ty
                station_zone[sid] = f"tail_{side}"
                ty += station_pitch
            max_tail_y = max(max_tail_y, ty - station_pitch)
            tail_branch_geo.append(
                {
                    "branch": tb,
                    "side": side,
                    "sids": tb_sids,
                    "svcs": tb_svcs,
                    "bx_map": bx_map,
                    "start_y": y_bottom_end,
                    "first_y": y_bottom_end + tail_diag_dy + 12.0,
                    "end_y": ty - station_pitch,
                }
            )

    footer_h = (80.0 if len(ordered_services) > 4 else 62.0) if footnote else (54.0 if len(ordered_services) > 4 else 36.0)
    canvas_h = max_tail_y + 38.0 + footer_h

    canvas = SvgCanvas(canvas_w, canvas_h, style)

    # ------------------------------------------------------------------
    # 1. PLATFORM SIGN HEADER BANNER (JR East Station Pillar Style)
    # ------------------------------------------------------------------
    canvas.add(
        "backdrop",
        f'<rect x="16" y="12" width="{fmt(canvas_w - 32)}" height="66" rx="6" '
        f'fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.2"/>',
    )
    canvas.add(
        "backdrop",
        f'<rect x="16" y="12" width="{fmt(canvas_w - 32)}" height="6" rx="2" fill="{esc(accent_color)}"/>',
    )
    title_x = 30.0
    if platform_num:
        pbox_w = max(56.0, estimate_text_width(platform_num, 24.0, bold=True) + 22.0)
        canvas.add(
            "legend",
            f'<rect x="26" y="24" width="{fmt(pbox_w)}" height="46" rx="5" fill="#1E293B"/>'
            f'<text x="{fmt(26 + pbox_w / 2)}" y="56" text-anchor="middle" '
            f'font-size="24" font-weight="800" fill="#FFFFFF">{esc(platform_num)}</text>',
        )
        title_x = 26.0 + pbox_w + 14.0

    canvas.add(
        "legend",
        f'<text x="{fmt(title_x)}" y="43" font-size="18.5" font-weight="800" fill="{esc(text_primary)}">{esc(title)}</text>',
    )
    sub_line = "  ·  ".join([p for p in (direction_label, subtitle) if p])
    if sub_line:
        canvas.add(
            "legend",
            f'<text x="{fmt(title_x)}" y="62" font-size="10.2" font-weight="600" fill="{esc(text_secondary)}">{esc(sub_line)}</text>',
        )

    # Column / Service-Group Headers above top trunk
    hdr_y = header_h + 10.0
    if has_split and left_svcs and right_svcs:
        lx_min = trunk_x[left_svcs[0]["id"]] - track_w * 0.5
        lx_max = trunk_x[left_svcs[-1]["id"]] + track_w * 0.5
        rx_min = trunk_x[right_svcs[0]["id"]] - track_w * 0.5
        rx_max = trunk_x[right_svcs[-1]["id"]] + track_w * 0.5

        l_title = left_svcs[0].get("group_title", "")
        l_sub = left_svcs[0].get("group_subtitle", "")
        r_title = right_svcs[0].get("group_title", "")
        r_sub = right_svcs[0].get("group_subtitle", "")

        if l_title:
            canvas.add(
                "legend",
                f'<text x="{fmt(lx_min - 8)}" y="{fmt(hdr_y + 10)}" text-anchor="end" '
                f'font-size="11" font-weight="800" fill="{esc(left_svcs[0].get("color", text_primary))}">{esc(l_title)}</text>',
            )
            if l_sub:
                canvas.add(
                    "legend",
                    f'<text x="{fmt(lx_min - 8)}" y="{fmt(hdr_y + 23)}" text-anchor="end" '
                    f'font-size="8.6" font-weight="600" fill="{esc(text_secondary)}">{esc(l_sub)}</text>',
                )
        if r_title:
            canvas.add(
                "legend",
                f'<text x="{fmt(rx_max + 8)}" y="{fmt(hdr_y + 10)}" text-anchor="start" '
                f'font-size="11" font-weight="800" fill="{esc(right_svcs[0].get("color", text_primary))}">{esc(r_title)}</text>',
            )
            if r_sub:
                canvas.add(
                    "legend",
                    f'<text x="{fmt(rx_max + 8)}" y="{fmt(hdr_y + 23)}" text-anchor="start" '
                    f'font-size="8.6" font-weight="600" fill="{esc(text_secondary)}">{esc(r_sub)}</text>',
                )

    # Individual service-tier chips directly above each band (vertical for CJK, upright for Latin codes)
    chip_y = header_h + 30.0
    for sv in ordered_services:
        bx = trunk_x[sv["id"]]
        scol = sv.get("color", accent_color)
        sname = sv.get("short_name", sv.get("name", sv["id"]))
        cw = max(16.0, band_pitch - 3.0)
        if has_cjk(sname):
            canvas.add(
                "legend",
                f'<g data-service-id="{esc(sv["id"])}">'
                f'<rect x="{fmt(bx - cw / 2)}" y="{fmt(chip_y)}" width="{fmt(cw)}" height="28" rx="3" fill="{esc(scol)}"/>'
                f'<text x="{fmt(bx)}" y="{fmt(chip_y + 14)}" text-anchor="middle" '
                f'font-size="7.4" font-weight="800" fill="{contrast_text_color(scol)}" '
                f'writing-mode="tb" glyph-orientation-vertical="0">{esc(sname[:4])}</text>'
                f"</g>",
            )
        else:
            canvas.add(
                "legend",
                f'<g data-service-id="{esc(sv["id"])}">'
                f'<rect x="{fmt(bx - cw / 2)}" y="{fmt(chip_y + 4)}" width="{fmt(cw)}" height="22" rx="3.5" fill="{esc(scol)}"/>'
                f'<text x="{fmt(bx)}" y="{fmt(chip_y + 18.2)}" text-anchor="middle" '
                f'font-size="8.4" font-weight="800" fill="{contrast_text_color(scol)}">{esc(sname[:3])}</text>'
                f"</g>",
            )

    # ------------------------------------------------------------------
    # 2. THIN COMPANION / FEEDER TRANSFER LINES (Background Context)
    # ------------------------------------------------------------------
    # Compute top/bottom trunk label extent so right-side companion lines never collide with trunk labels
    trunk_right_edge = trunk_x[ordered_services[-1]["id"]] + track_w * 0.5
    top_bottom_max_lbl = max([_st_label_w(sid) for sid in (top_ids + bottom_ids)] + [90.0])
    trunk_label_right_clear = trunk_right_edge + top_bottom_max_lbl + 18.0

    comp_lane_left = 0
    comp_lane_right = 0
    for cl in companion_lines:
        side = str(cl.get("side", "left")).lower()
        from_sid = str(cl.get("from_station", ""))
        to_sid = str(cl.get("to_station", ""))
        if to_sid not in station_y:
            continue
        if from_sid and from_sid not in station_y:
            continue
        col = cl.get("color", "#64748B")
        y2 = station_y[to_sid]
        y1 = station_y[from_sid] if from_sid else max(header_h + 20.0, y2 - float(cl.get("span_y", 145.0)))
        if side == "left":
            comp_lane_left += 1
            outer_x = (
                (split_x[left_svcs[0]["id"]] if (has_split and left_svcs) else trunk_x[ordered_services[0]["id"]])
                - track_w * 0.5
                - 22.0
                - (comp_lane_left - 1) * 16.0
            )
            x1_anchor = (
                split_x[left_svcs[0]["id"]]
                if (from_sid and station_zone.get(from_sid) == "left" and left_svcs)
                else trunk_x[ordered_services[0]["id"]]
            )
            x2_anchor = (
                split_x[left_svcs[0]["id"]]
                if station_zone[to_sid] == "left" and left_svcs
                else trunk_x[ordered_services[0]["id"]]
            )
        else:
            comp_lane_right += 1
            base_right = (
                (split_x[right_svcs[-1]["id"]] if (has_split and right_svcs) else trunk_x[ordered_services[-1]["id"]])
                + track_w * 0.5
                + 22.0
            )
            outer_x = max(base_right, trunk_label_right_clear) + (comp_lane_right - 1) * 16.0
            x1_anchor = (
                split_x[right_svcs[-1]["id"]]
                if (from_sid and station_zone.get(from_sid) == "right" and right_svcs)
                else trunk_x[ordered_services[-1]["id"]]
            )
            x2_anchor = (
                split_x[right_svcs[-1]["id"]]
                if station_zone[to_sid] == "right" and right_svcs
                else trunk_x[ordered_services[-1]["id"]]
            )

        if from_sid:
            pts = [
                (x1_anchor, y1),
                (outer_x, y1 + 10.0),
                (outer_x, y2 - 10.0),
                (x2_anchor, y2),
            ]
        else:
            # Open-ended upstream merging branch (e.g. Edgware / High Barnet branches feeding into trunk)
            pts = [
                (outer_x, y1),
                (outer_x, y2 - 12.0),
                (x2_anchor, y2),
            ]
        path_d = fillet_polyline_path(pts, base_radius=8.0)
        canvas.add(
            "context",
            f'<path d="{path_d}" fill="none" stroke="{esc(col)}" stroke-width="3.6" '
            f'stroke-linecap="round" stroke-linejoin="round" opacity="0.88"/>',
        )
        # Optional intermediate feeder station ticks along open-ended companion branch
        feeder_sts = cl.get("stations") or []
        if feeder_sts:
            span_avail = max(30.0, (y2 - 16.0) - y1)
            for fi, fst in enumerate(feeder_sts):
                fy = y1 + (fi / max(1, len(feeder_sts) - 1)) * span_avail if len(feeder_sts) > 1 else y1
                fname = fst.get("name", fst) if isinstance(fst, dict) else str(fst)
                tx_f = (outer_x - 7.0) if side == "left" else (outer_x + 7.0)
                anc_f = "end" if side == "left" else "start"
                canvas.add(
                    "context",
                    f'<circle cx="{fmt(outer_x)}" cy="{fmt(fy)}" r="2.6" fill="#FFFFFF" stroke="{esc(col)}" stroke-width="1.5"/>'
                    f'<text x="{fmt(tx_f)}" y="{fmt(fy + 2.8)}" text-anchor="{anc_f}" '
                    f'font-size="7.6" font-weight="600" fill="{esc(text_secondary)}">{esc(fname)}</text>',
                )
        # Companion line name badge
        lbl_sid = str(cl.get("label_at", ""))
        ly = (y1 - 14.0) if feeder_sts else station_y.get(lbl_sid, (y1 + y2) * 0.5)
        cname = cl.get("name", cl.get("id", ""))
        csub = cl.get("name_secondary", "")
        pill_w = max(48.0, estimate_text_width(cname, 8.2, bold=True) + 12.0)
        if feeder_sts:
            px = (outer_x - pill_w + 4.0) if side == "left" else (outer_x - 4.0)
        else:
            px = (outer_x - pill_w - 6.0) if side == "left" else (outer_x + 6.0)
        canvas.add(
            "context",
            f'<rect x="{fmt(px)}" y="{fmt(ly - 8.5)}" width="{fmt(pill_w)}" height="16.5" rx="3" fill="{esc(col)}"/>'
            f'<text x="{fmt(px + pill_w / 2)}" y="{fmt(ly + 2.8)}" text-anchor="middle" '
            f'font-size="8.0" font-weight="700" fill="{contrast_text_color(col)}">{esc(cname)}</text>',
        )
        if csub and not feeder_sts:
            canvas.add(
                "context",
                f'<text x="{fmt(px + pill_w / 2)}" y="{fmt(ly + 16.5)}" text-anchor="middle" '
                f'font-size="7.0" font-weight="600" fill="{esc(text_secondary)}">{esc(csub)}</text>',
            )

    # ------------------------------------------------------------------
    # 3. CENTER LOOP INSIDE THE SPLIT DIAMOND (e.g. Yamanote Line)
    # ------------------------------------------------------------------
    if center_loop and has_split:
        loop_col = center_loop.get("color", "#80C342")
        loop_name = center_loop.get("name", "Loop Line")
        loop_sub = center_loop.get("name_secondary", "")
        loop_w = max(84.0, split_gap - 54.0)
        loop_x = trunk_cx - loop_w * 0.5
        loop_y = y_split_start - 6.0
        loop_h = (y_split_end - y_split_start) + 12.0
        canvas.add(
            "context",
            f'<rect x="{fmt(loop_x)}" y="{fmt(loop_y)}" width="{fmt(loop_w)}" height="{fmt(loop_h)}" '
            f'rx="22" fill="#F7FEE7" fill-opacity="0.55" stroke="{esc(loop_col)}" stroke-width="4.2"/>',
        )
        # Loop title badge at center
        mid_ly = loop_y + loop_h * 0.5
        canvas.add(
            "context",
            f'<rect x="{fmt(trunk_cx - 34)}" y="{fmt(mid_ly - 14)}" width="68" height="28" rx="5" '
            f'fill="#FFFFFF" stroke="{esc(loop_col)}" stroke-width="1.5"/>'
            f'<text x="{fmt(trunk_cx)}" y="{fmt(mid_ly - 1)}" text-anchor="middle" '
            f'font-size="9.0" font-weight="800" fill="#166534">{esc(loop_name)}</text>'
            + (
                f'<text x="{fmt(trunk_cx)}" y="{fmt(mid_ly + 9.5)}" text-anchor="middle" '
                f'font-size="7.2" font-weight="600" fill="#4D7C0F">{esc(loop_sub)}</text>'
                if loop_sub
                else ""
            ),
        )
        # Small station dots along left & right edges of the center loop
        l_loop_sts = center_loop.get("stations_left") or []
        for idx, ls in enumerate(l_loop_sts):
            t = (idx + 0.5) / max(1, len(l_loop_sts))
            sy = loop_y + 18.0 + t * (loop_h - 36.0)
            sname = ls.get("name", ls) if isinstance(ls, dict) else str(ls)
            canvas.add(
                "context",
                f'<circle cx="{fmt(loop_x)}" cy="{fmt(sy)}" r="2.8" fill="#FFFFFF" stroke="{esc(loop_col)}" stroke-width="1.5"/>'
                f'<text x="{fmt(loop_x + 6)}" y="{fmt(sy + 2.6)}" text-anchor="start" '
                f'font-size="7.2" font-weight="600" fill="#374151">{esc(sname)}</text>',
            )
        r_loop_sts = center_loop.get("stations_right") or []
        for idx, rs in enumerate(r_loop_sts):
            t = (idx + 0.5) / max(1, len(r_loop_sts))
            sy = loop_y + 18.0 + t * (loop_h - 36.0)
            sname = rs.get("name", rs) if isinstance(rs, dict) else str(rs)
            canvas.add(
                "context",
                f'<circle cx="{fmt(loop_x + loop_w)}" cy="{fmt(sy)}" r="2.8" fill="#FFFFFF" stroke="{esc(loop_col)}" stroke-width="1.5"/>'
                f'<text x="{fmt(loop_x + loop_w - 6)}" y="{fmt(sy + 2.6)}" text-anchor="end" '
                f'font-size="7.2" font-weight="600" fill="#374151">{esc(sname)}</text>',
            )

    # Optional cross-diamond interchange links (e.g. Euston connecting Charing Cross & Bank arms)
    for xlink in (split_cfg.get("cross_links") or []) if has_split else []:
        lsid = str(xlink.get("left", ""))
        rsid = str(xlink.get("right", ""))
        if lsid in station_y and rsid in station_y and left_svcs and right_svcs:
            ly_c = station_y[lsid]
            ry_c = station_y[rsid]
            lx_c = split_x[left_svcs[-1]["id"]] + track_w * 0.5 + 3.0
            rx_c = split_x[right_svcs[0]["id"]] - track_w * 0.5 - 3.0
            canvas.add(
                "context",
                f'<line x1="{fmt(lx_c)}" y1="{fmt(ly_c)}" x2="{fmt(rx_c)}" y2="{fmt(ry_c)}" '
                f'stroke="#64748B" stroke-width="2.2" stroke-dasharray="4,3"/>',
            )
            xlbl = xlink.get("label", "")
            if xlbl:
                mx_c = (lx_c + rx_c) * 0.5
                my_c = (ly_c + ry_c) * 0.5
                ang_c = math.degrees(math.atan2(ry_c - ly_c, rx_c - lx_c))
                canvas.add(
                    "context",
                    f'<text x="{fmt(mx_c)}" y="{fmt(my_c - 6)}" text-anchor="middle" '
                    f'transform="rotate({fmt(ang_c)} {fmt(mx_c)} {fmt(my_c - 6)})" '
                    f'font-size="7.8" font-weight="700" fill="#475569">{esc(xlbl)}</text>',
                )

    # ------------------------------------------------------------------
    # 4. PRIMARY SERVICE BANDS (Top -> Split Diamond -> Bottom -> Tail)
    # ------------------------------------------------------------------
    top_band_start_y = (station_y[top_ids[0]] if top_ids else y_split_start) - 10.0

    # Track each service's maximum Y extent on trunk/split so early-terminating bands don't stretch lower hub bars
    svc_max_y: Dict[str, float] = {}

    for sv in ordered_services:
        sv_id = sv["id"]
        scol = sv.get("color", accent_color)
        smap = svc_stops[sv_id]
        tx = trunk_x[sv_id]
        sx = split_x[sv_id]

        # Determine which sections this service reaches
        has_split_stop = any(sid in smap for sid in (left_ids + right_ids))
        has_bottom = any(sid in smap for sid in bottom_ids)
        has_tail = any(sv in tbg["svcs"] for tbg in tail_branch_geo)
        last_bottom_y = y_bottom_end
        if has_bottom and not has_tail:
            stopping_bottom = [sid for sid in bottom_ids if sid in smap]
            if stopping_bottom:
                last_bottom_y = station_y[stopping_bottom[-1]]

        pts: List[Tuple[float, float]] = [(tx, top_band_start_y)]
        if has_split and (has_split_stop or has_bottom or has_tail):
            # Top vertical -> 45 deg diagonal into split -> vertical through arm -> 45 deg rejoin
            pts.append((tx, y_top_end + 8.0))
            pts.append((sx, y_split_start - 10.0))
            pts.append((sx, y_split_end + 10.0))
            if bottom_ids and (has_bottom or has_tail):
                pts.append((tx, station_y[bottom_ids[0]] - 8.0))
                pts.append((tx, last_bottom_y))
                svc_max_y[sv_id] = max_tail_y if has_tail else last_bottom_y
            else:
                svc_max_y[sv_id] = y_split_end
        else:
            # Early-terminating shuttle/depot service on top trunk (or non-split layout)
            stopping_top = [sid for sid in top_ids if sid in smap]
            if stopping_top and not bottom_ids:
                end_y = station_y[stopping_top[-1]]
            elif stopping_top and not (has_split_stop or has_bottom or has_tail):
                end_y = station_y[stopping_top[-1]]
            else:
                end_y = last_bottom_y if bottom_ids else y_top_end
            pts.append((tx, end_y))
            svc_max_y[sv_id] = max_tail_y if has_tail else end_y

        path_d = fillet_polyline_path(pts, base_radius=corner_r)
        canvas.add(
            "tracks",
            f'<path d="{path_d}" class="route-track" data-service-id="{esc(sv_id)}" '
            f'fill="none" stroke="{esc(scol)}" stroke-width="{fmt(track_w)}" '
            f'stroke-linecap="round" stroke-linejoin="round"/>',
        )

    # Tail branches at bottom
    for tbg in tail_branch_geo:
        tb = tbg["branch"]
        b_svcs = tbg["svcs"]
        bx_map = tbg["bx_map"]
        for sv in b_svcs:
            sv_id = sv["id"]
            scol = sv.get("color", tb.get("color", accent_color))
            tx = trunk_x[sv_id]
            bx = bx_map[sv_id]
            # Trim tail branch to this service's last stop on the tail branch
            smap = svc_stops[sv_id]
            stopping_tail = [sid for sid in tbg["sids"] if sid in smap]
            sv_end_y = station_y[stopping_tail[-1]] if stopping_tail else tbg["end_y"]
            pts = [
                (tx, tbg["start_y"]),
                (tx, tbg["start_y"] + 8.0),
                (bx, tbg["first_y"] - 8.0),
                (bx, sv_end_y),
            ]
            path_d = fillet_polyline_path(pts, base_radius=corner_r * 0.85)
            canvas.add(
                "tracks",
                f'<path d="{path_d}" class="route-track" data-service-id="{esc(sv_id)}" '
                f'fill="none" stroke="{esc(scol)}" stroke-width="{fmt(track_w)}" '
                f'stroke-linecap="round" stroke-linejoin="round"/>',
            )
        # Branch title tag
        bname = tb.get("name", "")
        if bname:
            side = tbg["side"]
            xs = list(bx_map.values())
            tag_x = (min(xs) - track_w * 0.5 - 8.0) if side == "left" else (max(xs) + track_w * 0.5 + 8.0)
            anchor = "end" if side == "left" else "start"
            canvas.add(
                "labels",
                f'<text x="{fmt(tag_x)}" y="{fmt(tbg["first_y"] - 14.0)}" text-anchor="{anchor}" '
                f'font-size="9.5" font-weight="800" fill="{esc(tb.get("color", text_primary))}">{esc(bname)}</text>',
            )

    # ------------------------------------------------------------------
    # 5. STATION BARS, ORIGIN HIGHLIGHT, LABELS & MINUTE STOP CIRCLES
    # ------------------------------------------------------------------
    def _draw_station_row(
        sid: str,
        row_svcs: List[Dict[str, Any]],
        x_lookup: Dict[str, float],
        label_side: str,
    ) -> None:
        st = station_by_id[sid]
        sy = station_y[sid]
        name = st.get("name", sid)
        sub = st.get("name_secondary", "")
        is_origin = bool(st.get("origin") or sid == meta.get("origin_station"))
        is_hub = bool(st.get("hub"))

        active_svcs = [sv for sv in row_svcs if svc_max_y.get(sv["id"], sy) >= sy - 0.5]
        if not active_svcs:
            active_svcs = row_svcs
        xs = [x_lookup[sv["id"]] for sv in active_svcs]
        x_min = min(xs) - track_w * 0.5
        x_max = max(xs) + track_w * 0.5

        lbl_w = estimate_text_width(name, 11.2, bold=(is_hub or is_origin))
        sub_w = estimate_text_width(sub, 8.6) if sub else 0.0
        sub_gap = 9.5
        total_lbl_w = lbl_w + (sub_w + sub_gap if sub else 0.0)

        # Origin station ("You Are Here" highlight bar + red arrow)
        if is_origin:
            badge_w = max(36.0, estimate_text_width(origin_badge_text, 9.2, bold=True) + 12.0)
            bar_h = 22.0
            bar_x1 = x_min - badge_w - 8.0
            bar_x2 = x_max + total_lbl_w + 22.0
            canvas.add(
                "interchanges",
                f'<g data-station-id="{esc(sid)}">'
                f'<rect x="{fmt(bar_x1)}" y="{fmt(sy - bar_h / 2)}" width="{fmt(bar_x2 - bar_x1)}" height="{fmt(bar_h)}" '
                f'rx="4" fill="{esc(origin_color)}"/>'
                f'<text x="{fmt(bar_x1 + badge_w / 2 + 2)}" y="{fmt(sy + 3.4)}" text-anchor="middle" '
                f'font-size="9.2" font-weight="800" fill="#FFFFFF">{esc(origin_badge_text)}</text>'
                f'<text x="{fmt(x_max + 10)}" y="{fmt(sy + 4.0)}" text-anchor="start" '
                f'font-size="12.0" font-weight="800" fill="#FFFFFF">{esc(name)}</text>'
                + (
                    f'<text x="{fmt(x_max + 10 + lbl_w + 6)}" y="{fmt(sy + 3.5)}" text-anchor="start" '
                    f'font-size="8.8" font-weight="600" fill="#FECACA">{esc(sub)}</text>'
                    if sub
                    else ""
                )
                + "</g>",
            )
            # Prominent downward direction arrow to the right of origin bar
            ax = bar_x2 + 16.0
            canvas.add(
                "callouts",
                f'<path d="M {fmt(ax)} {fmt(sy - 8)} L {fmt(ax)} {fmt(sy + 18)} '
                f'M {fmt(ax - 6)} {fmt(sy + 11)} L {fmt(ax)} {fmt(sy + 20)} L {fmt(ax + 6)} {fmt(sy + 11)}" '
                f'fill="none" stroke="{esc(origin_color)}" stroke-width="3.2" '
                f'stroke-linecap="round" stroke-linejoin="round"/>',
            )
        elif is_hub:
            # JR East full-width dark hub bar spanning tracks + station name
            bar_h = 20.5
            pad_lbl = total_lbl_w + 18.0
            if label_side == "left":
                bx1 = x_min - pad_lbl
                bx2 = x_max + 4.0
                tx_name = x_min - 8.0
                canvas.add(
                    "interchanges",
                    f'<g data-station-id="{esc(sid)}">'
                    f'<rect x="{fmt(bx1)}" y="{fmt(sy - bar_h / 2)}" width="{fmt(bx2 - bx1)}" height="{fmt(bar_h)}" '
                    f'rx="4" fill="{esc(hub_fill)}"/>'
                    f'<text x="{fmt(tx_name)}" y="{fmt(sy + 3.8)}" text-anchor="end" '
                    f'font-size="11.2" font-weight="800" fill="{esc(hub_text)}">{esc(name)}</text>'
                    + (
                        f'<text x="{fmt(tx_name - lbl_w - sub_gap)}" y="{fmt(sy + 3.2)}" text-anchor="end" '
                        f'font-size="8.2" font-weight="600" fill="#CBD5E1">{esc(sub)}</text>'
                        if sub
                        else ""
                    )
                    + "</g>",
                )
            else:
                bx1 = x_min - 4.0
                bx2 = x_max + pad_lbl
                tx_name = x_max + 8.0
                canvas.add(
                    "interchanges",
                    f'<g data-station-id="{esc(sid)}">'
                    f'<rect x="{fmt(bx1)}" y="{fmt(sy - bar_h / 2)}" width="{fmt(bx2 - bx1)}" height="{fmt(bar_h)}" '
                    f'rx="4" fill="{esc(hub_fill)}"/>'
                    f'<text x="{fmt(tx_name)}" y="{fmt(sy + 3.8)}" text-anchor="start" '
                    f'font-size="11.2" font-weight="800" fill="{esc(hub_text)}">{esc(name)}</text>'
                    + (
                        f'<text x="{fmt(tx_name + lbl_w + sub_gap)}" y="{fmt(sy + 3.2)}" text-anchor="start" '
                        f'font-size="8.2" font-weight="600" fill="#CBD5E1">{esc(sub)}</text>'
                        if sub
                        else ""
                    )
                    + "</g>",
                )
        else:
            # Regular station label
            if label_side == "left":
                tx_name = x_min - 10.0
                canvas.add(
                    "labels",
                    f'<g data-station-id="{esc(sid)}">'
                    f'<text x="{fmt(tx_name)}" y="{fmt(sy + 3.6)}" text-anchor="end" '
                    f'font-size="10.4" font-weight="600" fill="{esc(text_primary)}">{esc(name)}</text>'
                    + (
                        f'<text x="{fmt(tx_name - lbl_w - sub_gap)}" y="{fmt(sy + 3.2)}" text-anchor="end" '
                        f'font-size="8.2" fill="{esc(text_secondary)}">{esc(sub)}</text>'
                        if sub
                        else ""
                    )
                    + "</g>",
                )
            else:
                tx_name = x_max + 10.0
                canvas.add(
                    "labels",
                    f'<g data-station-id="{esc(sid)}">'
                    f'<text x="{fmt(tx_name)}" y="{fmt(sy + 3.6)}" text-anchor="start" '
                    f'font-size="10.4" font-weight="600" fill="{esc(text_primary)}">{esc(name)}</text>'
                    + (
                        f'<text x="{fmt(tx_name + lbl_w + sub_gap)}" y="{fmt(sy + 3.2)}" text-anchor="start" '
                        f'font-size="8.2" fill="{esc(text_secondary)}">{esc(sub)}</text>'
                        if sub
                        else ""
                    )
                    + "</g>",
                )

        # Draw numbered travel-minute circles on each stopping service band
        for sv in row_svcs:
            sv_id = sv["id"]
            entry = svc_stops[sv_id].get(sid)
            if not entry:
                continue
            stype, m_lbl = entry
            if is_origin:
                stype = "origin"
            _draw_minute_dot(
                canvas,
                x_lookup[sv_id],
                sy,
                sv.get("color", accent_color),
                stype,
                m_lbl,
                dot_r,
                sv_id,
                sid,
                on_dark_hub=(is_hub or is_origin),
            )

    for sid in top_ids:
        _draw_station_row(sid, ordered_services, trunk_x, "right")
    if has_split:
        for sid in left_ids:
            _draw_station_row(sid, left_svcs, split_x, "left")
        for sid in right_ids:
            _draw_station_row(sid, right_svcs, split_x, "right")
    for sid in bottom_ids:
        _draw_station_row(sid, ordered_services, trunk_x, "right")
    for tbg in tail_branch_geo:
        for sid in tbg["sids"]:
            _draw_station_row(sid, tbg["svcs"], tbg["bx_map"], tbg["side"])

    # ------------------------------------------------------------------
    # 6. FOOTER LEGEND & TRAVEL-TIME NOTE
    # ------------------------------------------------------------------
    fy = canvas_h - footer_h + 10.0
    canvas.add(
        "legend",
        f'<line x1="20" y1="{fmt(fy - 8)}" x2="{fmt(canvas_w - 20)}" y2="{fmt(fy - 8)}" '
        f'stroke="#E2E8F0" stroke-width="1"/>',
    )
    # Mini key for numbered minute circle & service swatches
    kx = 24.0
    canvas.add(
        "legend",
        f'<circle cx="{fmt(kx + 8)}" cy="{fmt(fy + 8)}" r="7.5" fill="#FFFFFF" stroke="#1E293B" stroke-width="1.8"/>'
        f'<text x="{fmt(kx + 8)}" y="{fmt(fy + 10.8)}" text-anchor="middle" font-size="7.2" font-weight="800" fill="#111827">38</text>'
        f'<text x="{fmt(kx + 21)}" y="{fmt(fy + 11)}" font-size="9.0" font-weight="700" fill="{esc(text_primary)}">Approx. minutes from origin / 所要時間(分)</text>',
    )
    # Service color chips on the right of key row (wrapping onto row 2 if > 4 services)
    sx_cur = kx + 215.0
    sy_cur = fy
    wrapped = False
    for sv in ordered_services:
        scol = sv.get("color", accent_color)
        sname = sv.get("name", sv["id"])
        sw = estimate_text_width(sname, 8.6, bold=True) + 22.0
        if sx_cur + sw > canvas_w - 20.0:
            if not wrapped:
                wrapped = True
                sx_cur = kx
                sy_cur = fy + 20.0
            else:
                break
        canvas.add(
            "legend",
            f'<rect x="{fmt(sx_cur)}" y="{fmt(sy_cur + 2)}" width="12" height="12" rx="2.5" fill="{esc(scol)}"/>'
            f'<text x="{fmt(sx_cur + 16)}" y="{fmt(sy_cur + 11)}" font-size="8.6" font-weight="700" fill="{esc(text_primary)}">{esc(sname)}</text>',
        )
        sx_cur += sw + 10.0

    if footnote:
        fn_y = (fy + 49.0) if wrapped else (fy + 32.0)
        canvas.add(
            "legend",
            f'<text x="24" y="{fmt(fn_y)}" font-size="8.4" fill="{esc(text_secondary)}">{esc(footnote)}</text>',
        )

    return canvas
