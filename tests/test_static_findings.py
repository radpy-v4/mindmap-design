"""Static findings: every flag is kept (Flow Map shows only top-N) and written to ``static_findings.md``."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design import docs  # noqa: E402
from mindmap_design.cli import main as cli_main  # noqa: E402
from mindmap_design.config import ConfigError, load_config  # noqa: E402
from mindmap_design.docs import (  # noqa: E402
    format_findings,
    query_findings,
    write_static_findings,
    write_static_findings_json,
)
from mindmap_design.flow import analyze_project, analyze_project_hotspots, analyze_python_source  # noqa: E402
from mindmap_design.render import render_flow_html  # noqa: E402

SWALLOW = "def f{n}(x):\n    try:\n        x()\n    except ValueError:\n        pass\n"


def make_project(base: Path, n: int = 6) -> None:
    base.mkdir(parents=True, exist_ok=True)
    (base / "mod.py").write_text("\n".join(SWALLOW.format(n=i) for i in range(n)), encoding="utf-8")


def finding(code="SWALLOWED_EXCEPTION", severity="warn", file="a.py", line=3, function="f", fn_line=1, fn_end=9,
            complexity=2, max_depth=1):
    return {"severity": severity, "code": code, "file": file, "line": line, "function": function,
            "fn_line": fn_line, "fn_end": fn_end, "complexity": complexity, "max_depth": max_depth}


def run_cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli_main(list(argv))
    return code, out.getvalue()


class AnalyzeProjectTests(unittest.TestCase):
    def test_every_flag_is_kept_even_when_flow_map_shows_top_n(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            make_project(base, 6)
            hot, found = analyze_project(base, ["mod.py"], max_functions=2)
            self.assertEqual(len(hot["functions"]), 2)
            self.assertEqual(hot["total_functions"], 6)
            self.assertEqual(hot["flagged_functions"], 6)
            self.assertEqual(len(found), 6)
            self.assertEqual({f["code"] for f in found}, {"SWALLOWED_EXCEPTION"})
            self.assertEqual({f["function"] for f in found}, {f"f{i}" for i in range(6)})
            self.assertTrue(all(f["file"] == "mod.py" and f["fn_line"] <= f["line"] <= f["fn_end"] for f in found))
            self.assertNotIn("code_slice", found[0])  # compact: no code, no CFG

    def test_hotspots_wrapper_is_unchanged_and_has_counters(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            make_project(base, 3)
            hot = analyze_project_hotspots(base, ["mod.py"], max_functions=1)
            self.assertEqual(len(hot["functions"]), 1)
            self.assertEqual(hot["total_functions"], 3)


class StaticFindingsReportTests(unittest.TestCase):
    def render(self, findings, reviews=None, lang="en", **kw):
        with tempfile.TemporaryDirectory() as d:
            out = write_static_findings(findings, Path(d) / "sf.md", title="Demo", lang=lang, reviews=reviews,
                                        total_functions=10, shown=2, **kw)
            return out.read_text(encoding="utf-8")

    def test_errors_first_and_maintainability_in_separate_section(self):
        text = self.render([
            finding("HIGH_COMPLEXITY", "warn", function="big", complexity=30),
            finding("SWALLOWED_EXCEPTION", "warn", function="swallow"),
            finding("UNREACHABLE_CODE", "error", function="dead"),
        ])
        self.assertIn("Unverified Candidates", text)
        self.assertIn("audit_report.md", text)
        self.assertLess(text.index("`dead`"), text.index("`swallow`"))
        self.assertLess(text.index("Bug-risk candidates (2)"), text.index("Maintainability signals (1)"))
        self.assertLess(text.index("`swallow`"), text.index("`big`"))
        self.assertIn("3 flag(s) in 3 function(s) (10 functions analyzed)", text)
        self.assertIn("top 2", text)

    def test_same_severity_risks_sorted_by_descending_complexity(self):
        text = self.render([
            finding("INCONSISTENT_RETURN", "warn", function="low_cc", complexity=2, line=10),
            finding("SWALLOWED_EXCEPTION", "warn", function="high_cc", complexity=53, line=20),
            finding("UNREACHABLE_CODE", "error", function="err_low", complexity=3, line=30),
        ])
        self.assertLess(text.index("`err_low`"), text.index("`high_cc`"))
        self.assertLess(text.index("`high_cc`"), text.index("`low_cc`"))

    def test_static_findings_json_query_filters_and_staleness(self):
        with tempfile.TemporaryDirectory() as d:
            proj = Path(d)
            (proj / "svc.py").write_text("def run():\n    return 1\n", encoding="utf-8")
            (proj / "api.py").write_text("def ep():\n    return 2\n", encoding="utf-8")

            with self.assertRaises(FileNotFoundError):
                query_findings(proj)

            st_svc = (proj / "svc.py").stat()
            st_api = (proj / "api.py").stat()
            rows = [
                finding("SWALLOWED_EXCEPTION", "warn", file="svc.py", line=2, function="run", complexity=12),
                finding("HIGH_COMPLEXITY", "warn", file="svc.py", line=1, function="run", complexity=12),
                finding("INCONSISTENT_RETURN", "warn", file="api.py", line=2, function="ep", complexity=4),
            ]
            out_dir = proj / "mindmap-out"
            write_static_findings_json(
                rows,
                out_dir / "static_findings.json",
                root_name=proj.name,
                lang="en",
                file_stamps={"svc.py": [st_svc.st_mtime_ns, st_svc.st_size], "api.py": [st_api.st_mtime_ns, st_api.st_size]},
                module_by_file={"svc.py": "services", "api.py": "api"},
                total_functions=2,
                flagged_functions=2,
            )
            reviews_file = proj / "reviews.json"
            reviews_file.write_text(json.dumps([{"code": "R-1", "file": "svc.py", "target": "run", "verdict": "ok"}]),
                                    encoding="utf-8")

            with mock.patch("mindmap_design.flow.analyze_python_source", side_effect=AssertionError("must not re-parse")):
                res_scope = query_findings(proj, scope="services", min_cc=10)
                self.assertEqual(res_scope["matched"], 2)
                self.assertEqual(res_scope["stale_count"], 0)
                self.assertEqual(res_scope["findings"][0]["code"], "SWALLOWED_EXCEPTION")

                res_flag = query_findings(proj, flag="INCONSISTENT_RETURN")
                self.assertEqual(res_flag["matched"], 1)
                self.assertEqual(res_flag["findings"][0]["module"], "api")

                res_unrev = query_findings(proj, unreviewed_only=True, reviews_path=reviews_file)
                self.assertEqual(res_unrev["matched"], 1)
                self.assertEqual(res_unrev["findings"][0]["file"], "api.py")

            (proj / "svc.py").write_text("def run():\n    return 99\n", encoding="utf-8")
            stale_res = query_findings(proj, lang="tr")
            self.assertEqual(stale_res["stale_count"], 1)
            self.assertIn("UYARI:", format_findings(stale_res))

    def test_maintainability_rows_are_capped_with_explicit_notice(self):
        many = [finding("HIGH_COMPLEXITY", function=f"g{i}", complexity=10 + i) for i in range(5)]
        with mock.patch.object(docs, "MAINTAINABILITY_ROW_CAP", 2):
            text = self.render(many)
        self.assertIn("Maintainability signals (5)", text)
        self.assertIn("`g4`", text)
        self.assertIn("`g3`", text)
        self.assertNotIn("`g0`", text)
        self.assertIn("Showing the 2 most complex of 5", text)

    def test_related_review_is_matched_by_target_line_and_path_style(self):
        reviews = [
            {"code": "T-01", "verdict": "bug", "file": "src\\a.py", "target": "Svc.run", "line": None},
            {"code": "T-02", "verdict": "ok", "file": "./src/a.py", "target": "", "line": 42},
            {"code": "T-03", "verdict": "risk", "file": "other.py", "target": "Svc.run", "line": 42},
        ]
        rows = [
            finding(file="src/a.py", function="Svc.run", fn_line=10, fn_end=20),   # target match -> T-01
            finding(file="src/a.py", function="helper", fn_line=40, fn_end=50),    # line inside -> T-02 (intentional)
            finding(file="src/a.py", function="lonely", fn_line=60, fn_end=70),    # no match
        ]
        text = self.render(rows, reviews)
        line_run = next(ln for ln in text.splitlines() if "`Svc.run`" in ln)
        line_helper = next(ln for ln in text.splitlines() if "`helper`" in ln)
        line_lonely = next(ln for ln in text.splitlines() if "`lonely`" in ln)
        self.assertIn("T-01 🔴", line_run)
        self.assertNotIn("T-03", text)  # same function name but different file
        self.assertIn("T-02 ✅ intentional (L42)", line_helper)  # review's own line shown, so flags can be told apart
        self.assertNotIn("(L", line_run)  # T-01 has no line
        self.assertTrue(line_lonely.rstrip().endswith("| — |"))

    def test_empty_and_turkish(self):
        self.assertIn("No static flags detected", self.render([]))
        text = self.render([finding("UNREACHABLE_CODE", "error")], lang="tr")
        self.assertIn("Statik Bulgular", text)
        self.assertIn("🔴 hata", text)


class CliStaticFindingsTests(unittest.TestCase):
    def test_build_writes_full_list_and_honours_hotspots_flag(self):
        with tempfile.TemporaryDirectory() as d:
            proj, out = Path(d) / "proj", Path(d) / "out"
            make_project(proj, 4)
            code, stdout = run_cli("build", str(proj), "-o", str(out), "--hotspots", "1")
            self.assertEqual(code, 0)
            text = (out / "static_findings.md").read_text(encoding="utf-8")
            for i in range(4):
                self.assertIn(f"`f{i}`", text)
            self.assertIn("top 1", text)
            self.assertIn("4 unverified flag(s) in 4 function(s)", stdout)
            index = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn("static_findings.md", index)
            self.assertIn("total_functions", index)

    def test_reviews_are_linked_into_static_findings(self):
        with tempfile.TemporaryDirectory() as d:
            proj, out = Path(d) / "proj", Path(d) / "out"
            make_project(proj, 2)
            reviews = Path(d) / "reviews.json"
            reviews.write_text(json.dumps([{"code": "AUD-7", "verdict": "bug", "file": "mod.py", "target": "f1",
                                            "title": "t"}]), encoding="utf-8")
            self.assertEqual(run_cli("build", str(proj), "-o", str(out), "--reviews", str(reviews))[0], 0)
            static_md = (out / "static_findings.md").read_text(encoding="utf-8")
            lines = static_md.splitlines()
            self.assertIn("AUD-7 🔴", next(ln for ln in lines if "`f1`" in ln))
            self.assertNotIn("AUD-7", next(ln for ln in lines if "`f0`" in ln))
            self.assertNotIn("no AI reviews embedded yet", static_md)
            self.assertIn("const HAS_REVIEWS = true;", (out / "index.html").read_text(encoding="utf-8"))

    def test_missing_reviews_shows_three_step_guidance_in_cli_static_findings_and_studio(self):
        with tempfile.TemporaryDirectory() as d:
            proj, out = Path(d) / "proj", Path(d) / "out"
            make_project(proj, 1)
            # 1) Missing --reviews prints error + 2-line workflow hint (EN & TR)
            for lang, expected_hint in (("en", "not generated by `mindmap build`"), ("tr", "otomatik üretmez")):
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    rc = cli_main(["build", str(proj), "-o", str(out), "--lang", lang, "--reviews", str(Path(d) / "nope.json")])
                self.assertEqual(rc, 1)
                stderr = err.getvalue()
                self.assertIn("error: Reviews path not found:", stderr)
                self.assertIn("hint:", stderr)
                self.assertIn(expected_hint, stderr)
            # 2) Build without --reviews surfaces the 3-step callout in static_findings.md & index.html
            self.assertEqual(run_cli("build", str(proj), "-o", str(out), "--lang", "tr")[0], 0)
            static_md = (out / "static_findings.md").read_text(encoding="utf-8")
            self.assertIn("Sonraki adım (henüz AI incelemesi gömülmedi)", static_md)
            self.assertIn("--reviews reviews.json --strict-reviews", static_md)
            index_html = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn("const HAS_REVIEWS = false;", index_html)
            self.assertIn('id="studioReviewBanner"', index_html)

    def test_non_python_project_writes_no_static_findings(self):
        with tempfile.TemporaryDirectory() as d:
            proj, out = Path(d) / "proj", Path(d) / "out"
            proj.mkdir()
            (proj / "a.js").write_text("function a() { return 1; }\n", encoding="utf-8")
            self.assertEqual(run_cli("build", str(proj), "-o", str(out))[0], 0)
            self.assertFalse((out / "static_findings.md").exists())

    def test_hotspots_must_be_positive(self):
        for bad in ("0", "-3", "abc"):
            with self.subTest(bad=bad), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli_main(["build", ".", "--hotspots", bad])

    def test_max_hotspots_config_key(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            self.assertEqual(load_config(base).max_hotspots, 20)
            (base / "mindmap.config.json").write_text(json.dumps({"max_hotspots": 3}), encoding="utf-8")
            self.assertEqual(load_config(base).max_hotspots, 3)
            (base / "mindmap.config.json").write_text(json.dumps({"max_hotspots": 0}), encoding="utf-8")
            with self.assertRaises(ConfigError):
                load_config(base)

    def test_config_max_hotspots_is_used_by_build(self):
        with tempfile.TemporaryDirectory() as d:
            proj, out = Path(d) / "proj", Path(d) / "out"
            make_project(proj, 4)
            (proj / "mindmap.config.json").write_text(json.dumps({"max_hotspots": 2}), encoding="utf-8")
            self.assertEqual(run_cli("build", str(proj), "-o", str(out))[0], 0)
            self.assertIn("top 2", (out / "static_findings.md").read_text(encoding="utf-8"))


class InfiniteLoopYieldTests(unittest.TestCase):
    @staticmethod
    def codes(src):
        return {f["code"] for fn in analyze_python_source(src)["functions"] for f in fn["findings"]}

    def test_infinite_generator_is_not_flagged_but_real_hang_still_is(self):
        gen = "def lengths():\n    yield 1\n    while True:\n        yield 2\n"
        gen_from = "def g(xs):\n    while True:\n        yield from xs\n"
        hang = "def h():\n    while True:\n        work()\n"
        # a yield inside a nested def must not hide a real hang in the outer loop
        nested = "def k():\n    while True:\n        def inner():\n            yield 1\n        work()\n"
        self.assertNotIn("INFINITE_LOOP_RISK", self.codes(gen))
        self.assertNotIn("INFINITE_LOOP_RISK", self.codes(gen_from))
        self.assertIn("INFINITE_LOOP_RISK", self.codes(hang))
        self.assertIn("INFINITE_LOOP_RISK", self.codes(nested))


class FlowTemplateTests(unittest.TestCase):
    def test_scope_label_is_wired_and_uses_text_content_only(self):
        data = {"file": "Project Hotspots", "lang": "en", "multi_file": True, "source_lines": [], "functions": [],
                "total_functions": 50, "flagged_functions": 12, "findings_file": "static_findings.md"}
        html, _ = render_flow_html(data)
        self.assertIn('id="metricScope"', html)
        self.assertIn('"total_functions": 50', html)
        self.assertIn("pill.textContent = text", html)


class FalsePositiveReductionTests(unittest.TestCase):
    @staticmethod
    def codes(src):
        return {f["code"] for fn in analyze_python_source(src)["functions"] for f in fn["findings"]}

    def test_explicit_return_none_is_not_inconsistent_but_implicit_fallthrough_is(self):
        explicit_none = "def find_item(x):\n    if x < 0:\n        return None\n    return x\n"
        bare_return = "def find_item(x):\n    if x < 0:\n        return\n    return x\n"
        fallthrough = "def find_item(x):\n    if x > 0:\n        return x\n"
        self.assertNotIn("INCONSISTENT_RETURN", self.codes(explicit_none))
        self.assertIn("INCONSISTENT_RETURN", self.codes(bare_return))
        self.assertIn("INCONSISTENT_RETURN", self.codes(fallthrough))

    def test_flat_elif_chain_does_not_inflate_nesting_depth(self):
        elif_chain = (
            "def route(x):\n"
            "    if x == 1:\n        return 1\n"
            "    elif x == 2:\n        return 2\n"
            "    elif x == 3:\n        return 3\n"
            "    elif x == 4:\n        return 4\n"
            "    else:\n        return 0\n"
        )
        deep_nested = (
            "def deep(a, b, c, d):\n"
            "    if a:\n        if b:\n            if c:\n                if d:\n                    return 1\n    return 0\n"
        )
        self.assertNotIn("DEEP_NESTING", self.codes(elif_chain))
        self.assertIn("DEEP_NESTING", self.codes(deep_nested))

    def test_specific_except_continue_not_flagged_but_broad_or_pass_is(self):
        specific_continue = (
            "def read_all(paths):\n"
            "    for p in paths:\n"
            "        try:\n            p()\n"
            "        except OSError:\n            continue\n"
        )
        tuple_continue = (
            "def parse_all(items):\n"
            "    for x in items:\n"
            "        try:\n            x()\n"
            "        except (OSError, ValueError):\n            continue\n"
        )
        specific_pass = "def f(x):\n    try:\n        x()\n    except TimeoutError:\n        pass\n"
        broad_continue = "def g(xs):\n    for x in xs:\n        try:\n            x()\n        except Exception:\n            continue\n"
        bare_continue = "def h(xs):\n    for x in xs:\n        try:\n            x()\n        except:\n            continue\n"
        self.assertNotIn("SWALLOWED_EXCEPTION", self.codes(specific_continue))
        self.assertNotIn("SWALLOWED_EXCEPTION", self.codes(tuple_continue))
        self.assertIn("SWALLOWED_EXCEPTION", self.codes(specific_pass))
        self.assertIn("SWALLOWED_EXCEPTION", self.codes(broad_continue))
        self.assertIn("SWALLOWED_EXCEPTION", self.codes(bare_continue))

    def test_turkish_static_findings_note_spelling(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            out_md = Path(tmp) / "static_findings.md"
            write_static_findings([], out_md, title="Demo", lang="tr", total_functions=0, flagged_functions=0, shown=0)
            text = out_md.read_text(encoding="utf-8")
            self.assertIn("**adaydır**", text)
            self.assertNotIn("**aday**tır", text)


if __name__ == "__main__":
    unittest.main()
