"""End-to-end tests for roadmap B1: CLI/MCP --plan, Remediation Tour, and 3-pane Flow Map queue."""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design.cli import main as cli_main  # noqa: E402
from mindmap_design.config import load_config  # noqa: E402
from mindmap_design.flow import analyze_project, analyze_python_file  # noqa: E402
from mindmap_design.mcp_server import handle as mcp_handle  # noqa: E402
from mindmap_design.render import load_reviews, render_flow_html  # noqa: E402
from mindmap_design.scanner import CodeGraph  # noqa: E402


def _run_cli(*argv: str) -> tuple[int, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli_main(list(argv))
    return code, out.getvalue() + err.getvalue()


def _seed_three_layer_repo(proj: Path) -> None:
    files = {
        "db/repo.py": (
            "class Repo:\n"
            "    def save(self, payload):\n"
            "        try:\n"
            "            self._flush(payload)\n"
            "        except Exception:\n"
            "            pass\n"
            "    def load_all(self, cache=[]):\n"
            "        return cache\n"
            "    def _flush(self, x):\n"
            "        return x\n"
        ),
        "services/orders.py": (
            "from db.repo import Repo\n\n"
            "def place_order(data):\n"
            "    try:\n"
            "        Repo().save(data)\n"
            "    except Exception:\n"
            "        pass\n"
        ),
        "services/billing.py": (
            "from db.repo import Repo\n\n"
            "def bill_order(data):\n"
            "    try:\n"
            "        Repo().save(data)\n"
            "    except Exception:\n"
            "        pass\n"
        ),
        "ui/checkout.py": (
            "from db.repo import Repo\n"
            "from services.orders import place_order\n\n"
            "def submit_checkout(req):\n"
            "    try:\n"
            "        Repo().save(req)\n"
            "        place_order(req)\n"
            "    except Exception:\n"
            "        pass\n"
        ),
    }
    for rel, text in files.items():
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    (proj / "mindmap.config.json").write_text(
        json.dumps({
            "modules": [
                {"id": "db", "title": "Database", "include": ["db/*"]},
                {"id": "services", "title": "Services", "include": ["services/*"]},
                {"id": "ui", "title": "UI", "include": ["ui/*"]},
            ]
        }),
        encoding="utf-8",
    )


class RemediationFlowB1Tests(unittest.TestCase):
    def test_unique_file_queue_fix_order_core_deps_and_ok_verdict_dequeuing(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            _seed_three_layer_repo(proj)
            cfg = load_config(proj)
            graph = CodeGraph(cfg).scan()
            gdata = {
                "files": graph.files,
                "edges": [[a, b, w] for (a, b, w) in [[k[0], k[1], v] for k, v in sorted(graph.edges.items())]],
                "callers": dict(graph.callers),
                "callers_by_id": dict(graph.callers_by_id),
                "truncated": {"callers": graph.truncated_callers, "callers_by_id": graph.truncated_callers_by_id},
            }
            rel_files = sorted(graph.files.keys())

            # 1. max_functions=3 queues 3 unique files (even though db/repo.py has 2 flagged functions)
            hot, all_findings = analyze_project(proj, rel_files, max_functions=3, graph_data=gdata)
            self.assertEqual(len(hot["file_queue"]), 3)
            queued_paths = [e["file"] for e in hot["file_queue"]]
            self.assertEqual(len(set(queued_paths)), 3)
            # Core hub db/repo.py (imported by 3 files) is fix_rank 1 and role='hub'
            self.assertEqual(hot["file_queue"][0]["file"], "db/repo.py")
            self.assertEqual(hot["file_queue"][0]["role"], "hub")
            self.assertEqual(hot["file_queue"][0]["shown_fn_count"], 2)  # both save() and load_all() in outline!
            self.assertGreaterEqual(len(all_findings), 5)

            # Leaf file ui/checkout.py when queued knows its upstream flagged core_deps
            hot_all, _ = analyze_project(proj, rel_files, max_functions=10, graph_data=gdata)
            ui_entry = next(e for e in hot_all["file_queue"] if e["file"] == "ui/checkout.py")
            self.assertEqual(ui_entry["role"], "leaf")
            self.assertIn("db/repo.py", ui_entry["core_deps"])
            self.assertIn("services/orders.py", ui_entry["core_deps"])

            # 2. Marking services/billing.py as verdict='ok' drops it from the active queue so ui/checkout.py advances into Top-3!
            ok_reviews = load_reviews([
                {"code": "OK-BILL", "file": "services/billing.py", "target": "bill_order", "verdict": "ok", "title": "Intentional"},
            ])
            hot_after_ok, findings_after_ok = analyze_project(
                proj, rel_files, max_functions=3, reviews=ok_reviews, graph_data=gdata
            )
            queued_after = [e["file"] for e in hot_after_ok["file_queue"]]
            self.assertNotIn("services/billing.py", queued_after)
            self.assertIn("ui/checkout.py", queued_after)
            # static_findings still preserves every static flag
            self.assertEqual(len(findings_after_ok), len(all_findings))

            # 3. 3-pane HTML renders explorer, sort toggles, and impact banner cleanly
            html, _ = render_flow_html(hot_all, reviews=ok_reviews)
            self.assertIn('id="explorerPane"', html)
            self.assertIn('id="fileList"', html)
            self.assertIn('id="fnOutlineList"', html)
            self.assertIn('id="btnSortFixOrder"', html)
            self.assertIn('id="impactBanner"', html)
            self.assertIn('"core_deps": ["db/repo.py", "services/orders.py"]', html)

    def test_cli_and_mcp_plan_flag_and_architecture_remediation_tour(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            _seed_three_layer_repo(proj)
            reviews_path = proj / "reviews.json"
            reviews_path.write_text(
                json.dumps([
                    {
                        "code": "UI-01",
                        "file": "ui/checkout.py",
                        "target": "submit_checkout",
                        "line": 8,
                        "verdict": "risk",
                        "before": "except Exception:",
                        "title": "Swallowed checkout error",
                    },
                    {
                        "code": "DB-01",
                        "file": "db/repo.py",
                        "target": "Repo.save",
                        "line": 5,
                        "verdict": "bug",
                        "before": "except Exception:",
                        "title": "Swallowed write error in core repo",
                    },
                ]),
                encoding="utf-8",
            )

            out_dir = proj / "mindmap-out"
            report_md = out_dir / "audit_report.md"
            rc, _ = _run_cli(
                "build", str(proj), "-o", str(out_dir),
                "--reviews", str(reviews_path),
                "--strict-reviews",
                "--report", str(report_md),
                "--plan",
                "--lang", "tr",
            )
            self.assertEqual(rc, 0)
            rep_text = report_md.read_text(encoding="utf-8")
            self.assertIn("Deterministik Düzeltme Planı", rep_text)
            self.assertIn("```mermaid", rep_text)
            self.assertIn("Çapraz Modül Etki Matrisi", rep_text)
            # Core DB-01 appears before UI-01 in the topological fix order table
            plan_sec = rep_text.split("Deterministik Düzeltme Planı", 1)[1].split("Detaylı Bulgular", 1)[0]
            self.assertLess(plan_sec.index("`DB-01`"), plan_sec.index("`UI-01`"))

            # Architecture map embeds the Remediation Tour scenario
            arch_html = (out_dir / "architecture.html").read_text(encoding="utf-8")
            self.assertIn("scenario_remediation", arch_html)
            self.assertIn("Düzeltme Turu", arch_html)

            # Standalone `mindmap report --plan` CLI command
            standalone_md = proj / "standalone_plan.md"
            rc_rep, _ = _run_cli(
                "report", str(reviews_path), "-o", str(standalone_md),
                "-p", str(proj), "--plan",
            )
            self.assertEqual(rc_rep, 0)
            self.assertIn("Deterministic Remediation Plan", standalone_md.read_text(encoding="utf-8"))

            # MCP mindmap_build with plan=True
            mcp_report = out_dir / "mcp_audit.md"
            with mock.patch.dict(os.environ, {"MINDMAP_MCP_ROOT": tmp}):
                res = mcp_handle({
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {
                        "name": "mindmap_build",
                        "arguments": {
                            "project": str(proj),
                            "no_html": True,
                            "reviews": "reviews.json",
                            "report": "mindmap-out/mcp_audit.md",
                            "plan": True,
                        },
                    },
                })
            self.assertFalse(res["result"]["isError"], res)
            self.assertIn("Deterministic Remediation Plan", mcp_report.read_text(encoding="utf-8"))

    def test_new_flow_queue_helpers_keep_cc_below_20(self):
        res = analyze_python_file(ROOT / "mindmap_design" / "flow.py")
        queue_helpers = {
            fn["name"]: fn["complexity"]
            for fn in res["functions"]
            if fn["name"] in (
                "_review_targets_fn",
                "_fn_review_status",
                "_compute_file_graph_metrics",
                "_compute_fix_order_ranks",
                "_build_file_queue_and_functions",
                "analyze_project",
            ) and fn["complexity"] >= 20
        }
        self.assertEqual(queue_helpers, {}, f"flow.py queue helpers with CC >= 20: {queue_helpers}")

    def test_single_file_flow_strict_reviews_accepts_cross_file_depends_on_and_rejects_unknown(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            _seed_three_layer_repo(proj)
            rev_path = proj / "reviews.json"
            rev_path.write_text(
                json.dumps(
                    [
                        {
                            "code": "DB-01",
                            "file": "db/repo.py",
                            "target": "Repo.save",
                            "line": 2,
                            "verdict": "bug",
                            "title": "Swallowed flush error",
                            "before": "        try:\n            self._flush(payload)\n        except Exception:\n            pass",
                        },
                        {
                            "code": "ORD-01",
                            "file": "services/orders.py",
                            "target": "place_order",
                            "line": 4,
                            "verdict": "bug",
                            "depends_on": ["DB-01"],
                            "title": "Swallowed save error",
                            "before": "    try:\n        Repo().save(data)\n    except Exception:\n        pass",
                        },
                    ]
                ),
                encoding="utf-8",
            )
            out_flow = proj / "orders_flow.html"
            code, out = _run_cli(
                "flow",
                str(proj / "services" / "orders.py"),
                "--reviews",
                str(rev_path),
                "-o",
                str(out_flow),
                "--strict-reviews",
            )
            self.assertEqual(code, 0, out)

            bad_rev = proj / "bad_reviews.json"
            bad_rev.write_text(
                json.dumps(
                    [
                        {
                            "code": "ORD-01",
                            "file": "services/orders.py",
                            "target": "place_order",
                            "line": 4,
                            "verdict": "bug",
                            "depends_on": ["NONEXISTENT-99"],
                            "title": "Swallowed save error",
                            "before": "    try:\n        Repo().save(data)\n    except Exception:\n        pass",
                        }
                    ]
                ),
                encoding="utf-8",
            )
            code2, out2 = _run_cli(
                "flow",
                str(proj / "services" / "orders.py"),
                "--reviews",
                str(bad_rev),
                "-o",
                str(out_flow),
                "--strict-reviews",
            )
            self.assertNotEqual(code2, 0, out2)
            self.assertIn("NONEXISTENT-99", out2)


if __name__ == "__main__":
    unittest.main()
