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


if __name__ == "__main__":
    unittest.main()
