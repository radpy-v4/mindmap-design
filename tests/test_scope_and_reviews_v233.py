from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design.cli import main as cli_main  # noqa: E402
from mindmap_design.config import slugify  # noqa: E402
from mindmap_design.docs import (  # noqa: E402
    _build_finding_occ_map,
    _review_matches,
    query_findings,
    write_static_findings_json,
)
from mindmap_design.flow import analyze_project  # noqa: E402
from mindmap_design.render import load_reviews  # noqa: E402

SAMPLE = ROOT / "examples" / "sample-shop"


def run_cli(*argv: str) -> tuple[int, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli_main(list(argv))
    return code, out.getvalue() + err.getvalue()


class ScopeAndReviewsV233Tests(unittest.TestCase):
    def test_scoped_builds_do_not_overwrite_and_keep_full_root_graph(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            out_dir = Path(tmp) / "out"
            rc1, out1 = run_cli("build", str(SAMPLE), "-o", str(out_dir), "--docs", "--scope", "src_shop_services")
            self.assertEqual(rc1, 0, out1)
            rc2, out2 = run_cli("build", str(SAMPLE), "-o", str(out_dir), "--docs", "--scope", "src_shop_db")
            self.assertEqual(rc2, 0, out2)
            glob_pat = "src/shop/services/*"
            rc3, out3 = run_cli("build", str(SAMPLE), "-o", str(out_dir), "--docs", "--scope", glob_pat)
            self.assertEqual(rc3, 0, out3)

            digest = hashlib.sha1(glob_pat.encode("utf-8")).hexdigest()[:8]
            self.assertTrue((out_dir / "scopes" / "src_shop_services" / "index.html").is_file())
            self.assertTrue((out_dir / "scopes" / "src_shop_db" / "index.html").is_file())
            self.assertTrue((out_dir / "scopes" / f"glob_{slugify(glob_pat)[:32]}_{digest}" / "index.html").is_file())

            # Root code_graph.json retains the entire repository
            graph_data = json.loads((out_dir / "code_graph.json").read_text(encoding="utf-8"))
            self.assertIn("src/shop/api/routes.py", graph_data["files"])
            self.assertIn("src/shop/services/orders.py", graph_data["files"])
            self.assertIn("src/shop/db/repository.py", graph_data["files"])

            # Scoped Flow only analyzes files in scope (not api/routes.py)
            sf_services = json.loads((out_dir / "scopes" / "src_shop_services" / "static_findings.json").read_text(encoding="utf-8"))
            sf_files = {f["file"] for f in sf_services["findings"]}
            self.assertTrue(all(f.startswith("src/shop/services/") for f in sf_files))
            self.assertNotIn("src/shop/api/routes.py", sf_files)

            # Scoped docs still display cross-module dependencies
            svc_readme = (out_dir / "scopes" / "src_shop_services" / "docs" / "modules" / "src_shop_services" / "README.md").read_text(encoding="utf-8")
            self.assertIn("DB", svc_readme)

            # Invalid scope fails cleanly
            rc_bad, err_bad = run_cli("build", str(SAMPLE), "-o", str(out_dir), "--scope", "nonexistent_mod_xyz")
            self.assertEqual(rc_bad, 1)
            self.assertIn("matched no modules", err_bad)

    def test_reviews_directory_merge_readonly_and_namespace_collisions(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            rev_dir = Path(tmp) / "reviews"
            rev_dir.mkdir()
            orders_raw = [
                {"code": "F-01", "file": "src/shop/services/orders.py", "target": "OrderService.process_checkout", "verdict": "bug", "title": "O1"},
                {"code": "ORD-02", "file": "src/shop/services/orders.py", "target": "OrderService.place_order", "verdict": "ok", "title": "O2"},
            ]
            pay_raw = [
                {"code": "F-01", "file": "src/shop/services/payments.py", "target": "PaymentGateway.charge", "verdict": "risk", "title": "P1"},
                {"code": "PAY-02", "file": "src/shop/services/payments.py", "target": "PaymentGateway.refund", "verdict": "info", "title": "P2"},
            ]
            (rev_dir / "orders.json").write_text(json.dumps(orders_raw), encoding="utf-8")
            (rev_dir / "payments.json").write_text(json.dumps(pay_raw), encoding="utf-8")

            before_orders = (rev_dir / "orders.json").read_text(encoding="utf-8")
            before_pay = (rev_dir / "payments.json").read_text(encoding="utf-8")

            merged = load_reviews(rev_dir)
            codes = [r["code"] for r in merged]
            self.assertEqual(codes, ["orders:F-01", "ORD-02", "payments:F-01", "PAY-02"])

            # Strictly read-only on source review files
            self.assertEqual((rev_dir / "orders.json").read_text(encoding="utf-8"), before_orders)
            self.assertEqual((rev_dir / "payments.json").read_text(encoding="utf-8"), before_pay)

            out_dir = Path(tmp) / "out"
            rc, out = run_cli(
                "build", str(SAMPLE), "-o", str(out_dir),
                "--reviews", str(rev_dir), "--report", str(out_dir / "audit_report.md"),
            )
            self.assertEqual(rc, 0, out)
            report = (out_dir / "audit_report.md").read_text(encoding="utf-8")
            self.assertIn("orders:F-01", report)
            self.assertIn("payments:F-01", report)

    def test_collision_free_matching_on_orders_process_checkout(self):
        flow_data, findings = analyze_project(SAMPLE, ["src/shop/services/orders.py"])
        swallowed = [
            f for f in findings
            if f["function"] == "OrderService.process_checkout" and f["code"] == "SWALLOWED_EXCEPTION"
        ]
        self.assertEqual(len(swallowed), 2)
        self.assertEqual([f["line"] for f in swallowed], [54, 60])
        occ_map = _build_finding_occ_map(findings)

        rev_l54 = {
            "code": "PAY-01", "file": "src/shop/services/orders.py",
            "target": "OrderService.process_checkout", "flag": "SWALLOWED_EXCEPTION",
            "line": 54, "verdict": "bug",
        }
        rev_l60 = {
            "code": "NOTIF-01", "file": "src/shop/services/orders.py",
            "target": "OrderService.process_checkout", "flag": "SWALLOWED_EXCEPTION",
            "line": 60, "verdict": "ok",
        }
        self.assertTrue(_review_matches(swallowed[0], rev_l54, occ_map=occ_map))
        self.assertFalse(_review_matches(swallowed[1], rev_l54, occ_map=occ_map))
        self.assertFalse(_review_matches(swallowed[0], rev_l60, occ_map=occ_map))
        self.assertTrue(_review_matches(swallowed[1], rev_l60, occ_map=occ_map))

        # Different flag in the same function must NOT match a review scoped to flag=SWALLOWED_EXCEPTION
        other_flag = {**swallowed[0], "code": "HIGH_COMPLEXITY"}
        self.assertFalse(_review_matches(other_flag, rev_l54, occ_map=occ_map))

        # Occurrence-based matching when line is omitted
        rev_occ2 = {
            "code": "NOTIF-OCC", "file": "src/shop/services/orders.py",
            "target": "OrderService.process_checkout", "flag": "SWALLOWED_EXCEPTION",
            "line": None, "occurrence": 2, "verdict": "ok",
        }
        self.assertFalse(_review_matches(swallowed[0], rev_occ2, occ_map=occ_map))
        self.assertTrue(_review_matches(swallowed[1], rev_occ2, occ_map=occ_map))

        # End-to-end query_findings(unreviewed_only=True) leaves L60 unreviewed when only L54 is reviewed
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            (proj / "src/shop/services").mkdir(parents=True)
            orders_src = SAMPLE / "src/shop/services/orders.py"
            (proj / "src/shop/services/orders.py").write_text(orders_src.read_text(encoding="utf-8"), encoding="utf-8")
            rev_file = proj / "reviews.json"
            rev_file.write_text(json.dumps([rev_l54]), encoding="utf-8")
            write_static_findings_json(
                findings,
                proj / "mindmap-out" / "static_findings.json",
                total_functions=flow_data["total_functions"],
                flagged_functions=flow_data["flagged_functions"],
            )
            unrev = query_findings(
                proj,
                flag="SWALLOWED_EXCEPTION",
                unreviewed_only=True,
                reviews_path=rev_file,
            )
            self.assertEqual([f["line"] for f in unrev["findings"]], [60])

    def test_single_module_scope_zooms_into_file_level_arch_map(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            out_dir = Path(tmp) / "out"
            rc, out = run_cli("build", str(SAMPLE), "-o", str(out_dir), "--scope", "src_shop_services")
            self.assertEqual(rc, 0, out)
            arch_html = (out_dir / "scopes" / "src_shop_services" / "architecture.html").read_text(encoding="utf-8")
            self.assertIn("orders.py", arch_html)
            self.assertIn("payments.py", arch_html)
            self.assertIn('"id": "file_', arch_html)
            self.assertIn('"from": "file_', arch_html)
            self.assertIn('"to": "file_', arch_html)
            self.assertIn("scenario_tour", arch_html)

    def test_review_matches_rejects_mismatched_target_even_if_line_in_fn(self):
        finding = {
            "file": "app/services/nobet/nobet_cizelge_service.py",
            "function": "NobetCizelgeService.apply_draft_snapshot",
            "code": "HIGH_COMPLEXITY",
            "line": 3407,
            "fn_line": 3407,
            "fn_end": 3631,
        }
        wrong_method = {
            "code": "NOBET-03",
            "file": "app/services/nobet/nobet_cizelge_service.py",
            "target": "NobetCizelgeService.is_fresh_unpublished_draft",
            "line": 3558,
            "verdict": "ok",
        }
        class_level = {
            "code": "NOBET-CLS",
            "file": "app/services/nobet/nobet_cizelge_service.py",
            "target": "NobetCizelgeService",
            "line": 3430,
            "verdict": "risk",
        }
        line_only = {
            "code": "NOBET-LINE",
            "file": "app/services/nobet/nobet_cizelge_service.py",
            "target": "",
            "line": 3430,
            "verdict": "info",
        }
        self.assertFalse(_review_matches(finding, wrong_method))
        self.assertTrue(_review_matches(finding, class_level))
        self.assertTrue(_review_matches(finding, line_only))


if __name__ == "__main__":
    unittest.main()
