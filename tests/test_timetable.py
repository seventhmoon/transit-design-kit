#!/usr/bin/env python3
"""Zero-dependency security hardening and rendering regression test suite for `rail-timetable`."""

from __future__ import annotations
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills" / "rail-timetable" / "scripts"
sys.path = [p for p in sys.path if p != str(SCRIPTS_DIR)]
sys.path.insert(0, str(SCRIPTS_DIR))
for _mod in [m for m in list(sys.modules) if m == "lib" or m.startswith("lib.")]:
    del sys.modules[_mod]

from export_timetable import _clamp_scale, _sanitize_svg_for_browser  # noqa: E402
from gtfs_timetable import extract_gtfs_timetable  # noqa: E402
from lib.html_viewer import build_interactive_html  # noqa: E402
from lib.presets import PRESETS  # noqa: E402
from lib.svg_primitives import SvgCanvas, contrast_ratio, fit_text, fmt, sanitize_color, sanitize_font_family  # noqa: E402
from render_timetable import compile_timetable  # noqa: E402
from slice_photo import compute_crop_boxes, slice_photo  # noqa: E402
from validate_timetable import audit_contrast_warnings, validate_timetable_dict  # noqa: E402


class TimetableSecurityTests(unittest.TestCase):
    def test_svg_style_breakout_and_css_injection_blocked(self) -> None:
        malicious_style = {
            "background": "red;}</style><script>alert(1)</script>",
            "font_family": "Inter; }</style><script>evil()</script><style>a{",
            "time_font_family": "url(https://evil.example/f.woff)",
        }
        canvas = SvgCanvas(600, 400, malicious_style, title='TT"><script>alert(1)</script>')
        svg = canvas.render()
        root = ET.fromstring(svg)
        scripts = [el for el in root.iter() if el.tag.endswith("script")]
        self.assertEqual(scripts, [])
        self.assertNotIn("<script>", svg.lower())
        self.assertEqual(sanitize_font_family("url(https://evil.example/f.woff)"), "https://evil.example/f.woff)")
        self.assertNotIn("url(", sanitize_font_family("url(https://evil.example/f.woff)").lower())
        self.assertEqual(sanitize_color("expression(alert(1))", "#123456"), "#123456")

    def test_fmt_handles_nan_and_infinity(self) -> None:
        self.assertEqual(fmt(float("nan")), "0")
        self.assertEqual(fmt(float("inf")), "0")
        self.assertEqual(fmt(float("-inf")), "0")
        self.assertEqual(fmt(-0.0), "0")

    def test_html_viewer_blocks_script_breakout_and_enforces_csp(self) -> None:
        xss = '</script><script>alert("xss")</script><!-- \u2028 \u2029 <img src=x onerror=alert(1)>'
        spec = {
            "meta": {
                "station": f"Station {xss}",
                "line": f"Line {xss}",
                "default_destination": xss,
            },
            "style": {"preset": "jr_east", "accent_color": "red;background:url(evil)"},
            "layout": {"type": "station_matrix"},
            "train_types": {
                "local": {"name": f"Local {xss}", "color": "javascript:alert(1)"},
            },
            "destinations": {"小": f"Odawara {xss}"},
            "hours": [{"hour": 8, "departures": [{"minute": 15, "type": "local", "dest": "小"}]}],
        }
        svg, style = compile_timetable(spec)
        html_doc = build_interactive_html(svg, spec, style)
        self.assertIn("Content-Security-Policy", html_doc)
        self.assertIn("default-src 'none'", html_doc)
        # Must never allow premature </script> closure
        self.assertEqual(html_doc.lower().count("</script>"), 1)
        script_block = html_doc.split("<script>", 1)[1].split("</script>", 1)[0]
        self.assertNotIn("\u2028", script_block)
        self.assertNotIn("\u2029", script_block)
        self.assertNotIn("background:url(evil)", html_doc)

    def test_svg_exporter_strips_scripts_handlers_external_urls_and_xxe(self) -> None:
        xxe_svg = '<!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><svg>&xxe;</svg>'
        with self.assertRaises(ValueError):
            _sanitize_svg_for_browser(xxe_svg)

        dirty_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" onload="evil()">'
            '<script>fetch("file:///etc/passwd")</script>'
            '<foreignObject><iframe src="file:///etc/hosts"></iframe></foreignObject>'
            '<image href="https://evil.example/beacon.png" width="10" height="10"/>'
            '<a xlink:href="javascript:alert(1)"><rect width="10" height="10" onclick="evil()"/></a>'
            '<use href="#local-symbol"/>'
            "</svg>"
        )
        cleaned = _sanitize_svg_for_browser(dirty_svg)
        self.assertNotIn("<script", cleaned.lower())
        self.assertNotIn("foreignobject", cleaned.lower())
        self.assertNotIn("onload=", cleaned.lower())
        self.assertNotIn("onclick=", cleaned.lower())
        self.assertNotIn("https://evil.example", cleaned)
        self.assertNotIn("javascript:", cleaned.lower())
        self.assertIn('href="#local-symbol"', cleaned)

        with self.assertRaises(ValueError):
            _clamp_scale(0.0)
        with self.assertRaises(ValueError):
            _clamp_scale(99.0)
        with self.assertRaises(ValueError):
            _clamp_scale(float("nan"))

    def test_validator_rejects_css_injection_and_bad_dimensions(self) -> None:
        bad = {
            "style": {
                "preset": "jr_east",
                "row_odd_bg": "red;evil:1",
                "font_family": "Arial; }</style><script>1</script>",
            },
            "layout": {"type": "station_matrix", "cell_width": -5},
            "hours": [{"hour": 8, "departures": [{"minute": 10, "mark_color": "not-a-color"}]}],
        }
        errs, _ = validate_timetable_dict(bad)
        self.assertGreaterEqual(len(errs), 4)

    def test_gtfs_zip_bomb_protection_and_midnight_hour_ordering(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            zpath = Path(td) / "mini_gtfs.zip"
            with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("__MACOSX/._routes.txt", "corrupt,binary,appledouble")
                zf.writestr("routes.txt", "route_id,route_short_name,route_long_name,route_color\nR1,TL,Test Line,008940\n")
                zf.writestr("trips.txt", "route_id,service_id,trip_id,trip_headsign,direction_id\nR1,W,T1,Central,0\nR1,W,T2,Central,0\n")
                zf.writestr("stops.txt", "stop_id,stop_name\nS1,Origin Sta\nS2,Central Sta\n")
                zf.writestr(
                    "stop_times.txt",
                    "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
                    "T1,23:45:00,23:45:00,S1,1\n"
                    "T1,23:58:00,23:58:00,S2,2\n"
                    "T2,00:15:00,00:15:00,S1,1\n"
                    "T2,00:28:00,00:28:00,S2,2\n",
                )

            # Normal extraction: hour 0 must sort AFTER hour 23!
            spec = extract_gtfs_timetable(zpath, route_query="Test Line", stop_query="Origin", mode="station_matrix")
            self.assertEqual([h["hour"] for h in spec["hours"]], [23, 0])

            # New v0.4.0 GTFS modes: headway_card, abfahrtsplan, departure_board all compile cleanly
            for gmode in ("headway_card", "abfahrtsplan", "departure_board"):
                gspec = extract_gtfs_timetable(zpath, route_query="Test Line", stop_query="Origin", mode=gmode)
                errs, _ = validate_timetable_dict(gspec)
                self.assertEqual(errs, [], f"GTFS mode {gmode} errors: {errs}")
                gsvg, _ = compile_timetable(gspec)
                ET.fromstring(gsvg)

            # Tight byte limit triggers zip-bomb protection cleanly
            with self.assertRaises(ValueError):
                extract_gtfs_timetable(zpath, route_query="Test Line", max_member_bytes=10)

    def test_fit_text_and_wcag_contrast_audit(self) -> None:
        short, sz = fit_text("Tokyo", 200.0, 14.0)
        self.assertEqual(short, "Tokyo")
        self.assertEqual(sz, 14.0)

        long_txt, sz2 = fit_text("Tottenham Court Road Interchange Station", 60.0, 14.0, min_size=9.0)
        self.assertTrue(long_txt.endswith("…"))
        self.assertEqual(sz2, 9.0)

        self.assertGreater(contrast_ratio("#000000", "#FFFFFF"), 20.0)
        self.assertLess(contrast_ratio("#CCCCCC", "#FFFFFF"), 2.0)

        low_contrast_spec = {
            "style": {"preset": "jr_east", "header_bg": "#FFFFFF", "header_text": "#DDDDDD"},
            "layout": {"type": "station_matrix"},
            "hours": [{"hour": 8, "departures": [{"minute": 10}]}],
        }
        a11y_warns = audit_contrast_warnings(low_contrast_spec)
        self.assertTrue(any("low contrast" in w for w in a11y_warns))

    def test_slice_photo_crop_boxes_and_bounds(self) -> None:
        boxes = compute_crop_boxes(1200, 2400, rows=4, cols=2, overlap=0.10)
        self.assertEqual(len(boxes), 8)
        self.assertEqual(boxes[0]["x"], 0)
        self.assertEqual(boxes[0]["y"], 0)
        self.assertEqual(boxes[-1]["x"] + boxes[-1]["w"], 1200)
        self.assertEqual(boxes[-1]["y"] + boxes[-1]["h"], 2400)
        # Adjacent rows must overlap
        self.assertGreater(boxes[0]["y"] + boxes[0]["h"], boxes[2]["y"])

        with self.assertRaises(ValueError):
            compute_crop_boxes(1000, 1000, rows=0)
        with self.assertRaises(ValueError):
            compute_crop_boxes(1000, 1000, overlap=0.5)

        # End-to-end slice test on a valid stdlib-generated 32x64 PNG
        import struct
        import zlib

        def _make_png(w: int, h: int) -> bytes:
            def _chunk(tag: bytes, data: bytes) -> bytes:
                return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)

            raw = b"".join(b"\x00" + b"\x20\x40\x60" * w for _ in range(h))
            return (
                b"\x89PNG\r\n\x1a\n"
                + _chunk(b"IHDR", struct.pack("!IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + _chunk(b"IDAT", zlib.compress(raw))
                + _chunk(b"IEND", b"")
            )

        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "sample.png"
            src.write_bytes(_make_png(32, 64))
            out_dir = Path(td) / "strips"
            try:
                manifest = slice_photo(src, out_dir, rows=2, cols=1, overlap=0.1)
            except RuntimeError as exc:
                if "No image slicing backend" in str(exc):
                    self.skipTest(str(exc))
                raise
            self.assertEqual(len(manifest["tiles"]), 2)
            for t in manifest["tiles"]:
                self.assertTrue(Path(t["path"]).exists())


class AllPresetsAndExamplesRegressionTests(unittest.TestCase):
    def test_all_examples_and_39_presets_compile_to_valid_xml(self) -> None:
        ex_dir = REPO_ROOT / "skills" / "rail-timetable" / "examples"
        examples = sorted(ex_dir.glob("*.timetable.json"))
        self.assertGreaterEqual(len(examples), 13)
        self.assertEqual(len(PRESETS), 39)

        for p in examples:
            spec = json.loads(p.read_text(encoding="utf-8"))
            errs, warns = validate_timetable_dict(spec)
            self.assertEqual(errs, [], f"{p.name} errors: {errs}")
            self.assertEqual(warns, [], f"{p.name} warnings: {warns}")
            svg, style = compile_timetable(spec)
            ET.fromstring(svg)
            html_doc = build_interactive_html(svg, spec, style)
            self.assertEqual(html_doc.lower().count("</script>"), 1)
            self.assertIn("@media print", html_doc)
            self.assertIn("clockTime", html_doc)

        layout_to_ex = {
            "station_matrix": ex_dir / "minatomirai-bashamichi-weekday.timetable.json",
            "line_jikokuhyo": ex_dir / "tokaido-odoriko-jikokuhyo.timetable.json",
            "train_diagram": ex_dir / "odakyu-morning-overtake-dia.timetable.json",
            "abfahrtsplan": ex_dir / "db-frankfurt-abfahrt.timetable.json",
            "headway_card": ex_dir / "hk-mtr-island-headway.timetable.json",
            "netzgrafik": ex_dir / "sbb-zurich-netzgrafik.timetable.json",
            "last_train_tree": ex_dir / "jr-shinjuku-last-train.timetable.json",
            "clockface_spine": ex_dir / "tfl-mill-hill-east-pocket.timetable.json",
            "departure_board": ex_dir / "jr-tokyo-led-board.timetable.json",
        }
        for pname, cfg in sorted(PRESETS.items()):
            lt = cfg["default_layout"]
            spec = json.loads(layout_to_ex[lt].read_text(encoding="utf-8"))
            spec.setdefault("style", {})["preset"] = pname
            spec["layout"] = {"type": lt}
            errs, warns = validate_timetable_dict(spec)
            self.assertEqual(errs, [], f"preset {pname} errors: {errs}")
            self.assertEqual(warns, [], f"preset {pname} warnings: {warns}")
            svg, _ = compile_timetable(spec)
            ET.fromstring(svg)


if __name__ == "__main__":
    unittest.main()
