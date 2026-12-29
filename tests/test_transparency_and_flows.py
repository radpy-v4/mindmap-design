"""Tests for transparency coverage ledger, AST swallowed-exception triage, side-effect shadows,
pragmatic CC x Depth x LOC refactor matrix, and current execution-flow scenarios.
"""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mindmap_design.cli import _load_fresh_cached_findings  # noqa: E402
from mindmap_design.cli import main as cli_main  # noqa: E402
from mindmap_design.diagnostics import load_audit_findings  # noqa: E402
from mindmap_design.docs import compute_audit_coverage, query_findings, write_review_report  # noqa: E402
from mindmap_design.flow import (  # noqa: E402
    analyze_project,
    analyze_python_source,
    build_refactor_summary,
    classify_refactor_tier,
)
from mindmap_design.mcp_server import TOOLS  # noqa: E402
from mindmap_design.mcp_server import handle as mcp_handle  # noqa: E402
from mindmap_design.query import format_diff_result, load_graph_data, query_diff  # noqa: E402
from mindmap_design.remediation import build_remediation_plan  # noqa: E402
from tests.test_mcp_server import _assert_matches_schema  # noqa: E402


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=str(cwd), check=True, capture_output=True, text=True)


def _run_cli(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = cli_main(list(argv))
    return rc, out.getvalue(), err.getvalue()


class SwallowedTriageAndRefactorTierTests(unittest.TestCase):
    def test_swallowed_exception_ast_risk_tiers_and_human_impact(self) -> None:
        src = (
            "def risky_sync(repo, item):\n"
            "    try:\n"
            "        repo.save(item)\n"
            "        self_state = 1\n"
            "    except Exception:\n"
            "        pass\n\n"
            "def benign_cleanup(handle):\n"
            "    try:\n"
            "        handle.close()\n"
            "    except OSError:\n"
            "        pass\n"
        )
        res_tr = analyze_python_source(src, filename="sync.py", lang="tr")
        by_name = {fn["name"]: fn for fn in res_tr["functions"]}

        f_high = by_name["risky_sync"]["findings"][0]
        self.assertEqual(f_high["code"], "SWALLOWED_EXCEPTION")
        self.assertEqual(f_high["risk_tier"], "high")
        self.assertIn("save", f_high["wrapped_calls"])
        self.assertEqual(f_high["try_line"], 2)
        self.assertEqual(f_high["try_end_line"], 4)
        self.assertIn("sistem durmaz", f_high["human_impact"])

        f_low = by_name["benign_cleanup"]["findings"][0]
        self.assertEqual(f_low["code"], "SWALLOWED_EXCEPTION")
        self.assertEqual(f_low["risk_tier"], "low")
        self.assertIn("close", f_low["wrapped_calls"])

    def test_nested_try_absorbs_inner_high_impact_calls_unless_reraised(self) -> None:
        src = (
            "def outer_narrow_with_handled_inner(raw_x, db, logger):\n"
            "    try:\n"
            "        n = int(raw_x)\n"
            "        try:\n"
            "            db.commit()\n"
            "        except Exception as exc:\n"
            "            logger.error(exc)\n"
            "    except ValueError:\n"
            "        pass\n\n"
            "def outer_broad_with_reraising_inner(db):\n"
            "    try:\n"
            "        try:\n"
            "            db.commit()\n"
            "        except Exception:\n"
            "            db.rollback()\n"
            "            raise\n"
            "    except Exception:\n"
            "        pass\n"
        )
        res = analyze_python_source(src, filename="nested.py")
        by_name = {fn["name"]: fn for fn in res["functions"]}

        f_narrow = by_name["outer_narrow_with_handled_inner"]["findings"][0]
        self.assertEqual(f_narrow["code"], "SWALLOWED_EXCEPTION")
        self.assertNotIn("commit", f_narrow["wrapped_calls"])
        self.assertNotIn("db.commit", f_narrow["wrapped_calls"])
        self.assertNotEqual(f_narrow["risk_tier"], "high")

        f_reraise = by_name["outer_broad_with_reraising_inner"]["findings"][0]
        self.assertEqual(f_reraise["code"], "SWALLOWED_EXCEPTION")
        self.assertIn("commit", f_reraise["wrapped_calls"])
        self.assertEqual(f_reraise["risk_tier"], "high")

    def test_pragmatic_refactor_tiers_separate_flat_200_loc_from_deep_monoliths(self) -> None:
        # 220 LOC flat function with CC >= 10 (depth <= 3) -> excluded from active refactor queue ('flat_long')
        self.assertEqual(classify_refactor_tier(loc=220, complexity=14, max_depth=2), "flat_long")
        # 220 LOC pure data/config function with low CC (<10) and low depth (<4) -> '' (parity with static_findings)
        self.assertEqual(classify_refactor_tier(loc=220, complexity=2, max_depth=1), "")
        # 480 LOC deeply nested function -> active structural refactor target ('monolith')
        self.assertEqual(classify_refactor_tier(loc=480, complexity=26, max_depth=6), "monolith")
        # 90 LOC complex function -> guard-clause / unit-test candidate ('dense')
        self.assertEqual(classify_refactor_tier(loc=90, complexity=12, max_depth=4), "dense")
        # Normal short simple function -> ''
        self.assertEqual(classify_refactor_tier(loc=25, complexity=3, max_depth=1), "")

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            flat_body = "\n".join(f"    if x == {i}:\n        total += {i}" for i in range(100))
            deep_prefix = (
                "    if a:\n"
                "        if b:\n"
                "            if c:\n"
                "                if d:\n"
                "                    if e:\n"
            )
            deep_filler = "\n".join(f"                        total += {i}" for i in range(360))
            deep_branches = "\n".join(f"    if total == {i}:\n        total += 1" for i in range(14))
            code = (
                f"def flat_form_handler(x):\n    total = 0\n{flat_body}\n    return total\n\n"
                f"def deep_shift_monolith(a, b, c, d, e):\n    total = 0\n{deep_prefix}{deep_filler}\n{deep_branches}\n    return total\n"
            )
            (proj / "shifts.py").write_text(code, encoding="utf-8")

            hot, findings = analyze_project(proj, ["shifts.py"], lang="tr")
            # deep_shift_monolith triggers BOTH HIGH_COMPLEXITY and DEEP_NESTING in findings,
            # but refactor_candidates must deduplicate it to 1 function entry!
            maint_for_mono = [f for f in findings if f["function"] == "deep_shift_monolith"]
            self.assertEqual(len(maint_for_mono), 2)
            cands = {c["name"]: c for c in hot["refactor_candidates"]}
            self.assertEqual(len(cands), 2)
            self.assertEqual(cands["deep_shift_monolith"]["tier"], "monolith")
            self.assertGreaterEqual(cands["deep_shift_monolith"]["loc"], 350)
            self.assertEqual(cands["flat_form_handler"]["tier"], "flat_long")

            summary = build_refactor_summary(hot["refactor_candidates"])
            self.assertEqual(summary["counts"]["monolith"], 1)
            self.assertEqual(summary["counts"]["flat_long"], 1)


class CoveragePaginationAndFlowScenariosTests(unittest.TestCase):
    def test_partial_coverage_ledger_pagination_and_current_flow_scenarios(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "app"
            out_dir = proj / "mindmap-out"
            (proj / "api").mkdir(parents=True)
            (proj / "services").mkdir(parents=True)
            (proj / "repo").mkdir(parents=True)

            (proj / "schema.sql").write_text("CREATE TABLE shifts (id INT PRIMARY KEY, staff_id INT);\n", encoding="utf-8")
            (proj / "repo" / "store.py").write_text(
                "def save_shift(conn, staff_id):\n"
                "    \"\"\"Persist assigned shift row.\"\"\"\n"
                "    conn.execute('INSERT INTO shifts (staff_id) VALUES (?)', (staff_id,))\n"
                "    return True\n",
                encoding="utf-8",
            )
            (proj / "services" / "assign.py").write_text(
                "from repo.store import save_shift\n\n"
                "def assign_shift(conn, staff_id):\n"
                "    \"\"\"Check rules, persist shift, and send SMS.\"\"\"\n"
                "    try:\n"
                "        save_shift(conn, staff_id)\n"
                "    except Exception:\n"
                "        pass\n"
                "    try:\n"
                "        conn.cleanup()\n"
                "    except KeyError:\n"
                "        pass\n"
                "    return staff_id\n",
                encoding="utf-8",
            )
            (proj / "api" / "routes.py").write_text(
                "from services.assign import assign_shift\n\n"
                "@app.post('/shifts/assign')\n"
                "def create_shift_endpoint(conn, staff_id):\n"
                "    try:\n"
                "        return assign_shift(conn, staff_id)\n"
                "    except Exception:\n"
                "        pass\n",
                encoding="utf-8",
            )

            # Review ONLY 1 of the 3 SWALLOWED_EXCEPTION candidates
            reviews_path = proj / "reviews.json"
            reviews_path.write_text(
                json.dumps([
                    {
                        "code": "SH-01",
                        "file": "services/assign.py",
                        "target": "assign_shift",
                        "line": 7,
                        "flag": "SWALLOWED_EXCEPTION",
                        "verdict": "bug",
                        "title": "DB kaydı başarısız olsa da hata yutulup devam ediyor",
                        "before": "    except Exception:\n        pass",
                    },
                    {
                        "code": "SH-02",
                        "file": "repo/store.py",
                        "target": "save_shift",
                        "line": 3,
                        "verdict": "risk",
                        "title": "Transaction doğrulaması eksik",
                        "before": "    conn.execute('INSERT INTO shifts (staff_id) VALUES (?)', (staff_id,))",
                    },
                ]),
                encoding="utf-8",
            )

            report_path = out_dir / "audit_report.md"
            rc, _, err = _run_cli(
                "build", str(proj), "-o", str(out_dir), "--lang", "tr",
                "--reviews", str(reviews_path), "--strict-reviews",
                "--report", str(report_path), "--plan",
            )
            self.assertEqual(rc, 0, err)

            # 1. Audit report includes partial coverage ledger + side-effect shadow on SH-02!
            rep_md = report_path.read_text(encoding="utf-8")
            self.assertIn("Denetim Şeffaflığı ve Karanlık Alan Muhasebesi", rep_md)
            self.assertIn("Kısmi Denetim", rep_md)
            self.assertIn("henüz AI tarafından açılıp açıklanmadı", rep_md)
            # SH-02 fixes save_shift, which is wrapped inside assign_shift's swallowed try block!
            self.assertIn("Güncelleme Sonrası Yan Etki Gölgeleri", rep_md)
            self.assertIn("assign_shift", rep_md)

            # 2. Paginated MCP mindmap_findings with offset, swallow_risk, and schema compliance
            findings_tool = next(t for t in TOOLS if t["name"] == "mindmap_findings")
            p1 = mcp_handle(
                {
                    "jsonrpc": "2.0",
                    "id": 10,
                    "method": "tools/call",
                    "params": {
                        "name": "mindmap_findings",
                        "arguments": {
                            "project": str(proj),
                            "flag": "SWALLOWED_EXCEPTION",
                            "unreviewed_only": True,
                            "reviews": "reviews.json",
                            "offset": 0,
                            "limit": 1,
                            "lang": "tr",
                        },
                    },
                },
                workspace_root=tmp,
            )
            self.assertFalse(p1["result"]["isError"], p1)
            sc1 = p1["result"]["structuredContent"]
            _assert_matches_schema(self, sc1, findings_tool["outputSchema"])
            self.assertEqual(sc1["matched"], 2)
            self.assertEqual(sc1["shown"], 1)
            self.assertEqual(sc1["next_offset"], 1)
            self.assertEqual(sc1["coverage"]["explained"], 1)
            self.assertEqual(sc1["coverage"]["unexplained"], 3)

            p2 = query_findings(
                proj, out_dir, flag="SWALLOWED_EXCEPTION", unreviewed_only=True,
                reviews_path=reviews_path, offset=1, limit=5,
            )
            self.assertEqual(p2["shown"], 1)
            self.assertNotIn("next_offset", p2)

            # High-risk filter isolates broad try+call swallowed exceptions
            high_only = query_findings(proj, out_dir, flag="SWALLOWED_EXCEPTION", swallow_risk="high")
            self.assertEqual(high_only["matched"], 2)

            # 3. Architecture HTML contains Current Execution Flow scenario tracing route -> service -> repo/shifts
            # AND assign_shift still surfaces its 1 remaining unexplained flag even though SH-01 was reviewed!
            arch_html = (out_dir / "architecture.html").read_text(encoding="utf-8")
            self.assertIn("scenario_exec_1", arch_html)
            self.assertIn("Mevcut Akış:", arch_html)
            self.assertIn("shifts", arch_html)
            self.assertIn("henüz açıklanmamış 1 statik aday", arch_html)

            # 4. Unified Studio & Flow HTML include coverage transparency pill and localized CCxDepth matrix UI
            uni_html = (out_dir / "index.html").read_text(encoding="utf-8")
            self.assertIn("studioCoveragePill", uni_html)
            self.assertIn("matrixModal", uni_html)
            self.assertIn("btnRefactorMatrix", uni_html)
            self.assertIn("Satır ({n}+ monolit)", uni_html)

            # 5. Headless --no-html --report and standalone 'mindmap report' reuse fresh static_findings.json without AST re-parse
            headless_rep = out_dir / "headless_report.md"
            standalone_rep = out_dir / "standalone_report.md"
            with mock.patch("mindmap_design.flow.analyze_python_source", side_effect=AssertionError("must reuse fresh cache")):
                rc_hl, _, err_hl = _run_cli(
                    "build", str(proj), "-o", str(out_dir), "--lang", "tr", "--no-html",
                    "--reviews", str(reviews_path), "--strict-reviews",
                    "--report", str(headless_rep), "--plan",
                )
                self.assertEqual(rc_hl, 0, err_hl)
                rc_rep, _, err_rep = _run_cli(
                    "report", str(reviews_path), "-o", str(standalone_rep),
                    "-p", str(proj), "--lang", "tr", "--plan",
                )
                self.assertEqual(rc_rep, 0, err_rep)
            for rpath in (headless_rep, standalone_rep):
                txt = rpath.read_text(encoding="utf-8")
                self.assertIn("Denetim Şeffaflığı ve Karanlık Alan Muhasebesi", txt)
                self.assertIn("Güncelleme Sonrası Yan Etki Gölgeleri", txt)


class DiffSideEffectShadowTests(unittest.TestCase):
    def test_diff_flags_upstream_swallowed_exception_and_stale_ok_review(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "repo"
            (proj / "core").mkdir(parents=True)
            (proj / "service").mkdir(parents=True)
            (proj / "core" / "validator.py").write_text(
                "def verify_quota(amount):\n"
                "    return amount > 0\n",
                encoding="utf-8",
            )
            (proj / "service" / "runner.py").write_text(
                "from core.validator import verify_quota\n\n"
                "def execute_batch(amount):\n"
                "    try:\n"
                "        verify_quota(amount)\n"
                "    except Exception:\n"
                "        pass\n"
                "    return 'sent'\n",
                encoding="utf-8",
            )
            (proj / "reviews.json").write_text(
                json.dumps([
                    {
                        "code": "OK-07",
                        "file": "service/runner.py",
                        "target": "execute_batch",
                        "line": 6,
                        "flag": "SWALLOWED_EXCEPTION",
                        "verdict": "ok",
                        "title": "Previously harmless boolean helper",
                    }
                ]),
                encoding="utf-8",
            )

            _git(proj, "init")
            _git(proj, "config", "user.email", "test@example.com")
            _git(proj, "config", "user.name", "Tester")
            _git(proj, "add", ".")
            _git(proj, "commit", "-m", "initial")

            # Now update verify_quota to raise ValueError on invalid quota!
            (proj / "core" / "validator.py").write_text(
                "def verify_quota(amount):\n"
                "    if amount <= 0:\n"
                "        raise ValueError('quota exceeded')\n"
                "    return True\n",
                encoding="utf-8",
            )

            data = load_graph_data(project_root=proj)
            res = query_diff(data, proj, base="HEAD")
            self.assertEqual(len(res["side_effect_warnings"]), 1)
            w = res["side_effect_warnings"][0]
            self.assertEqual(w["changed_name"], "verify_quota")
            self.assertEqual(w["caller_function"], "execute_batch")
            self.assertEqual(w["flag"], "SWALLOWED_EXCEPTION")
            self.assertTrue(w["direct_try_wrap"])
            self.assertTrue(w["stale_ok"])
            self.assertEqual(w["review_code"], "OK-07")

            tr_txt = format_diff_result(res, lang="tr")
            self.assertIn("Yan Etki Gölgesi", tr_txt)
            self.assertIn("BAYAT OK: OK-07", tr_txt)

            diff_tool = next(t for t in TOOLS if t["name"] == "mindmap_diff")
            mcp_res = mcp_handle(
                {
                    "jsonrpc": "2.0",
                    "id": 99,
                    "method": "tools/call",
                    "params": {"name": "mindmap_diff", "arguments": {"project": str(proj), "lang": "tr"}},
                },
                workspace_root=tmp,
            )
            self.assertFalse(mcp_res["result"]["isError"], mcp_res)
            _assert_matches_schema(self, mcp_res["result"]["structuredContent"], diff_tool["outputSchema"])

    def test_method_caller_isolation_multi_flag_ok_pinning_and_coverage_scale(self) -> None:
        # 1. Method caller isolation: IdleWidget.run (0 callers) must not inherit JobWorker.run's callers
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "iso"
            proj.mkdir()
            (proj / "worker.py").write_text(
                "class JobWorker:\n"
                "    def run(self):\n"
                "        return 1\n\n"
                "def trigger():\n"
                "    w = JobWorker()\n"
                "    return w.run()\n",
                encoding="utf-8",
            )
            (proj / "widget.py").write_text(
                "class IdleWidget:\n"
                "    def run(self):\n"
                "        try:\n"
                "            self.state = 1\n"
                "        except Exception:\n"
                "            pass\n",
                encoding="utf-8",
            )
            gdata = load_graph_data(project_root=proj)
            hot, _ = analyze_project(proj, ["worker.py", "widget.py"], graph_data=gdata)
            idle_fn = next(f for f in hot["functions"] if f.get("file") == "widget.py" and f["name"] == "IdleWidget.run")
            self.assertEqual(idle_fn["symbol_fan_in"], 0)
            self.assertEqual(idle_fn["callers_sample"], [])

        # 2. Multi-flag ok pinning: L5 ok review must NOT mark L11 swallowed handler as stale_ok
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            repo = Path(tmp) / "pin"
            repo.mkdir()
            (repo / "core.py").write_text("def save_item(x):\n    return x\n", encoding="utf-8")
            (repo / "caller.py").write_text(
                "from core import save_item\n\n"
                "def process(x):\n"
                "    try:\n"
                "        int(x)\n"
                "    except ValueError:\n"
                "        pass\n"
                "    try:\n"
                "        save_item(x)\n"
                "    except Exception:\n"
                "        pass\n",
                encoding="utf-8",
            )
            (repo / "reviews.json").write_text(
                json.dumps([{
                    "code": "OK-CONV",
                    "file": "caller.py",
                    "target": "process",
                    "line": 6,
                    "flag": "SWALLOWED_EXCEPTION",
                    "verdict": "ok",
                    "title": "int probe",
                }]),
                encoding="utf-8",
            )
            _git(repo, "init")
            _git(repo, "config", "user.email", "t@example.com")
            _git(repo, "config", "user.name", "T")
            _git(repo, "add", ".")
            _git(repo, "commit", "-m", "init")
            (repo / "core.py").write_text("def save_item(x):\n    raise RuntimeError('fail')\n", encoding="utf-8")

            res = query_diff(load_graph_data(project_root=repo), repo, base="HEAD")
            self.assertEqual(len(res["side_effect_warnings"]), 1)
            w = res["side_effect_warnings"][0]
            self.assertEqual(w["finding_line"], 10)
            self.assertFalse(w["stale_ok"])
            self.assertEqual(w["review_code"], "")

        # 3. O(F + R) scale check: 2,500 findings x 600 reviews completes well under 0.5s
        synthetic_findings = [
            {
                "code": "SWALLOWED_EXCEPTION",
                "severity": "warn",
                "file": f"pkg/mod_{i % 250}.py",
                "function": f"fn_{i % 10}",
                "line": 10 + (i % 5) * 8,
                "fn_line": 1,
                "fn_end": 80,
                "risk_tier": "high" if i % 3 == 0 else "low",
            }
            for i in range(2500)
        ]
        synthetic_reviews = [
            {
                "code": f"R-{j}",
                "file": f"pkg/mod_{j % 250}.py",
                "target": f"fn_{j % 10}",
                "line": 10,
                "flag": "SWALLOWED_EXCEPTION",
                "verdict": "ok" if j % 2 == 0 else "risk",
            }
            for j in range(600)
        ]
        t0 = time.perf_counter()
        cov = compute_audit_coverage(synthetic_findings, synthetic_reviews)
        elapsed = time.perf_counter() - t0
        self.assertEqual(cov["bug_risk_total"], 2500)
        self.assertGreater(cov["explained"], 0)
        self.assertGreater(cov["unexplained"], 0)
        self.assertLess(elapsed, 0.5, f"compute_audit_coverage bottleneck regression: {elapsed:.3f}s")

    def test_ponytail_review_regressions_1_through_6(self) -> None:
        # Findings #1 & #2: unprotected same-name call outside try + uncalled method isolation + Class.method caller
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            repo = Path(tmp) / "rev_repo"
            repo.mkdir()
            (repo / "order_repo.py").write_text(
                "class OrderRepo:\n"
                "    def save(self, x):\n"
                "        return x\n"
                "    def persist(self, x):\n"
                "        return x\n\n"
                "class IdleService:\n"
                "    def save(self, x):\n"
                "        return x\n",
                encoding="utf-8",
            )
            (repo / "caller.py").write_text(
                "from order_repo import OrderRepo\n\n"
                "def sync_orders(cache, x):\n"
                "    try:\n"
                "        cache.save(x)\n"
                "    except OSError:\n"
                "        pass\n"
                "    repo = OrderRepo()\n"
                "    repo.save(x)\n"
                "    try:\n"
                "        cache.save(x)\n"
                "    except OSError:\n"
                "        pass\n\n"
                "class OrderController:\n"
                "    def handle(self, x):\n"
                "        repo = OrderRepo()\n"
                "        try:\n"
                "            return repo.persist(x)\n"
                "        except Exception:\n"
                "            pass\n",
                encoding="utf-8",
            )
            _git(repo, "init")
            _git(repo, "config", "user.email", "t@example.com")
            _git(repo, "config", "user.name", "T")
            _git(repo, "add", ".")
            _git(repo, "commit", "-m", "init")

            # Modify ONLY OrderRepo.save (called on L9 outside both try blocks!) -> must have 0 diff shadow warnings
            (repo / "order_repo.py").write_text(
                "class OrderRepo:\n"
                "    def save(self, x):\n"
                "        if not x:\n"
                "            raise ValueError('empty')\n"
                "        return x\n"
                "    def persist(self, x):\n"
                "        return x\n\n"
                "class IdleService:\n"
                "    def save(self, x):\n"
                "        return x\n",
                encoding="utf-8",
            )
            gdata = load_graph_data(project_root=repo)
            diff_res = query_diff(gdata, repo, base="HEAD")
            self.assertEqual(diff_res["side_effect_warnings"], [])

            # Plan shadow check (#2): IdleService.save (0 callers) gets 0 shadows;
            # OrderRepo.persist (wrapped inside OrderController.handle) DOES get 1 shadow!
            _, all_findings = analyze_project(repo, ["order_repo.py", "caller.py"], graph_data=gdata)
            plan_revs = [
                {
                    "code": "IDLE-1",
                    "file": "order_repo.py",
                    "target": "IdleService.save",
                    "line": 11,
                    "verdict": "bug",
                    "title": "Idle save validation",
                },
                {
                    "code": "PER-1",
                    "file": "order_repo.py",
                    "target": "OrderRepo.persist",
                    "line": 7,
                    "verdict": "risk",
                    "title": "Persist contract",
                },
            ]
            plan = build_remediation_plan(plan_revs, gdata, findings=all_findings)
            self.assertEqual({s["finding_code"] for s in plan["side_effect_shadows"]}, {"PER-1"})
            self.assertEqual(plan["side_effect_shadows"][0]["caller_function"], "OrderController.handle")
            self.assertEqual(plan["side_effect_shadows"][0]["flag"], "SWALLOWED_EXCEPTION")
            self.assertTrue(plan["side_effect_shadows"][0]["direct_try_wrap"])

            # Finding #3 & #4 & #6: custom -o/-g dir in cmd_report, cache tamper confinement, empty reviews.json, single-file flow
            custom_out = Path(tmp) / "custom_out"
            rc_b, _, err_b = _run_cli("build", str(repo), "-o", str(custom_out), "--lang", "tr")
            self.assertEqual(rc_b, 0, err_b)

            empty_revs = repo / "empty_reviews.json"
            empty_revs.write_text("[]", encoding="utf-8")
            rep_custom = custom_out / "empty_audit.md"
            rc_r, _, err_r = _run_cli(
                "report", str(empty_revs), "-o", str(rep_custom),
                "-p", str(repo), "-g", str(custom_out / "code_graph.json"), "--lang", "tr",
            )
            self.assertEqual(rc_r, 0, err_r)
            empty_md = rep_custom.read_text(encoding="utf-8")
            self.assertIn("_Kayıtlı bulgu bulunamadı._", empty_md)
            self.assertIn("Denetim Şeffaflığı ve Karanlık Alan Muhasebesi", empty_md)
            self.assertIn("henüz AI tarafından açılıp açıklanmadı", empty_md)

            # Empty reviews with monolith refactor_candidates also renders Refactor Matrix
            rep_with_ref = write_review_report(
                [],
                custom_out / "empty_with_refactor.md",
                lang="tr",
                findings=all_findings,
                refactor_candidates=[{
                    "file": "caller.py",
                    "name": "giant_handler",
                    "line": 1,
                    "loc": 410,
                    "complexity": 22,
                    "max_depth": 5,
                    "cc_x_depth": 110,
                    "tier": "monolith",
                    "role": "hub",
                }],
            )
            self.assertIn("410", rep_with_ref.read_text(encoding="utf-8"))

            # Tampered path traversal or bad schema version in static_findings.json is rejected safely
            sf_file = custom_out / "static_findings.json"
            orig_sf = json.loads(sf_file.read_text(encoding="utf-8"))
            sf_file.write_text(json.dumps({**orig_sf, "version": 999}), encoding="utf-8")
            self.assertIsNone(_load_fresh_cached_findings(custom_out, repo))
            sf_file.write_text(
                json.dumps({**orig_sf, "file_stamps": {"../escape.py": [1, 1]}}),
                encoding="utf-8",
            )
            self.assertIsNone(_load_fresh_cached_findings(custom_out, repo))

            # Single-file mindmap flow --reviews --report isolates file reviews & emits coverage ledger
            single_revs = repo / "single_reviews.json"
            single_revs.write_text(
                json.dumps([
                    {
                        "code": "S-1",
                        "file": "caller.py",
                        "target": "sync_orders",
                        "line": 6,
                        "flag": "SWALLOWED_EXCEPTION",
                        "verdict": "ok",
                        "title": "Cache write error is non-fatal",
                    },
                    {
                        "code": "OTHER-99",
                        "file": "other_dir/caller.py",
                        "target": "unrelated_fn",
                        "line": 2,
                        "verdict": "bug",
                        "title": "Must NOT leak into repo/caller.py single-file report",
                    },
                ]),
                encoding="utf-8",
            )
            single_flow = custom_out / "caller_flow.html"
            single_rep = custom_out / "caller_audit.md"
            rc_f, _, err_f = _run_cli(
                "flow", str(repo / "caller.py"), "-o", str(single_flow),
                "--reviews", str(single_revs), "--report", str(single_rep), "--lang", "tr",
            )
            self.assertEqual(rc_f, 0, err_f)
            flow_html = single_flow.read_text(encoding="utf-8")
            self.assertIn("Array.isArray(REVIEWS_DATA) && REVIEWS_DATA.length > 0", flow_html)
            self.assertNotIn("OTHER-99", flow_html)
            single_rep_md = single_rep.read_text(encoding="utf-8")
            self.assertNotIn("OTHER-99", single_rep_md)
            self.assertIn("Denetim Şeffaflığı ve Karanlık Alan Muhasebesi", single_rep_md)
            self.assertIn("Kısmi Denetim", single_rep_md)

            # Archmap template drills unexplained badges with symbol_id and hides Open Module Findings when only unexplained
            arch_html_out = (custom_out / "architecture.html").read_text(encoding="utf-8")
            self.assertIn("symbol_id: step.symbol_id || \"\"", arch_html_out)
            self.assertIn("hasVerifiedStepFindings", arch_html_out)

            # Review context surfaces risk_tier & wrapped_calls even before static_findings.json exists (sf_file tampered above)
            sf_file.unlink()
            rc_ctx = mcp_handle(
                {
                    "jsonrpc": "2.0",
                    "id": 105,
                    "method": "tools/call",
                    "params": {
                        "name": "mindmap_review_context",
                        "arguments": {"project": str(repo), "symbols": ["OrderController.handle"], "lang": "tr"},
                    },
                },
                workspace_root=tmp,
            )
            self.assertFalse(rc_ctx["result"]["isError"], rc_ctx)
            ctx_txt = rc_ctx["result"]["content"][0]["text"]
            self.assertIn("risk=high", ctx_txt)
            self.assertIn("try -> persist", ctx_txt)

            # load_audit_findings rejects bad schema version
            sf_file.write_text(json.dumps({**orig_sf, "version": 999}), encoding="utf-8")
            self.assertIsNone(load_audit_findings(custom_out, None, None, []))
            sf_file.write_text(json.dumps(orig_sf), encoding="utf-8")
            self.assertIsNotNone(load_audit_findings(custom_out, None, None, []))


if __name__ == "__main__":
    unittest.main()
