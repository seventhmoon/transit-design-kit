"""Visual presets and operator design tokens for rail and transit route maps."""

from __future__ import annotations
import copy
from typing import Any, Dict, List, Tuple

FONT_STACK = (
    "'Inter', 'Helvetica Neue', 'Hiragino Sans', 'Hiragino Kaku Gothic ProN', "
    "'Noto Sans CJK JP', 'Noto Sans JP', 'Yu Gothic', Arial, sans-serif"
)

LAYOUT_TYPES = {
    "vertical_corridor",
    "horizontal_strip",
    "in_car_lcd",
    "octilinear_network",
    "frequency_network",
    "geographic_overlay",
}

PRESETS: Dict[str, Dict[str, Any]] = {
    "nankai": {
        "default_layout": "vertical_corridor",
        "background": "#FFFFFF",
        "text_primary": "#1A1A1A",
        "text_secondary": "#4B5563",
        "badge_style": "circle_ring",
        "track_width": 11.0,
        "band_pitch": 15.0,
        "station_pitch": 30.0,
        "corner_radius": 24.0,
        "transfer_line_color": "#9CA3AF",
        "accent_color": "#0068B7",
        "font_family": FONT_STACK,
    },
    "hankyu": {
        "default_layout": "horizontal_strip",
        "background": "#FFFFFF",
        "text_primary": "#111827",
        "text_secondary": "#4B5563",
        "badge_style": "pillar_code",
        "bar_height": 11.0,
        "bar_pitch": 15.0,
        "station_pitch": 46.0,
        "pillar_width": 32.0,
        "pillar_stroke": "#52525B",
        "pillar_muted_stroke": "#CBD5E1",
        "accent_color": "#7A1237",
        "font_family": FONT_STACK,
    },
    "in_car_lcd": {
        "default_layout": "in_car_lcd",
        "background": "#F8FAFC",
        "header_bg": "#0F172A",
        "header_text": "#FFFFFF",
        "text_primary": "#0F172A",
        "text_secondary": "#475569",
        "badge_style": "circle_ring",
        "track_width": 18.0,
        "station_pitch": 68.0,
        "accent_color": "#009BBF",
        "font_family": FONT_STACK,
    },
    "jr_west": {
        "default_layout": "octilinear_network",
        "background": "#FFFFFF",
        "water_color": "#BAE6FD",
        "zone_fill": "#F0F9FF",
        "zone_stroke": "#7DD3FC",
        "text_primary": "#111827",
        "text_secondary": "#4B5563",
        "badge_style": "dot",
        "line_badge_style": "jr_square",
        "hub_style": "dark_capsule",
        "hub_fill": "#1E293B",
        "hub_text": "#FFFFFF",
        "track_width": 6.0,
        "track_spacing": 8.0,
        "grid_size": 56.0,
        "corner_radius": 16.0,
        "legend_position": "left",
        "accent_color": "#0072BC",
        "font_family": FONT_STACK,
    },
    "jr_east": {
        "default_layout": "octilinear_network",
        "background": "#FFFFFF",
        "water_color": "#D8F3FE",
        "zone_fill": "#F1F5F9",
        "zone_stroke": "#CBD5E1",
        "text_primary": "#111827",
        "text_secondary": "#475569",
        "badge_style": "jr_square",
        "line_badge_style": "jr_square",
        "hub_style": "dark_capsule",
        "hub_fill": "#18181B",
        "hub_text": "#FFFFFF",
        "track_width": 6.5,
        "track_spacing": 8.5,
        "grid_size": 60.0,
        "corner_radius": 20.0,
        "legend_position": "bottom",
        "accent_color": "#008940",
        "font_family": FONT_STACK,
    },
    "jr_central": {
        "default_layout": "octilinear_network",
        "background": "#FFFFFF",
        "water_color": "#BFE8FF",
        "zone_fill": "#FFFBEB",
        "zone_stroke": "#F59E0B",
        "text_primary": "#111827",
        "text_secondary": "#4B5563",
        "badge_style": "filled_pill",
        "line_badge_style": "jr_square",
        "hub_style": "dark_capsule",
        "hub_fill": "#1F2937",
        "hub_text": "#FFFFFF",
        "track_width": 12.0,
        "track_spacing": 14.0,
        "grid_size": 64.0,
        "corner_radius": 16.0,
        "legend_position": "bottom",
        "accent_color": "#F37021",
        "font_family": FONT_STACK,
    },
    "jr_regional": {
        "default_layout": "geographic_overlay",
        "background": "#F8FAFC",
        "land_color": "#FEFCE8",
        "water_color": "#BAE6FD",
        "text_primary": "#0F172A",
        "text_secondary": "#475569",
        "badge_style": "jr_square",
        "line_badge_style": "jr_square",
        "hub_style": "white_capsule",
        "hub_fill": "#FFFFFF",
        "hub_text": "#0F172A",
        "track_width": 5.5,
        "track_spacing": 7.5,
        "grid_size": 60.0,
        "corner_radius": 18.0,
        "legend_position": "bottom",
        "accent_color": "#E50012",
        "font_family": FONT_STACK,
    },
    "tokyo_subway": {
        "default_layout": "octilinear_network",
        "background": "#F9FAFB",
        "water_color": "#D6EEFF",
        "zone_fill": "#F3F4F6",
        "zone_stroke": "#D1D5DB",
        "text_primary": "#111827",
        "text_secondary": "#4B5563",
        "badge_style": "circle_ring",
        "line_badge_style": "circle_ring",
        "hub_style": "white_capsule",
        "hub_fill": "#FFFFFF",
        "hub_text": "#111827",
        "track_width": 7.0,
        "track_spacing": 9.0,
        "grid_size": 64.0,
        "corner_radius": 24.0,
        "legend_position": "bottom",
        "accent_color": "#00A7DB",
        "font_family": FONT_STACK,
    },
    "osaka_metro": {
        "default_layout": "octilinear_network",
        "background": "#FFFFFF",
        "water_color": "#BDE6FA",
        "zone_fill": "#F8FAFC",
        "zone_stroke": "#E2E8F0",
        "text_primary": "#111827",
        "text_secondary": "#4B5563",
        "badge_style": "filled_pill",
        "line_badge_style": "circle_filled",
        "hub_style": "transfer_frame",
        "hub_fill": "#FFFFFF",
        "hub_text": "#111827",
        "track_width": 11.0,
        "track_spacing": 13.0,
        "context_track_color": "#CBD5E1",
        "context_track_width": 2.4,
        "grid_size": 68.0,
        "corner_radius": 16.0,
        "legend_position": "top",
        "accent_color": "#004098",
        "font_family": FONT_STACK,
    },
    "london_frequency": {
        "default_layout": "frequency_network",
        "background": "#F4F5F6",
        "water_color": "#93C5FD",
        "zone_fill": "#ECEEF0",
        "zone_stroke": "#D1D5DB",
        "text_primary": "#111827",
        "text_secondary": "#4B5563",
        "badge_style": "tick",
        "line_badge_style": "swatch",
        "hub_style": "white_capsule",
        "hub_fill": "#FFFFFF",
        "hub_text": "#111827",
        "track_width": 5.0,
        "track_gap": 1.6,
        "grid_size": 56.0,
        "corner_radius": 18.0,
        "legend_position": "bottom_frequency",
        "accent_color": "#0019A8",
        "font_family": FONT_STACK,
    },
}

# Frequency (trains per hour) -> (stroke_width_px, dasharray_or_none)
FREQUENCY_TIERS: List[Tuple[float, float, str]] = [
    (24.0, 14.0, ""),
    (16.0, 10.8, ""),
    (8.0, 8.0, ""),
    (4.0, 5.4, ""),
    (2.0, 3.6, ""),
    (1.0, 2.2, ""),
    (0.1, 1.8, "6,4"),
    (0.0, 1.6, "2,4"),
]


def tph_to_stroke(tph: float | None, tier: str | None = None, default_width: float = 5.0) -> Tuple[float, str]:
    """Convert trains-per-hour (tph) or named tier into (stroke_width, stroke_dasharray)."""
    if tier:
        t = tier.lower().strip()
        named = {
            "24tph+": (14.0, ""),
            "24tph": (14.0, ""),
            "16tph": (10.8, ""),
            "12tph": (9.5, ""),
            "8tph": (8.0, ""),
            "4tph": (5.4, ""),
            "2tph": (3.6, ""),
            "1tph": (2.2, ""),
            "irregular": (1.8, "6,4"),
            "peak_only": (1.8, "6,4"),
            "no_off_peak": (1.6, "2,4"),
            "suspended": (1.6, "2,4"),
        }
        if t in named:
            return named[t]
    if tph is None:
        return (default_width, "")
    for threshold, width, dash in FREQUENCY_TIERS:
        if tph >= threshold:
            return (width, dash)
    return (1.6, "2,4")


def resolve_style(spec: Dict[str, Any]) -> Dict[str, Any]:
    """Merge preset tokens with user style & layout overrides."""
    style_in = spec.get("style") or {}
    preset_name = style_in.get("preset", "jr_west")
    if preset_name not in PRESETS:
        preset_name = "jr_west"
    merged = copy.deepcopy(PRESETS[preset_name])
    merged["preset"] = preset_name
    for k, v in style_in.items():
        if v is not None:
            merged[k] = v
    layout_in = spec.get("layout") or {}
    if "type" not in layout_in:
        merged["layout_type"] = merged["default_layout"]
    else:
        merged["layout_type"] = layout_in["type"]
    for k, v in layout_in.items():
        if k != "type" and v is not None:
            merged[k] = v
    return merged
