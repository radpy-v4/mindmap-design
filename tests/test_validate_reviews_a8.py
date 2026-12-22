"""Complexity regression guard for roadmap A8 refactorings (_parse_js, query_search, validate_reviews)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design.flow import analyze_python_file  # noqa: E402


class RoadmapA8ComplexityTests(unittest.TestCase):
    def test_every_function_in_render_py_has_cyclomatic_complexity_below_20(self):
        res = analyze_python_file(ROOT / "mindmap_design" / "render.py")
        by_name = {fn["name"]: fn["complexity"] for fn in res["functions"]}
        self.assertIn("validate_reviews", by_name)
        self.assertLess(by_name["validate_reviews"], 20)
        offenders = {name: cc for name, cc in by_name.items() if cc >= 20}
        self.assertEqual(offenders, {}, f"render.py functions with CC >= 20: {offenders}")

    def test_every_function_in_query_search_py_has_cyclomatic_complexity_below_20(self):
        res = analyze_python_file(ROOT / "mindmap_design" / "query" / "search.py")
        by_name = {fn["name"]: fn["complexity"] for fn in res["functions"]}
        self.assertIn("query_search", by_name)
        self.assertLess(by_name["query_search"], 20)
        offenders = {name: cc for name, cc in by_name.items() if cc >= 20}
        self.assertEqual(offenders, {}, f"query/search.py functions with CC >= 20: {offenders}")

    def test_js_parser_in_scanner_py_has_cyclomatic_complexity_below_20(self):
        res = analyze_python_file(ROOT / "mindmap_design" / "scanner.py")
        by_name = {fn["name"]: fn["complexity"] for fn in res["functions"]}
        self.assertIn("CodeGraph._parse_js", by_name)
        js_offenders = {
            name: cc
            for name, cc in by_name.items()
            if (name == "CodeGraph._parse_js" or name.startswith("_JsFileParser.")) and cc >= 20
        }
        self.assertEqual(js_offenders, {}, f"JS parser methods with CC >= 20: {js_offenders}")


if __name__ == "__main__":
    unittest.main()
