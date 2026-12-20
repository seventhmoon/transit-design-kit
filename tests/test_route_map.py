#!/usr/bin/env python3
"""Zero-dependency security hardening and rendering regression test suite for rail-route-map."""

from __future__ import annotations
import io
import json
import math
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills" / "rail-route-map" / "scripts"
sys.path = [p for p in sys.path if p != str(SCRIPTS_DIR)]
sys.path.insert(0, str(SCRIPTS_DIR))
for _mod in [m for m in list(sys.modules) if m == "lib" or m.startswith("lib.")]:
    del sys.modules[_mod]

from bridge_timetable import routemap_to_timetable, timetable_to_routemap  # noqa: E402
from compose_station_poster import build_linked_station_html, compose_svg_poster  # noqa: E402
from export_map import _sanitize_svg_for_browser, _validate_scale  # noqa: E402
from gtfs_extract import inspect_gtfs  # noqa: E402
from layout_network import auto_layout_spec  # noqa: E402
from lib.html_viewer import build_interactive_html  # noqa: E402
from lib.presets import PRESETS  # noqa: E402
from lib.svg_primitives import SvgCanvas, fmt, offset_variable_polyline, sanitize_color, sanitize_font_family  # noqa: E402
from render_route_map import apply_aspect_frame, compile_route_map, compile_route_map_with_diagnostics, parse_aspect_ratio  # noqa: E402
from validate_spec import check_a11y_contrast, validate_spec_dict  # noqa: E402


class GeometryStraightnessTests(unittest.TestCase):
    def test_offset_variable_polyline_keeps_segments_strictly_parallel_after_bends(self) -> None:
        # Horizontal -> 45-deg -> Vertical -> 45-deg with large +18 px offset
        base = [(0.0, 0.0), (100.0, 0.0), (180.0, 80.0), (180.0, 200.0)]
        shifted, anchors, _ = offset_variable_polyline(base, [18.0, 18.0, 18.0])
        self.assertEqual(len(shifted), 4)
        self.assertEqual(len(anchors), 4)
        for i in range(len(base) - 1):
            base_ang = math.degrees(math.atan2(base[i + 1][1] - base[i][1], base[i + 1][0] - base[i][0]))
            sh_ang = math.degrees(math.atan2(shifted[i + 1][1] - shifted[i][1], shifted[i + 1][0] - shifted[i][0]))
            self.assertAlmostEqual(base_ang, sh_ang, places=5)

    def test_offset_variable_polyline_collinear_lane_shift_keeps_hops_axis_true(self) -> None:
        # Straight vertical trunk where offset shifts from 0 to +14 at junction y=100
        base = [(50.0, 0.0), (50.0, 100.0), (50.0, 220.0)]
        shifted, _, _ = offset_variable_polyline(base, [0.0, 14.0])
        # First segment before local jog is strictly vertical at x=50; last segment after jog is strictly vertical at x=36
        self.assertAlmostEqual(shifted[0][0], shifted[1][0], places=5)
        self.assertAlmostEqual(shifted[-2][0], shifted[-1][0], places=5)


class SecurityHardeningTests(unittest.TestCase):
    def test_svg_style_breakout_and_pinstripe_injection_blocked(self) -> None:
        malicious_style = {
            "background": "red;}</style><script>alert(1)</script>",
            "font_family": "Arial; }</style><script>alert('xss')</script><style>a{",
        }
        canvas = SvgCanvas(400, 300, malicious_style, title='Map"><script>alert(1)</script>')
        pid = canvas.ensure_pinstripe_pattern('"#fff"/><script>alert(1)</script>')
        self.assertRegex(pid, r"^pinstripe-[0-9a-f]+$")
        svg = canvas.render()
        # Must remain strict well-formed XML with zero <script> elements
        root = ET.fromstring(svg)
        scripts = [el for el in root.iter() if el.tag.endswith("script")]
        self.assertEqual(scripts, [])
        self.assertNotIn("<script>", svg.lower())
        self.assertEqual(sanitize_font_family("url(https://evil.example/font.woff)"), "sans-serif")
        self.assertEqual(sanitize_color("javascript:alert(1)", "#123456"), "#123456")

    def test_fmt_handles_nan_and_infinity(self) -> None:
        self.assertEqual(fmt(float("nan")), "0")
        self.assertEqual(fmt(float("inf")), "0")
        self.assertEqual(fmt(float("-inf")), "0")
        self.assertEqual(fmt(-0.0), "0")

    def test_html_viewer_escapes_xss_payloads_and_enforces_csp(self) -> None:
        xss = '<img src=x onerror=alert(1)> </script><script>evil()</script> <!-- \u2028'
        spec = {
            "meta": {"title": f"Title {xss}", "subtitle": f"Sub {xss}"},
            "style": {"preset": "nankai"},
            "layout": {"type": "vertical_corridor"},
            "stations": [
                {"id": 'st_1"]', "name": f"Station {xss}", "name_secondary": xss, "code": xss},
                {"id": "st_2", "name": "Normal", "transfers": [{"name": xss, "color": "red;evil:1"}]},
            ],
            "services": [
                {"id": "sv1", "name": xss, "color": "expression(alert(1))", "stops": ['st_1"]', "st_2"]},
                {"id": "sv2", "name": "Express", "color": "#E60012", "stops": ["st_2"]},
            ],
        }
        svg, style = compile_route_map(spec)
        html_doc = build_interactive_html(svg, spec, style)
        self.assertIn("Content-Security-Policy", html_doc)
        self.assertIn("connect-src 'none'", html_doc)
        # Ensure raw </script> or U+2028 line separator cannot break out of <script> DATA block
        self.assertEqual(html_doc.lower().count("</script>"), 1)
        script_block = html_doc.split("<script>", 1)[1].split("</script>", 1)[0]
        self.assertNotIn("\u2028", script_block)
        self.assertNotIn("\u2029", script_block)
        # Verify innerHTML interpolations use escHtml / DOM APIs rather than raw f.label / m.name
        self.assertNotIn("${f.label}", html_doc)
        self.assertNotIn("${info.name}", html_doc)
        self.assertNotIn("${m.name}", html_doc)

    def test_export_browser_svg_sanitizer_and_scale_bounds(self) -> None:
        untrusted_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)">'
            '<script>fetch("file:///etc/passwd")</script>'
            '<foreignObject><iframe src="https://evil.example"></iframe></foreignObject>'
            '<image href="https://evil.example/track.png" width="10" height="10"/>'
            '<a xlink:href="javascript:alert(1)"><rect width="10" height="10" onclick="evil()"/></a>'
            '<use href="#safe-local-def"/>'
            "</svg>"
        )
        cleaned = _sanitize_svg_for_browser(untrusted_svg)
        self.assertNotIn("<script", cleaned.lower())
        self.assertNotIn("foreignobject", cleaned.lower())
        self.assertNotIn("onload=", cleaned.lower())
        self.assertNotIn("onclick=", cleaned.lower())
        self.assertNotIn("https://evil.example", cleaned)
        self.assertNotIn("javascript:", cleaned.lower())
        self.assertIn('href="#safe-local-def"', cleaned)

        with self.assertRaises(ValueError):
            _validate_scale(0.0)
        with self.assertRaises(ValueError):
            _validate_scale(50.0)
        with self.assertRaises(ValueError):
            _validate_scale(float("nan"))

    def test_validator_rejects_unsafe_css_colors_and_nonfinite_numbers(self) -> None:
        bad_spec = {
            "style": {
                "preset": "jr_west",
                "background": "url(javascript:1)",
                "font_family": "Inter; }</style><script>1</script>",
            },
            "layout": {"type": "octilinear_network", "grid_size": -10},
            "stations": [
                {"id": "a", "name": "A", "x": float("nan"), "y": 1},
                {"id": "b", "name": "B", "x": 2, "y": 2, "transfers": [{"name": "T", "color": "bad"}]},
            ],
            "lines": [{"id": "l1", "name": "L1", "color": "#0072BC", "stations": ["a", "b"]}],
        }
        errors, _ = validate_spec_dict(bad_spec)
        self.assertTrue(any("style.background" in e for e in errors))
        self.assertTrue(any("style.font_family" in e for e in errors))
        self.assertTrue(any("layout.grid_size" in e for e in errors))
        self.assertTrue(any("station 'a'.x" in e for e in errors))
        self.assertTrue(any("transfers[0].color" in e for e in errors))

    def test_gtfs_zip_bomb_and_dirty_values_handled_safely(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            zpath = Path(td) / "feed.zip"
            with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr(
                    "routes.txt",
                    'route_id,route_short_name,route_long_name,route_color\nR1,EXP,Express,"badcolor;evil"\n',
                )
                zf.writestr("trips.txt", "route_id,service_id,trip_id,trip_headsign\nR1,WKD,T1,Central\n")
                zf.writestr(
                    "stop_times.txt",
                    "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
                    "T1,08:00:00,08:00:00,S1,not_an_int\n"
                    "T1,08:10:00,08:10:00,S2,2\n",
                )
                zf.writestr(
                    "stops.txt",
                    "stop_id,stop_name,stop_lat,stop_lon\nS1,Alpha,NaN,139.7\nS2,Beta,35.68,139.76\n",
                )
                # Traversal member must be ignored
                zf.writestr("../outside.txt", "evil")

            res = inspect_gtfs(zpath, route_query="EXP", min_trips=1)
            self.assertEqual(res["matched_routes"][0]["color"], "#0072BC")
            self.assertIsNone(res["stations"][0]["lat"])

            # Verify oversized member triggers anti-zip-bomb limit
            from gtfs_extract import GtfsSource

            src_small_cap = GtfsSource(zpath, max_table_bytes=10)
            try:
                with self.assertRaises(ValueError):
                    list(src_small_cap.read_rows("routes.txt"))
            finally:
                src_small_cap.close()


class AllPresetsAndExamplesRegressionTests(unittest.TestCase):
    def test_all_examples_and_presets_compile_to_valid_xml(self) -> None:
        ex_dir = REPO_ROOT / "skills" / "rail-route-map" / "examples"
        examples = sorted(ex_dir.glob("*.route-map.json"))
        self.assertGreaterEqual(len(examples), 17)

        for p in examples:
            spec = json.loads(p.read_text(encoding="utf-8"))
            errs, warns = validate_spec_dict(spec)
            self.assertEqual(errs, [], f"{p.name} errors: {errs}")
            self.assertEqual(warns, [], f"{p.name} warnings: {warns}")
            svg, style = compile_route_map(spec)
            ET.fromstring(svg)
            html_out = build_interactive_html(svg, spec, style)
            self.assertIn("<!DOCTYPE html>", html_out)

        layout_to_example = {
            "vertical_corridor": ex_dir / "nankai-airport-corridor.route-map.json",
            "horizontal_strip": ex_dir / "hankyu-kobe-strip.route-map.json",
            "in_car_lcd": ex_dir / "tokyo-ginza-lcd.route-map.json",
            "platform_guide": ex_dir / "jr-east-kumagaya-platform.route-map.json",
            "dual_spine": ex_dir / "taoyuan-airport-mrt.route-map.json",
            "urban_corridor": ex_dir / "tokyo-metro-65-corridor.route-map.json",
            "octilinear_network": ex_dir / "osaka-metro-grid.route-map.json",
            "frequency_network": ex_dir / "london-central-frequency.route-map.json",
            "geographic_overlay": ex_dir / "jr-hokkaido-regional.route-map.json",
        }
        for preset_name, cfg in sorted(PRESETS.items()):
            ltype = cfg["default_layout"]
            spec = json.loads(layout_to_example[ltype].read_text(encoding="utf-8"))
            spec.setdefault("style", {})["preset"] = preset_name
            spec.setdefault("layout", {})["type"] = ltype
            errs, warns = validate_spec_dict(spec)
            self.assertEqual(errs, [], f"Preset {preset_name} errors: {errs}")
            svg, _ = compile_route_map(spec)
            ET.fromstring(svg)


class NewFeaturesTests(unittest.TestCase):
    def test_loop_line_and_facility_pictograms_render_clean_svg(self) -> None:
        from render_route_map import compile_route_map_with_diagnostics

        spec = {
            "meta": {"title": "Ring Loop Test"},
            "style": {"preset": "jr_east"},
            "layout": {"type": "octilinear_network"},
            "stations": [
                {"id": "n", "name": "North Hub", "x": 4, "y": 1, "hub": True, "step_free": True, "facilities": ["hsr"]},
                {"id": "e", "name": "East Gate", "x": 7, "y": 3, "facilities": ["airport"]},
                {"id": "s", "name": "South Port", "x": 4, "y": 5, "facilities": ["ferry"]},
                {"id": "w", "name": "West Park", "x": 1, "y": 3, "accessibility": "wheelchair"},
            ],
            "lines": [
                {
                    "id": "ring",
                    "name": "City Loop",
                    "color": "#9ACD32",
                    "loop": True,
                    "loop_direction": "both",
                    "outer_label": "Clockwise",
                    "inner_label": "Counter-CW",
                    "stations": ["n", "e", "s", "w"],
                }
            ],
        }
        errs, warns = validate_spec_dict(spec)
        self.assertEqual(errs, [])
        self.assertEqual(warns, [])
        svg, _, diags = compile_route_map_with_diagnostics(spec)
        ET.fromstring(svg)
        self.assertIn("↻ Clockwise", svg)
        self.assertIn("↺ Counter-CW", svg)
        self.assertEqual(diags, [])

    def test_auto_layout_snaps_latlon_without_collisions(self) -> None:
        from layout_network import auto_layout_spec

        spec = {
            "meta": {"title": "Geo Snap Test"},
            "layout": {"type": "geographic_overlay"},
            "stations": [
                {"id": "a", "name": "Central", "lat": 51.5074, "lon": -0.1278, "hub": True},
                {"id": "b", "name": "Near Central", "lat": 51.5075, "lon": -0.1277},
                {"id": "c", "name": "West", "lat": 51.5100, "lon": -0.2500},
                {"id": "d", "name": "East", "lat": 51.5120, "lon": 0.0200},
            ],
            "lines": [{"id": "l1", "name": "Cross", "color": "#0072BC", "stations": ["c", "a", "b", "d"]}],
        }
        out = auto_layout_spec(spec, cols=10, rows=6, grid_step=0.5, fisheye=0.35)
        self.assertEqual(out["layout"]["type"], "octilinear_network")
        coords = [(s["x"], s["y"]) for s in out["stations"]]
        # Every station must land on a distinct snapped grid cell
        self.assertEqual(len(coords), len(set(coords)))
        for x, y in coords:
            self.assertAlmostEqual((x * 2) % 1.0, 0.0)
            self.assertAlmostEqual((y * 2) % 1.0, 0.0)

    def test_html_viewer_includes_journey_highlighting(self) -> None:
        spec = {
            "meta": {"title": "Journey Test"},
            "style": {"preset": "tfl_tube"},
            "layout": {"type": "octilinear_network"},
            "stations": [
                {"id": "a", "name": "Alpha", "x": 1, "y": 1},
                {"id": "b", "name": "Beta", "x": 3, "y": 1},
                {"id": "c", "name": "Gamma", "x": 5, "y": 1},
            ],
            "lines": [{"id": "l1", "name": "Main", "color": "#003688", "stations": ["a", "b", "c"]}],
        }
        svg, style = compile_route_map(spec)
        html_doc = build_interactive_html(svg, spec, style)
        self.assertIn("journey-bar", html_doc)
        self.assertIn("findShortestJourney", html_doc)
        self.assertIn('"adjacency"', html_doc)
        self.assertIn("Content-Security-Policy", html_doc)

    def test_aspect_frame_and_parser_preserve_valid_xml(self) -> None:
        from render_route_map import apply_aspect_frame, parse_aspect_ratio

        self.assertAlmostEqual(parse_aspect_ratio("portrait"), 0.75)
        self.assertAlmostEqual(parse_aspect_ratio("16:9"), 16.0 / 9.0)
        with self.assertRaises(ValueError):
            parse_aspect_ratio("100:1")
        with self.assertRaises(ValueError):
            parse_aspect_ratio("bad-ratio")

        spec = {
            "meta": {"title": "Aspect Test"},
            "style": {"preset": "tfl_tube"},
            "layout": {"type": "octilinear_network"},
            "stations": [
                {"id": "a", "name": "Alpha", "x": 1, "y": 1},
                {"id": "b", "name": "Beta", "x": 5, "y": 1},
            ],
            "lines": [{"id": "l1", "name": "Main", "color": "#003688", "stations": ["a", "b"]}],
        }
        svg, style = compile_route_map(spec)
        framed = apply_aspect_frame(svg, parse_aspect_ratio("portrait"), bg_color=style.get("background", "#FFFFFF"))
        root = ET.fromstring(framed)
        w = float(root.attrib["width"])
        h = float(root.attrib["height"])
        self.assertAlmostEqual(w / h, 0.75, places=2)
        self.assertIn('id="aspect-frame"', framed)

    def test_timetable_bridge_and_station_poster_composer(self) -> None:
        tt_spec = {
            "meta": {"title": "Tokaido Sample", "effective_date": "2026-03"},
            "train_types": {
                "local": {"name": "Local", "short": "普通", "color": "#1E293B"},
                "rapid": {"name": "Rapid", "short": "快速", "color": "#DC2626"},
            },
            "stations": [
                {"id": "tokyo", "name": "Tokyo", "km": 0.0, "hub": True},
                {"id": "shimbashi", "name": "Shimbashi", "km": 1.9},
                {"id": "shinagawa", "name": "Shinagawa", "km": 6.8, "hub": True},
                {"id": "yokohama", "name": "Yokohama", "km": 28.8, "hub": True},
            ],
            "trains": [
                {"id": "L1", "type": "local", "times": {"tokyo": "8:00", "shimbashi": "8:03", "shinagawa": "8:08", "yokohama": "8:26"}},
                {"id": "R1", "type": "rapid", "times": {"tokyo": "8:10", "shinagawa": "8:17", "yokohama": "8:33"}},
            ],
        }
        rm_spec = timetable_to_routemap(tt_spec, layout_type="vertical_corridor")
        errs, warns = validate_spec_dict(rm_spec)
        self.assertEqual(errs, [])
        rm_svg, _ = compile_route_map(rm_spec)
        ET.fromstring(rm_svg)

        # Round-trip back to timetable scaffold
        tt_back = routemap_to_timetable(rm_spec, mode="line_jikokuhyo")
        self.assertEqual(len(tt_back["stations"]), 4)
        self.assertIn("rapid", tt_back["train_types"])

        # Compose unified SVG poster + linked HTML hub
        poster_svg = compose_svg_poster(rm_svg, rm_svg, title="Combined Station Poster", subtitle="Test")
        ET.fromstring(poster_svg)
        self.assertIn('id="panel-timetable"', poster_svg)
        self.assertIn('id="panel-routemap"', poster_svg)

        hub_html = build_linked_station_html(rm_svg, rm_svg, title="Station Hub")
        self.assertIn("Content-Security-Policy", hub_html)
        self.assertIn("pane-tt", hub_html)

        # A11Y contrast check flags low-contrast yellow-on-white
        low_contrast = {
            "meta": {"title": "Contrast"},
            "style": {"background": "#FFFFFF"},
            "stations": [{"id": "a", "name": "A", "x": 1, "y": 1}, {"id": "b", "name": "B", "x": 3, "y": 1}],
            "lines": [{"id": "l1", "name": "Yellow", "color": "#FEF08A", "stations": ["a", "b"]}],
        }
        a11y_warns = check_a11y_contrast(low_contrast)
        self.assertTrue(any("A11Y:" in w for w in a11y_warns))


if __name__ == "__main__":
    unittest.main()
