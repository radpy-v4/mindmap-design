"""Unit tests for B1a deterministic topological remediation planner & review dependency validation."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design.config import load_config  # noqa: E402
from mindmap_design.flow import analyze_python_file  # noqa: E402
from mindmap_design.modules import build_modules, module_edges  # noqa: E402
from mindmap_design.remediation import (  # noqa: E402
    build_remediation_plan,
    build_remediation_tour,
    classify_file_role,
    format_remediation_plan_markdown,
)
from mindmap_design.render import load_reviews, validate_reviews  # noqa: E402
from mindmap_design.scanner import CodeGraph  # noqa: E402


def _write_multi_layer_project(proj: Path) -> tuple[CodeGraph, list[dict], dict]:
    files = {
        "db/repo.py": "class Repo:\n    def save(self, x):\n        return x\n",
        "services/orders.py": (
            "from db.repo import Repo\n\n"
            "class OrderService:\n"
            "    def create(self, x):\n"
            "        return Repo().save(x)\n"
        ),
        "services/billing.py": (
            "from db.repo import Repo\n\n"
            "def charge(x):\n"
            "    return Repo().save(x)\n"
        ),
        "ui/views.py": (
            "from services.orders import OrderService\n"
            "from db.repo import Repo\n\n"
            "def checkout_view(x):\n"
            "    Repo().save(x)\n"
            "    return OrderService().create(x)\n"
        ),
    }
    for rel, content in files.items():
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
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
    cfg = load_config(proj)
    graph = CodeGraph(cfg).scan()
    modules = build_modules(graph, cfg)
    graph_data = {
        "files": graph.files,
        "edges": [[a, b, w] for (a, b), w in sorted(graph.edges.items())],
        "callers": dict(graph.callers),
        "callers_by_id": dict(graph.callers_by_id),
        "truncated": {"callers": graph.truncated_callers, "callers_by_id": graph.truncated_callers_by_id},
    }
    return graph, modules, graph_data


class RemediationPlanTests(unittest.TestCase):
    def test_structural_order_puts_core_hub_before_services_and_ui_excluding_ok_verdicts(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            graph, modules, gdata = _write_multi_layer_project(proj)
            # Intentionally feed reviews in reverse order (UI -> Service -> DB + an 'ok' item)
            reviews = load_reviews([
                {
                    "code": "UI-01",
                    "file": "ui/views.py",
                    "target": "checkout_view",
                    "line": 4,
                    "verdict": "bug",
                    "title": "Unvalidated view payload",
                },
                {
                    "code": "SVC-01",
                    "file": "services/orders.py",
                    "target": "OrderService.create",
                    "line": 4,
                    "verdict": "risk",
                    "title": "Missing idempotency check",
                },
                {
                    "code": "DB-01",
                    "file": "db/repo.py",
                    "target": "Repo.save",
                    "line": 2,
                    "verdict": "bug",
                    "title": "Silent write truncation",
                },
                {
                    "code": "OK-01",
                    "file": "services/billing.py",
                    "target": "charge",
                    "line": 3,
                    "verdict": "ok",
                    "title": "Verified intentional",
                },
            ])
            plan = build_remediation_plan(reviews, gdata, modules, graph.cfg, lang="tr")
            self.assertTrue(plan["active"])
            self.assertEqual([s["code"] for s in plan["steps"]], ["DB-01", "SVC-01", "UI-01"])
            self.assertEqual(plan["steps"][0]["role"], "hub")
            self.assertIn("services", plan["steps"][0]["impacted_modules"])
            self.assertIn("ui", plan["steps"][0]["impacted_modules"])

            md = format_remediation_plan_markdown(plan)
            self.assertIn("```mermaid", md)
            self.assertIn("flowchart TD", md)
            self.assertIn("Çapraz Modül Etki Matrisi", md)
            self.assertIn("DB-01", md)
            self.assertNotIn("OK-01", md)

            tour = build_remediation_tour(plan, modules, module_edges(graph, modules), lang="tr")
            self.assertIsNotNone(tour)
            assert tour is not None
            self.assertEqual(tour["id"], "scenario_remediation")
            self.assertEqual([st["active_nodes"][0] for st in tour["steps"]], ["mod_db", "mod_services", "mod_ui"])

    def test_explicit_depends_on_overrides_structural_edge_for_caller_prep_migration(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            graph, modules, gdata = _write_multi_layer_project(proj)
            # Phase 2A prepares UI caller FIRST; Phase 2B tightens DB hub AFTER UI caller is ready.
            reviews = load_reviews([
                {
                    "code": "DB-STRICT",
                    "file": "db/repo.py",
                    "target": "Repo.save",
                    "line": 2,
                    "verdict": "bug",
                    "depends_on": ["UI-PREP"],
                    "phase": "Phase 2B: Enforce Strict Repo Contract",
                    "title": "Reject null tenant_id",
                },
                {
                    "code": "UI-PREP",
                    "file": "ui/views.py",
                    "target": "checkout_view",
                    "line": 4,
                    "verdict": "risk",
                    "phase": "Phase 2A: Pass tenant_id from UI",
                    "title": "Forward tenant_id to save()",
                },
            ])
            vres = validate_reviews(reviews, graph.files, proj)
            self.assertTrue(vres["ok"], vres)

            plan = build_remediation_plan(reviews, gdata, modules, graph.cfg, lang="en")
            self.assertTrue(plan["active"])
            self.assertEqual([s["code"] for s in plan["steps"]], ["UI-PREP", "DB-STRICT"])
            self.assertIn("-->", plan["mermaid"])

    def test_single_finding_keeps_plan_inactive(self):
        reviews = load_reviews([{
            "code": "ONLY-1", "file": "a.py", "target": "fn", "line": 1, "verdict": "bug", "title": "Single",
        }])
        plan = build_remediation_plan(reviews)
        self.assertFalse(plan["active"])
        self.assertEqual(format_remediation_plan_markdown(plan), "")
        self.assertIsNone(build_remediation_tour(plan))

    def test_validate_reviews_catches_unknown_self_and_cyclic_depends_on_and_namespaces_dirs(self):
        bad_reviews = load_reviews([
            {"code": "A-1", "file": "", "verdict": "bug", "depends_on": ["A-1", "NOPE-9"], "title": "Self & unknown"},
            {"code": "C-1", "file": "", "verdict": "bug", "depends_on": ["C-2"], "title": "Cycle 1"},
            {"code": "C-2", "file": "", "verdict": "risk", "depends_on": ["C-1"], "title": "Cycle 2"},
        ])
        vres = validate_reviews(bad_reviews)
        self.assertFalse(vres["ok"])
        err_codes = {e["code"] for e in vres["errors"]}
        self.assertIn("SELF_DEPENDENCY", err_codes)
        self.assertIn("UNKNOWN_DEPENDS_ON", err_codes)
        self.assertIn("DEPENDENCY_CYCLE", err_codes)

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            rev_dir = Path(tmp) / "reviews"
            rev_dir.mkdir()
            (rev_dir / "mod_a.json").write_text(json.dumps([
                {"code": "F-01", "file": "a.py", "verdict": "bug", "title": "Base"},
                {"code": "F-02", "file": "a.py", "verdict": "risk", "depends_on": ["F-01"], "title": "Followup"},
            ]), encoding="utf-8")
            (rev_dir / "mod_b.json").write_text(json.dumps([
                {"code": "F-01", "file": "b.py", "verdict": "bug", "title": "Other module F-01"},
            ]), encoding="utf-8")
            merged = load_reviews(rev_dir)
            f02 = next(r for r in merged if r["code"] == "F-02")
            self.assertEqual(f02["depends_on"], ["mod_a:F-01"])
            self.assertTrue(validate_reviews(merged)["ok"])

    def test_remediation_module_functions_stay_below_cc_20(self):
        self.assertEqual(classify_file_role(0, 0, 0), "leaf")
        self.assertEqual(classify_file_role(1, 2, 0), "service")
        self.assertEqual(classify_file_role(3, 0, 0), "hub")
        res = analyze_python_file(ROOT / "mindmap_design" / "remediation.py")
        offenders = {fn["name"]: fn["complexity"] for fn in res["functions"] if fn["complexity"] >= 20}
        self.assertEqual(offenders, {}, f"remediation.py functions with CC >= 20: {offenders}")


if __name__ == "__main__":
    unittest.main()
