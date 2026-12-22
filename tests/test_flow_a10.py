"""Regression tests for static signal positioning, bug-risk hotspot ranking, and AST rules (roadmap A10)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design.docs import write_static_findings  # noqa: E402
from mindmap_design.flow import analyze_project, analyze_python_source  # noqa: E402
from mindmap_design.render import render_flow_html  # noqa: E402


def _codes(src: str) -> set[str]:
    return {f["code"] for fn in analyze_python_source(src)["functions"] for f in fn["findings"]}


class StaticPositioningAndRulesTests(unittest.TestCase):
    def test_mutable_default_argument_detected_for_literals_and_constructors(self):
        bad_list = "def add_item(x, bucket=[]):\n    bucket.append(x)\n    return bucket\n"
        bad_kw = "def configure(*, opts=dict(), seen=set()):\n    return opts, seen\n"
        safe_none = "def add_safe(x, bucket=None):\n    bucket = [] if bucket is None else bucket\n    return bucket\n"
        safe_tuple = "def fixed(items=(1, 2), flag=False):\n    return items, flag\n"

        self.assertIn("MUTABLE_DEFAULT_ARG", _codes(bad_list))
        res_kw = analyze_python_source(bad_kw)
        kw_findings = [f for f in res_kw["functions"][0]["findings"] if f["code"] == "MUTABLE_DEFAULT_ARG"]
        self.assertEqual(len(kw_findings), 2)
        self.assertTrue(all(f["category"] == "bug_risk" for f in kw_findings))
        self.assertNotIn("MUTABLE_DEFAULT_ARG", _codes(safe_none))
        self.assertNotIn("MUTABLE_DEFAULT_ARG", _codes(safe_tuple))

    def test_finally_overrides_exit_catches_escaping_return_and_break_without_false_positives(self):
        bad_return = (
            "def load(x):\n"
            "    try:\n"
            "        return 1 / x\n"
            "    finally:\n"
            "        return 0\n"
        )
        bad_break = (
            "def loop_work(xs):\n"
            "    for x in xs:\n"
            "        try:\n"
            "            1 / x\n"
            "        finally:\n"
            "            break\n"
        )
        safe_inner_loop_and_def = (
            "def cleanup(items):\n"
            "    try:\n"
            "        return len(items)\n"
            "    finally:\n"
            "        def helper():\n"
            "            return 42\n"
            "        for item in items:\n"
            "            if not item:\n"
            "                break\n"
            "        helper()\n"
        )
        self.assertIn("FINALLY_OVERRIDES_EXIT", _codes(bad_return))
        self.assertIn("FINALLY_OVERRIDES_EXIT", _codes(bad_break))
        self.assertNotIn("FINALLY_OVERRIDES_EXIT", _codes(safe_inner_loop_and_def))

    def test_bug_risk_candidates_rank_above_pure_complexity_and_nesting_hotspots(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            # Create 3 high-complexity + deep-nesting functions (2 maintainability flags each: CC >= 10, depth >= 4)
            # and 1 low-complexity function with 1 genuine bug-risk flag (SWALLOWED_EXCEPTION only).
            complex_fns = "\n\n".join(
                f"def complex_{i}(x):\n"
                "    if x == 1:\n"
                "        if x > 0:\n"
                "            if x < 10:\n"
                "                if x != 5:\n"
                "                    return 1\n"
                "    if x == 2:\n        return 2\n"
                "    if x == 3:\n        return 3\n"
                "    if x == 4:\n        return 4\n"
                "    if x == 6:\n        return 6\n"
                "    if x == 7:\n        return 7\n"
                "    if x == 8:\n        return 8\n"
                "    return 0\n"
                for i in range(3)
            )
            bug_fn = (
                "\n\ndef swallow_one(fn):\n"
                "    try:\n"
                "        fn()\n"
                "    except Exception:\n"
                "        pass\n"
            )
            (proj / "mod.py").write_text(complex_fns + bug_fn, encoding="utf-8")
            hotspots, findings = analyze_project(proj, ["mod.py"], max_functions=2)
            # swallow_one (1 bug-risk flag) must rank above complex_* (2 maintainability flags each)
            self.assertEqual(hotspots["functions"][0]["name"], "swallow_one")
            self.assertEqual(hotspots["bug_risk_findings"], 1)
            self.assertEqual(hotspots["maintainability_findings"], 6)

            html, _ = render_flow_html(hotspots)
            self.assertIn("AI Verifies Bugs", html)
            self.assertIn('"bug_risk_findings": 1', html)

            md_path = write_static_findings(
                findings,
                proj / "static_findings.md",
                title="Demo",
                total_functions=hotspots["total_functions"],
                flagged_functions=hotspots["flagged_functions"],
                shown=len(hotspots["functions"]),
            )
            md_text = md_path.read_text(encoding="utf-8")
            self.assertIn("Bug-risk candidates (1)", md_text)


if __name__ == "__main__":
    unittest.main()
