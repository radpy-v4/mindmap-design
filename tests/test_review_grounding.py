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
from mindmap_design.config import Config  # noqa: E402
from mindmap_design.mcp_server import _resolve_project  # noqa: E402
from mindmap_design.mcp_server import handle as mcp_handle  # noqa: E402
from mindmap_design.query import format_review_context, query_review_context  # noqa: E402
from mindmap_design.render import validate_reviews  # noqa: E402
from mindmap_design.scanner import CodeGraph  # noqa: E402


def _run_cli(*argv: str) -> tuple[int, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli_main(list(argv))
    return code, out.getvalue() + err.getvalue()


class ReviewGroundingTests(unittest.TestCase):
    def test_validate_reviews_catches_missing_symbol_and_line_outside_target(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            (proj / "ctrl.py").write_text(
                "class SystemManagementController:\n"
                "    def show_page(self, key):\n"
                "        if key == 'x':\n"
                "            return 1\n"
                "        return 0\n"
                "\n"
                "    def _create_widget(self, key):\n"
                "        parent = self\n"
                "        return parent\n"
                "\n"
                "    def _update_compare_combobox(self):\n"
                "        return []\n",
                encoding="utf-8",
            )
            graph = CodeGraph(Config(root=proj)).scan()

            bad_sym = [{
                "code": "M03-15",
                "file": "ctrl.py",
                "target": "SystemManagementController.refresh_all",
                "line": 8,
                "verdict": "risk",
                "title": "Nonexistent method",
            }]
            res_missing = validate_reviews(bad_sym, graph.files, proj)
            self.assertFalse(res_missing["ok"])
            self.assertEqual(res_missing["errors"][0]["code"], "TARGET_NOT_FOUND")
            self.assertIn("_create_widget", res_missing["errors"][0]["message"])

            outside = [{
                "code": "M02-06",
                "file": "ctrl.py",
                "target": "SystemManagementController.show_page",
                "line": 12,
                "verdict": "bug",
                "before": "return []",
                "title": "Line is actually in _update_compare_combobox",
            }]
            res_warn = validate_reviews(outside, graph.files, proj, strict=False)
            self.assertTrue(res_warn["ok"])
            self.assertEqual(res_warn["warnings"][0]["code"], "LINE_OUTSIDE_TARGET")
            self.assertIn("_update_compare_combobox", res_warn["warnings"][0]["message"])

            res_strict = validate_reviews(outside, graph.files, proj, strict=True, require_before=True)
            self.assertFalse(res_strict["ok"])
            self.assertEqual(res_strict["errors"][0]["code"], "LINE_OUTSIDE_TARGET")

    def test_before_snippet_snaps_drifted_line_and_rejects_fabricated_code(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            (proj / "app.py").write_text(
                "def check_limit(v):\n"
                "    a = 1\n"
                "    b = 2\n"
                "    c = Number = int(v) or 5\n"
                "    return c\n",
                encoding="utf-8",
            )
            graph = CodeGraph(Config(root=proj)).scan()

            # Line shifted by +3 (7 instead of 4) -> snapped to L4
            drifted = [{
                "code": "SNAP-1",
                "file": "app.py",
                "target": "check_limit",
                "line": 7,
                "verdict": "bug",
                "before": "c = Number = int(v) or 5",
                "title": "Falsy zero",
            }]
            res_snap = validate_reviews(drifted, graph.files, proj, strict=True, require_before=True)
            self.assertTrue(res_snap["ok"], res_snap)
            self.assertEqual(drifted[0]["line"], 4)
            self.assertEqual(res_snap["warnings"][0]["code"], "LINE_SNAPPED")

            # Fabricated snippet -> BEFORE_NOT_FOUND
            fake = [{
                "code": "FAKE-1",
                "file": "app.py",
                "target": "check_limit",
                "line": 4,
                "verdict": "bug",
                "before": "izin_devir_ozel_gun = 5",
                "title": "Wrong key",
            }]
            res_fake = validate_reviews(fake, graph.files, proj, strict=True, require_before=True)
            self.assertFalse(res_fake["ok"])
            self.assertEqual(res_fake["errors"][0]["code"], "BEFORE_NOT_FOUND")

            # Missing before under strict mode -> MISSING_BEFORE_SNIPPET
            missing_before = [{
                "code": "NOBEF-1",
                "file": "app.py",
                "target": "check_limit",
                "line": 4,
                "verdict": "bug",
                "title": "No snippet",
            }]
            res_nb = validate_reviews(missing_before, graph.files, proj, strict=True, require_before=True)
            self.assertFalse(res_nb["ok"])
            self.assertEqual(res_nb["errors"][0]["code"], "MISSING_BEFORE_SNIPPET")

    def test_cli_strict_reviews_and_mcp_strict_reviews(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            (proj / "svc.py").write_text(
                "def do_work(x):\n"
                "    return x + 1\n",
                encoding="utf-8",
            )
            bad_rev = proj / "bad_reviews.json"
            bad_rev.write_text(json.dumps([{
                "code": "B-1",
                "file": "svc.py",
                "target": "do_work",
                "line": 2,
                "verdict": "bug",
                "title": "Missing before",
            }]), encoding="utf-8")

            good_rev = proj / "good_reviews.json"
            good_rev.write_text(json.dumps([{
                "code": "G-1",
                "file": "svc.py",
                "target": "do_work",
                "line": 2,
                "verdict": "bug",
                "before": "return x + 1",
                "title": "Verified",
            }]), encoding="utf-8")

            out_dir = Path(tmp) / "out"
            rc_bad, msg_bad = _run_cli("build", str(proj), "-o", str(out_dir), "--reviews", str(bad_rev), "--strict-reviews")
            self.assertEqual(rc_bad, 1, msg_bad)
            self.assertIn("MISSING_BEFORE_SNIPPET" if "MISSING_BEFORE_SNIPPET" in msg_bad else "requires a verbatim", msg_bad)

            rc_rep_bad, msg_rep = _run_cli("report", str(bad_rev), "-o", str(Path(tmp) / "r.md"), "-p", str(proj), "--strict-reviews")
            self.assertEqual(rc_rep_bad, 1, msg_rep)

            rc_flow_bad, _ = _run_cli("flow", str(proj / "svc.py"), "-o", str(Path(tmp) / "f.html"), "--reviews", str(bad_rev), "--strict-reviews")
            self.assertEqual(rc_flow_bad, 1)

            rc_good, msg_good = _run_cli("build", str(proj), "-o", str(out_dir), "--reviews", str(good_rev), "--strict-reviews")
            self.assertEqual(rc_good, 0, msg_good)

            with mock.patch.dict(os.environ, {"MINDMAP_MCP_ROOT": tmp}):
                mcp_bad = mcp_handle({
                    "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                    "params": {
                        "name": "mindmap_build",
                        "arguments": {"project": str(proj), "reviews": "bad_reviews.json", "strict_reviews": True},
                    },
                })
                self.assertTrue(mcp_bad["result"]["isError"])

    def test_review_context_includes_callees_and_hub_contracts(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            (proj / "core").mkdir(parents=True)
            (proj / "svc").mkdir(parents=True)
            (proj / "core" / "db.py").write_text(
                "class Database:\n"
                "    def transaction(self):\n"
                '        """Reuses thread_local.active_conn and opens SAVEPOINT on nested calls."""\n'
                "        return self\n",
                encoding="utf-8",
            )
            (proj / "svc" / "repo.py").write_text(
                "from core.db import Database\n\n"
                "class Repo:\n"
                "    def __init__(self, db: Database):\n"
                "        self.db = db\n\n"
                "    def save(self):\n"
                "        with self.db.transaction():\n"
                "            return 1\n",
                encoding="utf-8",
            )
            for i in range(6):
                (proj / f"caller_{i}.py").write_text(
                    "from core.db import Database\n\n"
                    f"def use_{i}(db: Database):\n"
                    "    return db.transaction()\n",
                    encoding="utf-8",
                )

            res = query_review_context(proj, ["Repo.save"], max_source_lines=60)
            item = res["items"][0]
            self.assertTrue(item["found"])
            callees = item.get("callees") or []
            self.assertTrue(any(c["name"] == "transaction" and c["is_hub"] for c in callees), callees)
            hub_c = next(c for c in callees if c["name"] == "transaction")
            self.assertIn("SAVEPOINT", hub_c["contract"])
            rendered = format_review_context(res)
            self.assertIn("[HUB]", rendered)
            self.assertIn("SAVEPOINT", rendered)

    def test_ts_end_lines_and_react_inner_usecallback_indexing(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            (proj / "UserContext.tsx").write_text(
                "export const UserProvider = () => {\n"
                "  const isResponsibleForDepartment = useCallback((departmentId: number): boolean => {\n"
                "    return departmentId > 0;\n"
                "  }, []);\n"
                "\n"
                "  const multiLineHook = React.useCallback(\n"
                "    (id: number) => {\n"
                "      return id === 1;\n"
                "    },\n"
                "    []\n"
                "  );\n"
                "\n"
                "  const memoVal = useMemo(() => ({ ok: true }), []);\n"
                "  return null;\n"
                "};\n",
                encoding="utf-8",
            )
            graph = CodeGraph(Config(root=proj)).scan()
            syms = graph.files["UserContext.tsx"]["symbols"]
            by_qual = {
                (f"{s['parent']}.{s['name']}" if s.get("parent") else s["name"]): s
                for s in syms
            }
            self.assertIn("UserProvider", by_qual)
            self.assertEqual((by_qual["UserProvider"]["line"], by_qual["UserProvider"]["end_line"]), (1, 15))
            self.assertIn("UserProvider.isResponsibleForDepartment", by_qual)
            self.assertEqual(by_qual["UserProvider.isResponsibleForDepartment"]["kind"], "method")
            self.assertIn("UserProvider.multiLineHook", by_qual)
            self.assertNotIn("UserProvider.memoVal", by_qual)

            # Enclosing fallback when a TS review cites Component.helperName not indexed as a top-level symbol
            revs = [{
                "code": "TS-1",
                "file": "UserContext.tsx",
                "target": "UserProvider.memoVal",
                "line": 13,
                "verdict": "info",
                "title": "Enclosing fallback",
            }]
            vres = validate_reviews(revs, graph.files, proj)
            self.assertTrue(vres["ok"], vres)
            self.assertEqual(revs[0]["resolved_target"], "UserProvider")

    def test_archmap_node_files_matches_secondary_file_reviews(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            (proj / "mod").mkdir(parents=True)
            (proj / "mod" / "a.py").write_text("def alpha():\n    return 1\n", encoding="utf-8")
            (proj / "mod" / "b.py").write_text("def beta():\n    return 2\n", encoding="utf-8")
            (proj / "other.py").write_text("def gamma():\n    return 3\n", encoding="utf-8")
            rev_file = proj / "reviews.json"
            rev_file.write_text(json.dumps([{
                "code": "SEC-1",
                "file": "mod/b.py",
                "target": "beta",
                "line": 2,
                "verdict": "risk",
                "before": "return 2",
                "title": "Secondary file review",
            }]), encoding="utf-8")
            out_dir = Path(tmp) / "out"
            rc, msg = _run_cli("build", str(proj), "-o", str(out_dir), "--reviews", str(rev_file), "--strict-reviews")
            self.assertEqual(rc, 0, msg)
            arch_html = (out_dir / "architecture.html").read_text(encoding="utf-8")
            self.assertIn('"mod/b.py"', arch_html)
            self.assertIn("nodeFiles.some", arch_html)

    def test_multiline_react_component_default_object_param_and_deep_hub_contract(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            (proj / "NobetDashboard.tsx").write_text(
                "export const NobetDashboard: React.FC<Props> = ({\n"
                "  filters,\n"
                "  onNavigate,\n"
                "}) => {\n"
                "  const handleFilter = useCallback((v: string) => {\n"
                "    return v.trim();\n"
                "  }, []);\n"
                "  return null;\n"
                "};\n",
                encoding="utf-8",
            )
            (proj / "sim.ts").write_text(
                "export function parse(x: string): number;\n"
                "export function parse(x: any): number { return Number(x); }\n"
                "\n"
                "export function simulateShiftRestCompliance(\n"
                "  candidate: string,\n"
                "  rulesInput: Partial<Rules> = {}\n"
                "): boolean {\n"
                "  const x = candidate.trim();\n"
                "  return x.length > 0;\n"
                "}\n",
                encoding="utf-8",
            )
            (proj / "db.py").write_text(
                "class Database:\n"
                "    def transaction(self):\n"
                '        """Atomic tx.\n'
                "\n"
                "        Line 2 detail.\n"
                "        Line 3 detail.\n"
                "        Line 4 detail.\n"
                "        Nested calls reuse active_conn and open SAVEPOINT.\n"
                '        """\n'
                "        return self\n",
                encoding="utf-8",
            )
            (proj / "svc.py").write_text(
                "from db import Database\n\n"
                "class Svc:\n"
                "    def __init__(self, db: Database):\n"
                "        self.db = db\n\n"
                "    def run(self):\n"
                "        with self.db.transaction():\n"
                "            return 1\n",
                encoding="utf-8",
            )
            for i in range(6):
                (proj / f"u_{i}.py").write_text(
                    "from db import Database\n\n"
                    f"def f_{i}(db: Database):\n"
                    "    return db.transaction()\n",
                    encoding="utf-8",
                )

            graph = CodeGraph(Config(root=proj)).scan()
            dash_syms = {
                (f"{s['parent']}.{s['name']}" if s.get("parent") else s["name"]): s
                for s in graph.files["NobetDashboard.tsx"]["symbols"]
            }
            self.assertIn("NobetDashboard", dash_syms)
            self.assertEqual((dash_syms["NobetDashboard"]["line"], dash_syms["NobetDashboard"]["end_line"]), (1, 9))
            self.assertIn("NobetDashboard.handleFilter", dash_syms)

            sim_syms = {s["name"]: s for s in graph.files["sim.ts"]["symbols"] if s["name"] == "simulateShiftRestCompliance"}
            self.assertEqual((sim_syms["simulateShiftRestCompliance"]["line"], sim_syms["simulateShiftRestCompliance"]["end_line"]), (4, 10))

            ctx = query_review_context(proj, ["Svc.run"])
            callees = ctx["items"][0]["callees"]
            tx = next(c for c in callees if c["name"] == "transaction")
            self.assertIn("SAVEPOINT", tx["contract"])
            self.assertIn("active_conn", tx["contract"])

    def test_large_destructured_react_fc_str_project_root_and_home_guard(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            props = "\n".join(f"  prop_{i}," for i in range(20))
            (proj / "BigTab.tsx").write_text(
                "export const BigTab: React.FC<Props> = ({\n"
                f"{props}\n"
                "}) => {\n"
                "  return null;\n"
                "};\n"
                "\n"
                "const notAComponent = helperCall(\n"
                "  arg1,\n"
                "  arg2\n"
                ");\n"
                "const mapped = items.map(i => i + 1);\n",
                encoding="utf-8",
            )
            graph = CodeGraph(Config(root=proj)).scan()
            names = {s["name"]: s for s in graph.files["BigTab.tsx"]["symbols"]}
            self.assertIn("BigTab", names)
            self.assertEqual((names["BigTab"]["line"], names["BigTab"]["end_line"]), (1, 24))
            self.assertNotIn("notAComponent", names)

            # str project_root accepted by validate_reviews
            revs = [{"code": "STR-1", "file": "BigTab.tsx", "target": "BigTab", "line": 23, "verdict": "info", "title": "Str root"}]
            vres = validate_reviews(revs, graph.files, str(proj))
            self.assertTrue(vres["ok"], vres)

        with (
            mock.patch("mindmap_design.mcp_server.Path.home", return_value=Path.cwd().resolve()),
            self.assertRaises(ValueError),
        ):
            _resolve_project(".", "*")

    def test_multiline_express_route_indexing_and_mount_propagation(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            (proj / "routes").mkdir(parents=True)
            (proj / "app.ts").write_text(
                "import ortamRouter from './routes/ortam_dozu.routes';\n"
                "app.use('/api/ortam-dozu', ortamRouter);\n",
                encoding="utf-8",
            )
            (proj / "routes" / "ortam_dozu.routes.ts").write_text(
                "const router = Router();\n"
                "router.get(\n"
                '  "/kroki-image/:krokiId",\n'
                "  (req, res) => res.json({ ok: true })\n"
                ");\n"
                "export default router;\n",
                encoding="utf-8",
            )
            graph = CodeGraph(Config(root=proj)).scan()
            routes = graph.files["routes/ortam_dozu.routes.ts"]["routes"]
            self.assertTrue(any(r["route"] == "GET /api/ortam-dozu/kroki-image/:krokiId" for r in routes), routes)
            revs = [{
                "code": "M14-09",
                "file": "routes/ortam_dozu.routes.ts",
                "target": "GET /api/ortam-dozu/kroki-image/:krokiId",
                "line": 2,
                "verdict": "risk",
                "title": "Multiline route",
            }]
            vres = validate_reviews(revs, graph.files, proj)
            self.assertTrue(vres["ok"], vres)


if __name__ == "__main__":
    unittest.main()
