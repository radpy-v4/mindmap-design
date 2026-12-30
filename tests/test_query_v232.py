from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design.cli import main as cli_main  # noqa: E402
from mindmap_design.query import (  # noqa: E402
    QUERY_KINDS,
    format_query_result,
    load_graph_data,
    query_review_context,
    query_search,
    run_query,
)

SAMPLE = ROOT / "examples" / "sample-shop"


class QueryV232Tests(unittest.TestCase):
    def test_all_query_kinds_dict_first_on_sample_shop(self):
        data = load_graph_data(project_root=SAMPLE)
        self.assertIn("overview", QUERY_KINDS)

        ov = run_query(data, "overview")
        self.assertEqual(ov["kind"], "overview")
        self.assertGreater(ov["code_files"], 0)
        self.assertTrue(ov["hubs"])
        self.assertTrue(ov["entry_points"])
        self.assertIn("exact_calls", ov["stats"])
        self.assertIn("Overview:", format_query_result(ov))

        for target in ("sym:OrderService", "doc:checkout", "route:/orders", "table:orders", "path:orders.py:54", "Order"):
            sr = run_query(data, "search", target)
            self.assertEqual(sr["kind"], "search")
            self.assertGreater(sr["total"], 0, target)
            self.assertIn("Search", format_query_result(sr))

        path_line = run_query(data, "search", "path:orders.py:54")
        self.assertTrue(path_line["matches"][0].get("enclosing"))

    def test_callees_and_trace_cycles_and_truncation(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            (proj / "cycle.py").write_text(
                "def alpha():\n"
                "    return beta()\n\n"
                "def beta():\n"
                "    return alpha()\n\n"
                "def entry():\n"
                "    return alpha()\n",
                encoding="utf-8",
            )
            data = load_graph_data(project_root=proj)

            cal = run_query(data, "callees", "entry", depth=4)
            self.assertGreaterEqual(cal["cycles"], 1)
            self.assertIn("[cycle]", format_query_result(cal))

            tr = run_query(data, "trace", "beta", depth=4)
            self.assertGreaterEqual(tr["cycles"], 1)
            self.assertIn("name-only=", format_query_result(tr))

            # Verify truncated_nodes warning surfaces when graph reports truncated callers
            fake = {
                **data,
                "truncated": {"callers": {}, "callers_by_id": {"cycle.py::beta": 99}, "files": []},
            }
            tr_trunc = run_query(fake, "trace", "beta", depth=2)
            self.assertIn("cycle.py::beta", tr_trunc["truncated_nodes"])
            self.assertIn("truncated at:", format_query_result(tr_trunc))

    def test_tests_for_strategies_and_subclasses(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            (proj / "models.py").write_text(
                "class BaseItem:\n"
                "    pass\n\n"
                "class Book(BaseItem):\n"
                "    pass\n\n"
                "class Novel(Book):\n"
                "    pass\n",
                encoding="utf-8",
            )
            (proj / "billing.py").write_text(
                "def charge_card(amount):\n"
                "    return amount\n",
                encoding="utf-8",
            )
            (proj / "helper.py").write_text(
                "def format_total(v):\n"
                "    return str(v)\n",
                encoding="utf-8",
            )
            tests_dir = proj / "tests"
            tests_dir.mkdir()
            (tests_dir / "test_billing.py").write_text(
                "from billing import charge_card\n\n"
                "def test_charge():\n"
                "    assert charge_card(10) == 10\n",
                encoding="utf-8",
            )
            (tests_dir / "test_helper.py").write_text(
                "def test_smoke():\n"
                "    assert True\n",
                encoding="utf-8",
            )

            data = load_graph_data(project_root=proj)

            tf_exact = run_query(data, "tests_for", "charge_card")
            self.assertEqual(tf_exact["tests"][0]["file"], "tests/test_billing.py")
            self.assertEqual(tf_exact["tests"][0]["confidence"], "exact")

            tf_naming = run_query(data, "tests_for", "helper.py")
            self.assertEqual(tf_naming["tests"][0]["file"], "tests/test_helper.py")
            self.assertEqual(tf_naming["tests"][0]["confidence"], "naming")

            subs = run_query(data, "subclasses", "BaseItem")
            names = {s["name"]: s for s in subs["subclasses"]}
            self.assertEqual(names["Book"]["kind"], "direct")
            self.assertEqual(names["Novel"]["kind"], "indirect")
            self.assertEqual(names["Novel"]["via"], "Book")

    def test_overview_excludes_stdlib_and_cli_works(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            (proj / "app.py").write_text(
                "import json\nimport os\nimport requests\n\ndef main():\n    return requests.get('https://example.com')\n",
                encoding="utf-8",
            )
            data = load_graph_data(project_root=proj)
            ov = run_query(data, "overview")
            ext_pkgs = {x["package"] for x in ov["external_deps"]}
            self.assertIn("requests", ext_pkgs)
            self.assertNotIn("json", ext_pkgs)
            self.assertNotIn("os", ext_pkgs)

            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli_main(["query", "overview", "-p", str(proj)])
            self.assertEqual(rc, 0)
            self.assertIn("Overview:", out.getvalue())

    def test_review_context_delegates_without_duplication(self):
        # query_review_context lives in mindmap_design.query.review (A8-c); patch where it looks the helpers up
        review_mod = __import__("mindmap_design.query.review", fromlist=["query_callers"])
        with (
            mock.patch.object(review_mod, "query_callers", wraps=review_mod.query_callers) as m_callers,
            mock.patch.object(review_mod, "query_tests_for", wraps=review_mod.query_tests_for) as m_tests,
        ):
            res = query_review_context(SAMPLE, ["OrderService.process_checkout"], context_lines=2)
            self.assertEqual(m_callers.call_count, 1)
            self.assertEqual(m_tests.call_count, 1)
            self.assertTrue(res["items"][0]["found"])
            self.assertTrue(res["items"][0]["source"])

    def test_sym_search_does_not_match_filename_without_double_colon(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            (proj / "migrations").mkdir(parents=True)
            (proj / "services").mkdir(parents=True)
            (proj / "migrations" / "V1_nobet_init.py").write_text("def up():\n    pass\n", encoding="utf-8")
            (proj / "services" / "svc.py").write_text("class NobetService:\n    pass\n", encoding="utf-8")
            data = load_graph_data(project_root=proj)

            res = query_search(data, "sym:Nobet")
            labels = [m["label"] for m in res["matches"]]
            self.assertEqual(labels, ["NobetService"])

            exact_id = query_search(data, "sym:migrations/V1_nobet_init.py::up")
            self.assertEqual([m["label"] for m in exact_id["matches"]], ["up"])

    def test_s1_syntax_warning_suppressed_in_scan_and_flow(self):
        import warnings

        from mindmap_design.config import Config
        from mindmap_design.flow import analyze_python_source
        from mindmap_design.scanner import CodeGraph

        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            bad_escape = 'def f():\n    return r"ok" + "\\("\n'
            (proj / "escape.py").write_text(bad_escape, encoding="utf-8")

            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always", SyntaxWarning)
                graph = CodeGraph(Config(root=proj)).scan()
                analyze_python_source(bad_escape, filename="escape.py")
            syntax_warnings = [w for w in caught if issubclass(w.category, SyntaxWarning)]
            self.assertEqual(syntax_warnings, [])
            self.assertIn("escape.py", graph.files)

    def test_s2_unparsed_filenames_printed_in_build_output(self):
        import contextlib
        import io

        from mindmap_design.cli import main as cli_main

        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            (proj / "good.py").write_text("def ok():\n    return 1\n", encoding="utf-8")
            (proj / "broken.py").write_text("def oops(:\n    pass\n", encoding="utf-8")
            out_dir = Path(tmp) / "out"

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli_main(["build", str(proj), "-o", str(out_dir), "--no-html"])
            self.assertEqual(rc, 0)
            output = buf.getvalue()
            self.assertIn("1 unparsed", output)
            self.assertIn("Unparsed files: broken.py", output)

    def test_d5_d6_cli_query_lang_and_shared_stale_note(self):
        import contextlib
        import io
        import time

        from mindmap_design.cli import main as cli_main
        from mindmap_design.query import _stale_note

        self.assertEqual(_stale_note({"stale": True}, lang="en"), "\nnote: graph file is stale relative to source files on disk; re-run `mindmap build --cache`.")
        self.assertIn("grafik dosyası diskteki kaynak dosyalara göre eski", _stale_note({"_stale": True}, lang="tr"))

        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            src = proj / "mod.py"
            src.write_text("def alpha():\n    return 1\n", encoding="utf-8")
            out_dir = Path(tmp) / "out"
            with contextlib.redirect_stdout(io.StringIO()):
                cli_main(["build", str(proj), "-o", str(out_dir), "--no-html"])

            # Touch source file so graph becomes stale
            time.sleep(0.05)
            src.write_text("def alpha():\n    return 2\n", encoding="utf-8")

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli_main(["query", "overview", "-p", str(proj), "-g", str(out_dir / "code_graph.json"), "--lang", "tr"])
            self.assertEqual(rc, 0)
            self.assertIn("grafik dosyası diskteki kaynak dosyalara göre eski", buf.getvalue())

    def test_cached_query_auto_refreshes_stale_graph_and_docs_with_snapshot(self):
        import contextlib
        import io
        import time

        from mindmap_design.cli import main as cli_main

        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            src = proj / "mod.py"
            src.write_text("def alpha():\n    return 1\n", encoding="utf-8")
            out_dir = proj / "mindmap-out"
            with contextlib.redirect_stdout(io.StringIO()):
                rc = cli_main(["build", str(proj), "-o", str(out_dir), "--docs", "--cache", "--no-html", "--lang", "tr"])
            self.assertEqual(rc, 0)
            hub_readme = out_dir / "docs" / "README.md"
            self.assertIn("Anlık Görüntü:", hub_readme.read_text(encoding="utf-8"))

            time.sleep(0.05)
            src.write_text("def alpha():\n    return 1\n\ndef beta():\n    return alpha()\n", encoding="utf-8")

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli_main(["query", "callers", "alpha", "-p", str(proj), "--lang", "tr"])
            self.assertEqual(rc, 0)
            out_txt = buf.getvalue()
            self.assertIn("beta", out_txt)
            self.assertNotIn("grafik dosyası diskteki kaynak dosyalara göre eski", out_txt)
            self.assertIn("1 dosya · 2 sembol", hub_readme.read_text(encoding="utf-8"))

    def test_r1_g1_no_substring_fallback_and_did_you_mean(self):
        import time

        from mindmap_design.query import format_query_result, query_callers, query_search
        from mindmap_design.query._base import _did_you_mean

        data = load_graph_data(project_root=SAMPLE)

        # 1. Substring 'checko' must NOT match 'process_checkout' in callers/trace/tests_for/callees
        res = query_callers(data, "checko")
        self.assertFalse(res["found"])
        self.assertEqual(res["match"], "none")
        self.assertEqual(res["definitions"], [])
        self.assertTrue(any("checkout" in s.lower() for s in res["did_you_mean"]))
        txt = format_query_result(res)
        self.assertIn("Did you mean:", txt)
        self.assertIn("mindmap query search sym:checko", txt)

        # 2. Exact / qualified match types
        self.assertEqual(query_callers(data, "process_checkout")["match"], "exact")
        self.assertEqual(query_callers(data, "OrderService.process_checkout")["match"], "qualified")

        # 3. 6+ definitions -> hidden definitions note
        many_data = {
            "files": {
                f"m{i}.py": {
                    "lang": "python",
                    "lines": 10,
                    "symbols": [{"id": f"m{i}.py::run", "name": "run", "kind": "function", "line": 1, "end_line": 2}],
                }
                for i in range(7)
            },
            "edges": [],
            "callers": {},
            "callers_by_id": {},
        }
        many_res = query_callers(many_data, "run")
        self.assertTrue(many_res["found"])
        self.assertIn("(+2 more definitions; narrow with Class.method or file::Symbol)", format_query_result(many_res))

        # 4. Search typo -> did_you_mean in EN and TR; normal hit -> no did_you_mean; nonsense -> empty
        typo = query_search(data, "sym:proces_chekout")
        self.assertEqual(typo["matches"], [])
        self.assertIn("process_checkout", typo.get("did_you_mean", []))
        self.assertIn("Did you mean:", format_query_result(typo, lang="en"))
        self.assertIn("Bunu mu demek istediniz:", format_query_result(typo, lang="tr"))

        ok_search = query_search(data, "sym:process_checkout")
        self.assertNotIn("did_you_mean", ok_search)

        nonsense = query_search(data, "sym:zzzzqqqqxxxx999")
        self.assertNotIn("did_you_mean", nonsense)

        # 5. Latency upper bound on 100k synthetic symbols
        big_files = {
            "big.py": {
                "symbols": [{"name": f"sym_{i:05d}", "kind": "function", "line": i + 1} for i in range(100_000)]
            }
        }
        t0 = time.perf_counter()
        _did_you_mean(big_files, "sym_0004x")
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 1.5, f"_did_you_mean took {elapsed:.3f}s on 100k symbols")

    def test_d2_barrel_reexport_tests_for_and_blind_spots(self):
        from mindmap_design.config import Config
        from mindmap_design.diagnostics import compute_blind_spots
        from mindmap_design.modules import build_modules
        from mindmap_design.query import query_tests_for
        from mindmap_design.scanner import CodeGraph

        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            (proj / "pkg").mkdir(parents=True)
            (proj / "tests").mkdir(parents=True)
            (proj / "pkg" / "__init__.py").write_text("from .sub import helper\n", encoding="utf-8")
            (proj / "pkg" / "sub.py").write_text("def helper():\n    return 1\n", encoding="utf-8")
            (proj / "pkg" / "a.py").write_text("from pkg.sub import helper\n", encoding="utf-8")
            (proj / "pkg" / "b.py").write_text("from pkg.sub import helper\n", encoding="utf-8")
            (proj / "tests" / "test_pkg.py").write_text("from pkg import helper\n", encoding="utf-8")

            data = load_graph_data(project_root=proj)
            res = query_tests_for(data, "pkg/sub.py")
            self.assertTrue(res["found"])
            self.assertTrue(any(t["file"] == "tests/test_pkg.py" and t["confidence"] == "re-export" for t in res["tests"]))

            cfg = Config(root=proj)
            gview = CodeGraph(cfg)
            gview.files = data["files"]
            gview.edges = {(a, b): int(w) for a, b, w in data["edges"]}
            mods = build_modules(gview, cfg)
            bs = compute_blind_spots(data, mods)
            self.assertEqual(bs["untested_hubs"], [])
            self.assertEqual(bs["tested_hub_ratio"], 1.0)

    def test_r4_caller_resolution_precision_golden(self):
        from mindmap_design.config import Config
        from mindmap_design.scanner import CodeGraph
        from tests.synthetic_fixture import generate_synthetic_project

        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "syn"
            generate_synthetic_project(proj)
            g = CodeGraph(Config(root=proj)).scan()
            self.assertEqual(g.stats["exact_calls"], 2692)
            self.assertLessEqual(g.stats["name_only_calls"], 1)
            self.assertEqual(g.stats["ambiguous_calls"], 0)
            self.assertEqual(g.stats["unresolved_calls"], 906)

    def test_g3_search_fan_in_ranking(self):
        from mindmap_design.query import format_query_result, query_search

        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            (proj / "handlers.py").write_text(
                "def handle_alpha():\n    return 1\n\n"
                "def handle_beta():\n    return 2\n",
                encoding="utf-8",
            )
            (proj / "app.py").write_text(
                "from handlers import handle_beta\n\n"
                "def run1():\n    return handle_beta()\n\n"
                "def run2():\n    return handle_beta()\n",
                encoding="utf-8",
            )
            data = load_graph_data(project_root=proj)
            res = query_search(data, "sym:handle_")
            labels = [m["label"] for m in res["matches"]]
            self.assertEqual(labels, ["handle_beta", "handle_alpha"])
            self.assertGreater(res["matches"][0]["fan_in"], res["matches"][1]["fan_in"])
            txt = format_query_result(res)
            self.assertIn("[fan_in=2]", txt)

    def test_g2_g4_review_context_decorators_jsdoc_and_parent_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            (proj / "svc.py").write_text(
                "def unrelated_above():\n"
                "    x = 1\n"
                "    return x\n\n"
                "def dec(fn):\n"
                "    return fn\n\n"
                "class PaymentService:\n"
                "    def __init__(self, timeout=5):\n"
                "        self._timeout = timeout\n"
                "        self._retries = 3\n\n"
                "    def filler_one(self):\n"
                "        return 1\n\n"
                "    def filler_two(self):\n"
                "        return 2\n\n"
                "    @dec\n"
                "    @dec\n"
                "    @dec\n"
                "    @dec\n"
                "    @dec\n"
                "    @dec\n"
                "    def charge(self, amount):\n"
                "        return amount\n",
                encoding="utf-8",
            )
            (proj / "util.ts").write_text(
                "export function firstFn() { return 1; }\n\n"
                "/**\n"
                " * Multi-line JSDoc header\n"
                " * for computeTotal.\n"
                " */\n"
                "export function computeTotal(x: number): number {\n"
                "    return x * 2;\n"
                "}\n",
                encoding="utf-8",
            )
            res = query_review_context(proj, ["PaymentService.charge", "computeTotal", "unrelated_above"], context_lines=2)
            charge_item, ts_item, solo_item = res["items"]

            # G2: all 6 decorators included, no unrelated_above leak
            charge_src = "\n".join(charge_item["source"])
            self.assertEqual(charge_src.count("@dec"), 6)
            self.assertNotIn("filler_two", charge_src)

            # G4: parent_contract present for method far from class header, absent for standalone fn
            contract_txt = "\n".join(charge_item["parent_contract"])
            self.assertIn("class PaymentService:", contract_txt)
            self.assertIn("self._timeout = timeout", contract_txt)
            self.assertEqual(solo_item["parent_contract"], [])

            # G2: JSDoc preserved for TS
            ts_src = "\n".join(ts_item["source"])
            self.assertIn("Multi-line JSDoc header", ts_src)
            self.assertNotIn("firstFn", ts_src)

    def test_g5_graph_digest_deterministic_and_sensitive(self):
        import json
        import os

        from mindmap_design.cli import main as cli_main
        from mindmap_design.query import format_query_result, query_overview

        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            f = proj / "a.py"
            f.write_text("def hello():\n    return 1\n", encoding="utf-8")

            out1 = Path(tmp) / "out1"
            out2 = Path(tmp) / "out2"
            with contextlib.redirect_stdout(io.StringIO()):
                cli_main(["build", str(proj), "-o", str(out1), "--no-html"])
            # Touch mtime without changing content, build with --cache
            st = f.stat()
            os.utime(f, ns=(st.st_atime_ns + 1_000_000_000, st.st_mtime_ns + 1_000_000_000))
            with contextlib.redirect_stdout(io.StringIO()):
                cli_main(["build", str(proj), "-o", str(out2), "--no-html", "--cache"])

            d1 = json.loads((out1 / "code_graph.json").read_text(encoding="utf-8"))["graph_digest"]
            d2 = json.loads((out2 / "code_graph.json").read_text(encoding="utf-8"))["graph_digest"]
            self.assertEqual(len(d1), 12)
            self.assertEqual(d1, d2)

            ov = query_overview(load_graph_data(out1 / "code_graph.json", project_root=proj))
            self.assertEqual(ov["graph_digest"], d1)
            self.assertIn(f"[digest: {d1}]", format_query_result(ov))

            # 1-byte change -> different digest
            f.write_text("def hello():\n    return 2\n", encoding="utf-8")
            out3 = Path(tmp) / "out3"
            with contextlib.redirect_stdout(io.StringIO()):
                cli_main(["build", str(proj), "-o", str(out3), "--no-html"])
            d3 = json.loads((out3 / "code_graph.json").read_text(encoding="utf-8"))["graph_digest"]
            self.assertNotEqual(d1, d3)

    def test_b12d2_declared_scope_in_out_hub_and_unknown(self):
        from mindmap_design.query.diff import _evaluate_declared_scope, format_diff_result

        data = {
            "files": {
                "core.py": {
                    "symbols": [
                        {"id": "core.py::target_fn", "name": "target_fn", "kind": "function", "line": 1, "end_line": 3},
                        {"id": "core.py::hub_fn", "name": "hub_fn", "kind": "function", "line": 5, "end_line": 7},
                    ]
                },
                "caller.py": {
                    "symbols": [
                        {"id": "caller.py::direct_caller", "name": "direct_caller", "kind": "function", "line": 1, "end_line": 3},
                        {"id": "caller.py::hub_caller", "name": "hub_caller", "kind": "function", "line": 5, "end_line": 7},
                    ]
                },
                "unrelated.py": {
                    "symbols": [
                        {"id": "unrelated.py::other_fn", "name": "other_fn", "kind": "function", "line": 1, "end_line": 3},
                    ]
                },
            },
            "callers_by_id": {
                "core.py::target_fn": [{"file": "caller.py", "line": 2, "caller": "direct_caller", "confidence": "exact"}],
                "core.py::hub_fn": [
                    {"file": "caller.py", "line": 6, "caller": "hub_caller", "confidence": "exact"},
                    {"file": "x1.py", "line": 1, "caller": "c1", "confidence": "exact"},
                    {"file": "x2.py", "line": 1, "caller": "c2", "confidence": "exact"},
                    {"file": "x3.py", "line": 1, "caller": "c3", "confidence": "exact"},
                    {"file": "x4.py", "line": 1, "caller": "c4", "confidence": "exact"},
                ],
            },
        }
        changed_files = ["core.py", "caller.py", "unrelated.py"]
        changed_syms = [
            {"symbol_id": "core.py::target_fn", "name": "target_fn", "file": "core.py"},
            {"symbol_id": "caller.py::direct_caller", "name": "direct_caller", "file": "caller.py"},
            {"symbol_id": "unrelated.py::other_fn", "name": "other_fn", "file": "unrelated.py"},
        ]

        dc = _evaluate_declared_scope(data, "target_fn, nonexistent_sym", changed_files, changed_syms)
        self.assertEqual(dc["in_scope"], ["core.py::target_fn", "caller.py::direct_caller"])
        self.assertEqual(dc["out_of_scope"], ["unrelated.py::other_fn"])
        self.assertEqual(dc["undeclared_files"], ["unrelated.py"])
        self.assertEqual(dc["unknown_declared"], ["nonexistent_sym"])

        # Hub guard: callers of a hub (>= 5 callers) go to out_of_scope_hub_callers
        hub_dc = _evaluate_declared_scope(
            data,
            "hub_fn",
            ["core.py", "caller.py"],
            [
                {"symbol_id": "core.py::hub_fn", "name": "hub_fn", "file": "core.py"},
                {"symbol_id": "caller.py::hub_caller", "name": "hub_caller", "file": "caller.py"},
            ],
        )
        self.assertEqual(hub_dc["in_scope"], ["core.py::hub_fn"])
        self.assertEqual(hub_dc["out_of_scope_hub_callers"], ["caller.py::hub_caller"])

        txt = format_diff_result({
            "kind": "diff",
            "base": "HEAD",
            "changed_files": changed_files,
            "changed_symbols": [],
            "affected_modules": [],
            "related_tests": [],
            "declared_check": dc,
        })
        self.assertIn("Declared Scope Check:", txt)
        self.assertIn("out_of_scope (1): unrelated.py::other_fn", txt)

    def test_s3_s4_flat_mega_warnings_cap_and_subrepo_detection(self):
        import contextlib
        import io

        from mindmap_design.cli import main as cli_main
        from mindmap_design.modules import flat_mega_warnings

        fake_mods = [
            {"id": "migrations", "title": "Migrations", "dir": "db/migrations", "files": [f"f{i}.py" for i in range(100)]},
            {"id": "icons", "title": "Icons", "dir": "assets/icons", "files": [f"i{i}.py" for i in range(80)]},
            *[
                {"id": f"m{k}", "title": f"Mod{k}", "dir": f"mod{k}", "files": [f"a{i}.py" for i in range(45 + k)]}
                for k in range(7)
            ],
        ]
        warns = flat_mega_warnings(fake_mods, max_files=40)
        self.assertEqual(len(warns), 6)  # 5 capped + 1 summary line
        self.assertFalse(any("Migrations" in w or "Icons" in w for w in warns))
        self.assertIn("(+2 more flat modules > 40 files)", warns[-1])

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "workspace"
            for name in ("repo_a", "repo_b"):
                (root / name / ".git").mkdir(parents=True)
                (root / name / "app.py").write_text("def x():\n    return 1\n", encoding="utf-8")
            out_dir = Path(tmp) / "out"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli_main(["build", str(root), "-o", str(out_dir), "--no-html"])
            self.assertEqual(rc, 0)
            self.assertIn("Detected 2 sub-repositories under workspace", buf.getvalue())

    def test_d7_diff_tracks_deleted_untracked_and_non_graph_files(self):
        import subprocess

        from mindmap_design.query import format_diff_result, query_diff

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            (repo / ".github" / "workflows").mkdir(parents=True)
            (repo / "core.py").write_text("def target_fn():\n    return 1\n", encoding="utf-8")
            (repo / "old_mod.py").write_text("def legacy():\n    return 0\n", encoding="utf-8")
            (repo / ".github" / "workflows" / "ci.yml").write_text("name: CI\n", encoding="utf-8")

            subprocess.run(["git", "init"], cwd=str(repo), check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(repo), check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=str(repo), check=True, capture_output=True)
            subprocess.run(["git", "add", "."], cwd=str(repo), check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=str(repo), check=True, capture_output=True)

            data = load_graph_data(project_root=repo)

            # Edit declared symbol + delete old_mod.py + edit workflow YAML + create untracked file
            (repo / "core.py").write_text("def target_fn():\n    return 2\n", encoding="utf-8")
            (repo / "old_mod.py").unlink()
            (repo / ".github" / "workflows" / "ci.yml").write_text("name: CI\non: push\n", encoding="utf-8")
            (repo / "new_helper.py").write_text("def added():\n    return 3\n", encoding="utf-8")

            res = query_diff(data, repo, base="HEAD", declared="target_fn")
            self.assertEqual(res["deleted_files"], ["old_mod.py"])
            ng_map = {x["file"]: x["status"] for x in res["non_graph_files"]}
            self.assertEqual(ng_map[".github/workflows/ci.yml"], "modified")
            self.assertEqual(ng_map["new_helper.py"], "untracked")

            dc = res["declared_check"]
            self.assertEqual(dc["in_scope"], ["core.py::target_fn"])
            self.assertIn("old_mod.py", dc["undeclared_files"])
            undec_ng = {x["file"]: x["status"] for x in dc["undeclared_non_graph_files"]}
            self.assertEqual(undec_ng, {".github/workflows/ci.yml": "modified", "new_helper.py": "untracked"})

            txt = format_diff_result(res)
            self.assertIn("Deleted graph files (1): old_mod.py", txt)
            self.assertIn("Non-graph files (2):", txt)
            self.assertIn("undeclared_non_graph_files (2):", txt)

            # Declaring the workflow YAML removes it from undeclared_non_graph_files and unknown_declared
            res2 = query_diff(data, repo, base="HEAD", declared="target_fn, .github/workflows/ci.yml")
            dc2 = res2["declared_check"]
            self.assertEqual(dc2["unknown_declared"], [])
            self.assertEqual([x["file"] for x in dc2["undeclared_non_graph_files"]], ["new_helper.py"])


if __name__ == "__main__":
    unittest.main()
