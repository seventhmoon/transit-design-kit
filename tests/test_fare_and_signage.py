#!/usr/bin/env python3
"""Zero-dependency security & rendering regression tests for `rail-fare-table` and `rail-signage`."""

from __future__ import annotations
import json
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_skill_module(skill_name: str, mod_name: str):
    sdir = str(REPO_ROOT / "skills" / skill_name / "scripts")
    sys.path = [p for p in sys.path if p != sdir]
    sys.path.insert(0, sdir)
    for m in [k for k in list(sys.modules) if k == "lib" or k.startswith("lib.")]:
        del sys.modules[m]
    return __import__(mod_name)


class RailFareTableTests(unittest.TestCase):
    def test_all_fare_examples_and_presets_compile_to_valid_xml(self) -> None:
        render_mod = _load_skill_module("rail-fare-table", "render_fare_table")
        val_mod = _load_skill_module("rail-fare-table", "validate_fare")
        ex_dir = REPO_ROOT / "skills" / "rail-fare-table" / "examples"
        examples = sorted(ex_dir.glob("*.fare.json"))
        self.assertGreaterEqual(len(examples), 3)
        for p in examples:
            spec = json.loads(p.read_text(encoding="utf-8"))
            errs, warns = val_mod.validate_fare_dict(spec)
            self.assertEqual(errs, [], f"{p.name}: {errs}")
            self.assertEqual(warns, [], f"{p.name}: {warns}")
            svg, _ = render_mod.compile_fare_table(spec)
            ET.fromstring(svg)

    def test_fare_validator_blocks_unsafe_colors(self) -> None:
        val_mod = _load_skill_module("rail-fare-table", "validate_fare")
        errs, _ = val_mod.validate_fare_dict(
            {
                "meta": {"title": "Bad"},
                "style": {"header_bg": "red;}</style><script>alert(1)</script>"},
                "layout": {"type": "zone_matrix"},
                "columns": [{"id": "a", "label": "A"}],
                "rows": [{"label": "Z1", "values": {"a": "£1"}}],
            }
        )
        self.assertTrue(errs)


class RailSignageTests(unittest.TestCase):
    def test_all_signage_examples_and_nameplate_presets_compile_to_valid_xml(self) -> None:
        render_mod = _load_skill_module("rail-signage", "render_signage")
        val_mod = _load_skill_module("rail-signage", "validate_signage")
        ex_dir = REPO_ROOT / "skills" / "rail-signage" / "examples"
        examples = sorted(ex_dir.glob("*.signage.json"))
        self.assertGreaterEqual(len(examples), 3)
        for p in examples:
            spec = json.loads(p.read_text(encoding="utf-8"))
            errs, warns = val_mod.validate_signage_dict(spec)
            self.assertEqual(errs, [], f"{p.name}: {errs}")
            self.assertEqual(warns, [], f"{p.name}: {warns}")
            svg, _ = render_mod.compile_signage(spec)
            ET.fromstring(svg)

        # Exercise TfL Roundel, NYC Vignelli, and HK MTR nameplate presets too
        for preset in ("tfl_roundel", "nyc_vignelli", "hk_mtr", "hankyu", "tokyo_metro"):
            svg, _ = render_mod.compile_signage(
                {
                    "style": {"preset": preset},
                    "layout": {"type": "station_nameplate"},
                    "station": {
                        "name": "Central",
                        "name_en": "Central",
                        "code": "C01",
                        "lines": [{"symbol": "A", "color": "#0039A6"}],
                    },
                }
            )
            ET.fromstring(svg)


if __name__ == "__main__":
    unittest.main()
