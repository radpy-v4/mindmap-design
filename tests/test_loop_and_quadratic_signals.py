"""Tests for ONE_ITERATION_LOOP and QUADRATIC_LOOP_RISK static signals and cross-file loop propagation."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design.cli import build_project  # noqa: E402
from mindmap_design.complexity import is_amortized_two_pointer_while  # noqa: E402
from mindmap_design.config import load_config  # noqa: E402
from mindmap_design.docs import compute_audit_coverage, format_findings, query_findings  # noqa: E402
from mindmap_design.flow import analyze_project, analyze_python_source  # noqa: E402
from mindmap_design.mcp_server import handle as handle_request  # noqa: E402
from mindmap_design.query.review import format_review_context, query_review_context  # noqa: E402
from mindmap_design.render import render_flow_html  # noqa: E402


def _fn_findings(src: str, fn_name: str | None = None) -> list[dict]:
    res = analyze_python_source(src, func_name=fn_name)
    return [f for fn in res["functions"] for f in fn["findings"]]


def _codes(src: str, fn_name: str | None = None) -> set[str]:
    return {f["code"] for f in _fn_findings(src, fn_name=fn_name)}


class OneIterationLoopTests(unittest.TestCase):
    def test_detects_misindented_unconditional_return_and_branch_exits(self) -> None:
        misindented_return = (
            "def sum_prices(items):\n"
            "    total = 0\n"
            "    for item in items:\n"
            "        total += item\n"
            "        return total\n"
            "    return total\n"
        )
        both_branches_exit = (
            "def check_all(items):\n"
            "    for item in items:\n"
            "        if item > 0:\n"
            "            return True\n"
            "        else:\n"
            "            break\n"
            "    return False\n"
        )
        while_immediate_exit = (
            "def retry_once(fn):\n"
            "    tries = 0\n"
            "    while tries < 3:\n"
            "        tries += 1\n"
            "        return fn()\n"
        )

        findings = [f for f in _fn_findings(misindented_return) if f["code"] == "ONE_ITERATION_LOOP"]
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["category"], "bug_risk")
        self.assertEqual(findings[0]["line"], 3)
        self.assertIn("ONE_ITERATION_LOOP", _codes(both_branches_exit))
        self.assertIn("ONE_ITERATION_LOOP", _codes(while_immediate_exit))

    def test_ignores_continue_back_edges_generators_and_idiomatic_first_item_peek(self) -> None:
        with_continue = (
            "def find_valid(items):\n"
            "    for item in items:\n"
            "        if not item:\n"
            "            continue\n"
            "        return item\n"
            "    return None\n"
        )
        generator_loop = (
            "def first_gen(items):\n"
            "    for item in items:\n"
            "        yield item\n"
            "        return\n"
        )
        first_item_idiom = (
            "def first_pair(mapping):\n"
            "    for k, v in mapping.items():\n"
            "        return k, v\n"
            "    return None\n"
        )
        conditional_return = (
            "def search(items, target):\n"
            "    for item in items:\n"
            "        if item == target:\n"
            "            return item\n"
            "    return None\n"
        )

        self.assertNotIn("ONE_ITERATION_LOOP", _codes(with_continue))
        self.assertNotIn("ONE_ITERATION_LOOP", _codes(generator_loop))
        self.assertNotIn("ONE_ITERATION_LOOP", _codes(first_item_idiom))
        self.assertNotIn("ONE_ITERATION_LOOP", _codes(conditional_return))


class QuadraticLoopRiskTests(unittest.TestCase):
    def test_detects_growing_list_membership_pop_zero_linear_methods_and_sort(self) -> None:
        growing_membership = (
            "def dedup(items):\n"
            "    seen = []\n"
            "    for x in items:\n"
            "        if x not in seen:\n"
            "            seen.append(x)\n"
            "    return seen\n"
        )
        bfs_pop_zero = (
            "def walk(start, graph):\n"
            "    queue: list[str] = [start]\n"
            "    out = []\n"
            "    while queue:\n"
            "        cur = queue.pop(0)\n"
            "        out.append(cur)\n"
            "    return out\n"
        )
        loop_remove_and_sort = (
            "def prune(raw, drop):\n"
            "    buf = list(raw)\n"
            "    for d in drop:\n"
            "        buf.remove(d)\n"
            "        buf.sort()\n"
            "    return buf\n"
        )

        f_mem = [f for f in _fn_findings(growing_membership) if f["code"] == "QUADRATIC_LOOP_RISK"]
        self.assertEqual(len(f_mem), 1)
        self.assertEqual(f_mem[0]["category"], "maintainability")
        self.assertEqual(f_mem[0]["trap_kind"], "list_membership")
        self.assertIn("set", f_mem[0]["hint"])

        f_pop = [f for f in _fn_findings(bfs_pop_zero) if f["code"] == "QUADRATIC_LOOP_RISK"]
        self.assertEqual(len(f_pop), 1)
        self.assertEqual(f_pop[0]["trap_kind"], "front_pop_insert")
        self.assertIn("deque", f_pop[0]["hint"])

        f_rem = [f for f in _fn_findings(loop_remove_and_sort) if f["code"] == "QUADRATIC_LOOP_RISK"]
        self.assertEqual({f["trap_kind"] for f in f_rem}, {"list_linear_method", "loop_sort"})

    def test_zero_false_positives_on_sets_dicts_deques_const_literals_and_two_pointers(self) -> None:
        safe_code = (
            "from collections import deque\n\n"
            "def clean_patterns(items, mapping: dict[int, str]):\n"
            "    seen = set()\n"
            "    allowed = ['en', 'tr', 'de']\n"
            "    q = deque(items)\n"
            "    while q:\n"
            "        cur = q.popleft()\n"
            "        if cur in allowed or cur in seen:\n"
            "            continue\n"
            "        mapping.pop(0, None)\n"
            "        seen.add(cur)\n"
            "    return seen\n\n"
            "def two_pointer_window(nums: list[int], limit: int) -> int:\n"
            "    j = 0\n"
            "    best = 0\n"
            "    for i in range(len(nums)):\n"
            "        while j < len(nums) and nums[j] - nums[i] <= limit:\n"
            "            j += 1\n"
            "        best = max(best, j - i)\n"
            "    return best\n\n"
            "def element_wise_call(groups: list[list[int]]) -> int:\n"
            "    total = 0\n"
            "    for grp in groups:\n"
            "        total += sum_group(grp)\n"
            "    return total\n\n"
            "def sum_group(values):\n"
            "    s = 0\n"
            "    for v in values:\n"
            "        s += v\n"
            "    return s\n"
        )
        self.assertNotIn("QUADRATIC_LOOP_RISK", _codes(safe_code))

    def test_amortized_two_pointer_helper_distinguishes_reset_vs_monotonic_pointer(self) -> None:
        import ast

        amortized_tree = ast.parse(
            "def f(a):\n"
            "    j = 0\n"
            "    for i in range(len(a)):\n"
            "        while j < len(a):\n"
            "            j += 1\n"
        )
        reset_tree = ast.parse(
            "def g(a):\n"
            "    for i in range(len(a)):\n"
            "        j = 0\n"
            "        while j < len(a):\n"
            "            j += 1\n"
        )
        for_a = amortized_tree.body[0].body[1]
        while_a = for_a.body[0]
        self.assertTrue(is_amortized_two_pointer_while(for_a.body, while_a))

        for_r = reset_tree.body[0].body[0]
        while_r = for_r.body[1]
        self.assertFalse(is_amortized_two_pointer_while(for_r.body, while_r))


class CrossFileAndEndToEndIntegrationTests(unittest.TestCase):
    def test_cross_file_quadratic_propagation_audit_coverage_mcp_and_review_context(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            (proj / "catalog.py").write_text(
                "def find_user(uid, users):\n"
                "    for user in users:\n"
                "        if user.get('id') == uid:\n"
                "            return user\n"
                "    return None\n",
                encoding="utf-8",
            )
            (proj / "orders.py").write_text(
                "from catalog import find_user\n\n"
                "def attach_buyers(orders, raw_users):\n"
                "    users = list(raw_users)\n"
                "    enriched = []\n"
                "    for order in orders:\n"
                "        buyer = find_user(order['uid'], users)\n"
                "        enriched.append((order, buyer))\n"
                "    return enriched\n\n"
                "def broken_total(orders):\n"
                "    total = 0\n"
                "    for order in orders:\n"
                "        total += order['amount']\n"
                "        return total\n"
                "    return total\n",
                encoding="utf-8",
            )
            out_dir = proj / "mindmap-out"
            cfg = load_config(proj)
            res = build_project(proj, cfg, out_dir, docs=True, use_cache=False)
            self.assertFalse(res.failed, res.error)

            # 1. Cross-file QUADRATIC_LOOP_RISK and ONE_ITERATION_LOOP in static_findings.json (v2)
            q_quad = query_findings(proj, out_dir, flag="QUADRATIC_LOOP_RISK")
            self.assertEqual(q_quad["matched"], 1)
            qf = q_quad["findings"][0]
            self.assertEqual(qf["trap_kind"], "cross_fn_linear_call")
            self.assertEqual(qf["callee"], "catalog.py::find_user")
            self.assertIn("[trap=cross_fn_linear_call]", format_findings(q_quad))

            q_one = query_findings(proj, out_dir, flag="ONE_ITERATION_LOOP")
            self.assertEqual(q_one["matched"], 1)
            self.assertEqual(q_one["findings"][0]["function"], "broken_total")

            # 2. Audit coverage: ONE_ITERATION_LOOP counts as bug_risk (1), QUADRATIC_LOOP_RISK does NOT inflate bug_risk_total
            all_payload = json.loads((out_dir / "static_findings.json").read_text(encoding="utf-8"))
            self.assertEqual(all_payload["version"], 2)
            cov = compute_audit_coverage(all_payload["findings"])
            self.assertEqual(cov["bug_risk_total"], 1)
            self.assertEqual(cov["maintainability_total"], 1)

            # 3. Review context delivers ready-to-use trap + hint to AI agent with zero extra commands
            rev_ctx = query_review_context(proj, ["attach_buyers"], output=out_dir, lang="tr")
            rev_txt = format_review_context(rev_ctx)
            self.assertIn("QUADRATIC_LOOP_RISK", rev_txt)
            self.assertIn("trap=cross_fn_linear_call", rev_txt)
            self.assertIn("hint=Precompute or index 'catalog.py::find_user' outside the loop.", rev_txt)

            # 4. MCP mindmap_findings accepts both new flags
            mcp_resp = handle_request(
                {
                    "jsonrpc": "2.0",
                    "id": 7,
                    "method": "tools/call",
                    "params": {
                        "name": "mindmap_findings",
                        "arguments": {
                            "project": str(proj),
                            "output": str(out_dir),
                            "flag": "QUADRATIC_LOOP_RISK",
                        },
                    },
                },
                workspace_root=proj,
            )
            self.assertFalse(mcp_resp["result"].get("isError"), mcp_resp)
            self.assertEqual(mcp_resp["result"]["structuredContent"]["matched"], 1)

            # 5. Flow HTML embeds plain-language EN/TR impact strings without CDN links
            hotspots, _ = analyze_project(proj, ["catalog.py", "orders.py"], lang="tr", graph_data=json.loads((out_dir / "code_graph.json").read_text(encoding="utf-8")))
            html_tr, _ = render_flow_html(hotspots)
            self.assertIn("Bu döngü daha ilk öğede işlemden çıkıyor", html_tr)
            self.assertIn("veri arttığında sistemi ciddi yavaşlatabilir", html_tr)
            self.assertNotIn("https://cdn.", html_tr)


if __name__ == "__main__":
    unittest.main()
