"""Tests for Phase 10: mindmap diff impact analysis, dead-code candidates, and git error handling."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mindmap_design.cli import main as cli_main  # noqa: E402
from mindmap_design.mcp_server import handle as mcp_handle  # noqa: E402
from mindmap_design.query import (  # noqa: E402
    _parse_unified_diff,
    load_graph_data,
    query_dead_code_candidates,
    query_diff,
)


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=str(cwd), check=True, capture_output=True, text=True)


class TestDiffImpact(unittest.TestCase):
    def test_parse_unified_diff_hunks(self):
        patch = (
            "diff --git a/src/app.py b/src/app.py\n"
            "--- a/src/app.py\n"
            "+++ b/src/app.py\n"
            "@@ -10,0 +11,3 @@ def foo():\n"
            "@@ -25,2 +28,0 @@ def bar():\n"
            "+++ /dev/null\n"
        )
        parsed = _parse_unified_diff(patch)
        self.assertEqual(parsed["src/app.py"], [(11, 13), (28, 28)])

    def test_mindmap_diff_cli_and_mcp(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "repo"
            (proj / "src").mkdir(parents=True)
            (proj / "tests").mkdir(parents=True)
            (proj / "src" / "core.py").write_text(
                "def compute(x):\n"
                "    return x + 1\n\n"
                "def helper():\n"
                "    return 42\n",
                encoding="utf-8",
            )
            (proj / "src" / "api.py").write_text(
                "from src.core import compute\n\n"
                "def handle_req(v):\n"
                "    return compute(v)\n",
                encoding="utf-8",
            )
            (proj / "tests" / "test_core.py").write_text(
                "from src.core import compute\n\n"
                "def test_compute():\n"
                "    assert compute(1) == 2\n",
                encoding="utf-8",
            )
            _git(proj, "init")
            _git(proj, "config", "user.email", "test@example.com")
            _git(proj, "config", "user.name", "Tester")
            _git(proj, "add", ".")
            _git(proj, "commit", "-m", "init")

            # Edit compute() in working tree — helper() in src/core.py is unreferenced (orphaned_symbols!)
            (proj / "src" / "core.py").write_text(
                "def compute(x):\n"
                "    y = x + 2\n"
                "    return y\n\n"
                "def helper():\n"
                "    return 42\n",
                encoding="utf-8",
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main(["diff", str(proj), "--json"])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["kind"], "diff")
            self.assertEqual(payload["changed_files"], ["src/core.py"])
            names = [s["name"] for s in payload["changed_symbols"]]
            self.assertEqual(names, ["compute"])
            self.assertGreaterEqual(payload["changed_symbols"][0]["exact_callers"], 1)
            self.assertTrue(any(t["file"] == "tests/test_core.py" for t in payload["related_tests"]))
            self.assertEqual([o["name"] for o in payload["orphaned_symbols"]], ["helper"])

            # MCP mindmap_diff returns structuredContent matching outputSchema
            resp = mcp_handle(
                {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                 "params": {"name": "mindmap_diff", "arguments": {"project": str(proj), "base": "HEAD"}}},
                workspace_root=tmp,
            )
            self.assertFalse(resp["result"]["isError"], resp)
            self.assertEqual(resp["result"]["structuredContent"]["changed_symbols"][0]["name"], "compute")

    def test_diff_error_handling_and_dead_code_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "plain"
            proj.mkdir()
            (proj / "a.py").write_text("def unused_fn():\n    return 1\n", encoding="utf-8")
            data = load_graph_data(project_root=proj)

            with self.assertRaises(ValueError):
                query_diff(data, proj, base="--stat")
            with self.assertRaises(RuntimeError):
                query_diff(data, proj, base="HEAD")
            with (
                mock.patch("mindmap_design.query.subprocess.run", side_effect=FileNotFoundError("no git")),
                self.assertRaisesRegex(RuntimeError, "git executable not found"),
            ):
                query_diff(data, proj, base="HEAD")

            dc = query_dead_code_candidates(data)
            self.assertTrue(dc["experimental"])
            self.assertIn("dynamic dispatch", dc["caveat"])
            self.assertTrue(any(c["name"] == "unused_fn" for c in dc["candidates"]))

            # Non-existent project directory raises clean error instead of silently returning 0
            err_buf = io.StringIO()
            with redirect_stdout(io.StringIO()), redirect_stderr(err_buf):
                rc_bad = cli_main(["diff", str(proj / "does_not_exist"), "--dead-code-candidates"])
            self.assertEqual(rc_bad, 1)
            self.assertIn("Project directory not found", err_buf.getvalue())

    def test_three_tier_dead_code_ast_evidence_and_mcp_query(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "app"
            (proj / "pkg").mkdir(parents=True)
            (proj / "tests").mkdir(parents=True)

            # Re-exporting a dead symbol in __init__.py must NOT hide it from unreferenced!
            (proj / "pkg" / "__init__.py").write_text(
                "from .handlers import reexported_dead\n\n__all__ = ['reexported_dead']\n",
                encoding="utf-8",
            )
            (proj / "pkg" / "handlers.py").write_text(
                "class BaseRepo:\n"
                "    def save(self, x):\n"
                "        return x\n\n"
                "class SqlRepo(BaseRepo):\n"
                "    def save(self, x):\n"
                "        return ('sql', x)\n\n"
                "class DeadWidget:\n"
                "    def save(self, x):\n"
                "        return ('dead_same_name', x)\n"
                "    @property\n"
                "    def unused_prop(self):\n"
                "        return 0\n\n"
                "class ConfigObj:\n"
                "    @property\n"
                "    def display_title(self):\n"
                "        return 'Demo'\n"
                "    @field_validator('x')\n"
                "    def check_x(cls, v):\n"
                "        return v\n\n"
                "def _truly_dead_helper():\n"
                "    return _truly_dead_helper()\n\n"
                "def reexported_dead():\n"
                "    return 99\n\n"
                "def legacy_test_only():\n"
                "    return 7\n\n"
                "def _on_dispatch():\n"
                "    return 'ok'\n\n"
                "def cmd_export():\n"
                "    return 'exported'\n\n"
                "DISPATCH = {'go': _on_dispatch}\n",
                encoding="utf-8",
            )
            (proj / "pkg" / "runner.py").write_text(
                "from .handlers import BaseRepo, ConfigObj\n"
                "from . import handlers\n\n"
                "def execute(kind: str):\n"
                "    cfg = ConfigObj()\n"
                "    title = cfg.display_title\n"
                "    repo = BaseRepo()\n"
                "    repo.save(title)\n"
                "    fn = getattr(handlers, f'cmd_{kind}')\n"
                "    return fn()\n",
                encoding="utf-8",
            )
            (proj / "tests" / "test_legacy.py").write_text(
                "from pkg.handlers import legacy_test_only\n\n"
                "def test_old():\n"
                "    assert legacy_test_only() == 7\n",
                encoding="utf-8",
            )

            data = load_graph_data(project_root=proj)
            res = query_dead_code_candidates(data, project_root=proj)

            unref_names = {c["name"] for c in res["unreferenced"]}
            test_names = {c["name"] for c in res["test_only"]}
            dyn_by_name = {c["name"]: c["evidence"] for c in res["dynamic_callbacks"]}

            # 1. Truly unreferenced (including recursive _truly_dead_helper, DeadWidget.save, unused @property, barrel re-export!)
            self.assertIn("_truly_dead_helper", unref_names)
            self.assertIn("reexported_dead", unref_names)
            self.assertIn("DeadWidget.save", unref_names)
            self.assertIn("DeadWidget.unused_prop", unref_names)
            reexp_entry = next(c for c in res["unreferenced"] if c["name"] == "reexported_dead")
            self.assertTrue(any("pkg/__init__.py" in r for r in reexp_entry.get("reexported_in", [])))

            # 2. Test-only wrapper
            self.assertEqual(test_names, {"legacy_test_only"})

            # 3. Dynamic / callback / @property / hook / override / getattr prefix — all proven alive!
            self.assertIn("_on_dispatch", dyn_by_name)
            self.assertIn("ConfigObj.display_title", dyn_by_name)
            self.assertTrue(any("@property access" in ev for ev in dyn_by_name["ConfigObj.display_title"]))
            self.assertIn("ConfigObj.check_x", dyn_by_name)
            self.assertTrue(any("@field_validator" in ev for ev in dyn_by_name["ConfigObj.check_x"]))
            self.assertIn("SqlRepo.save", dyn_by_name)
            self.assertTrue(any("overrides BaseRepo.save" in ev for ev in dyn_by_name["SqlRepo.save"]))
            self.assertIn("cmd_export", dyn_by_name)
            self.assertTrue(any("getattr 'cmd_*'" in ev for ev in dyn_by_name["cmd_export"]))

            # 4. MCP mindmap_query(kind='dead_code', target='pkg/handlers.py') & CLI 'mindmap query dead_code'
            mcp_res = mcp_handle(
                {
                    "jsonrpc": "2.0",
                    "id": 77,
                    "method": "tools/call",
                    "params": {
                        "name": "mindmap_query",
                        "arguments": {"kind": "dead_code", "target": "pkg/handlers.py", "project": str(proj)},
                    },
                },
                workspace_root=tmp,
            )
            self.assertFalse(mcp_res["result"]["isError"], mcp_res)
            sc = mcp_res["result"]["structuredContent"]
            self.assertEqual(sc["kind"], "dead_code")
            self.assertEqual(sc["summary"]["test_only"], 1)
            self.assertIn("DeadWidget.save", {c["name"] for c in sc["unreferenced"]})

            q_buf = io.StringIO()
            with redirect_stdout(q_buf):
                rc_q = cli_main(["query", "dead_code", "-p", str(proj), "--lang", "tr"])
            self.assertEqual(rc_q, 0)
            self.assertIn("Gerçekten Hiç Çağrılmayanlar", q_buf.getvalue())
            self.assertIn("Üretimde Ölü, Yalnızca Testte Çağrılanlar", q_buf.getvalue())
            self.assertIn("Dinamik Referans / Callback / Kanca Olanlar", q_buf.getvalue())

            # Mixed Python + TypeScript callback ref does not raise TypeError (list + tuple regression)
            (proj / "web").mkdir()
            (proj / "web" / "client.ts").write_text(
                "const hooks = { handler: _truly_dead_helper };\nexport default hooks;\n",
                encoding="utf-8",
            )
            mixed_data = load_graph_data(project_root=proj)
            mixed_dc = query_dead_code_candidates(mixed_data, project_root=proj)
            self.assertIn("_truly_dead_helper", {c["name"] for c in mixed_dc["dynamic_callbacks"]})

        # 5. Self-audit on mindmap-design itself: 0 unreferenced and 0 test_only dead symbols!
        self_data = load_graph_data(project_root=ROOT)
        self_dc = query_dead_code_candidates(self_data, project_root=ROOT)
        self.assertEqual(self_dc["unreferenced"], [])
        self.assertEqual(self_dc["test_only"], [])
        self.assertGreaterEqual(len(self_dc["dynamic_callbacks"]), 25)

    def test_polymorphic_calls_qt_virtual_hooks_register_deco_and_dead_code_pagination(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "qt_poly_app"
            (proj / "app").mkdir(parents=True)
            (proj / "ui").mkdir(parents=True)
            (proj / "tests").mkdir(parents=True)

            # 1. Polymorphic dataset hierarchy + @DatasetRegistry.register class decorator + private duplicate _to_float
            (proj / "app" / "datasets.py").write_text(
                "class DatasetRegistry:\n"
                "    _items = {}\n"
                "    @classmethod\n"
                "    def register(cls, key):\n"
                "        def _wrap(kls):\n"
                "            cls._items[key] = kls\n"
                "            return kls\n"
                "        return _wrap\n"
                "    @classmethod\n"
                "    def create(cls, key):\n"
                "        return cls._items[key]()\n\n"
                "class DatasetBase:\n"
                "    def get_default_filters(self):\n"
                "        return {}\n\n"
                "@DatasetRegistry.register('orders')\n"
                "class OrderDataset(DatasetBase):\n"
                "    def get_default_filters(self):\n"
                "        return {'active': True}\n\n"
                "@DatasetRegistry.register('users')\n"
                "class UserDataset(DatasetBase):\n"
                "    def get_default_filters(self):\n"
                "        return {'role': 'staff'}\n\n"
                "class LiveService:\n"
                "    def _to_float(self, v):\n"
                "        return float(v)\n"
                "    def compute(self, key):\n"
                "        ds = DatasetRegistry.create(key)\n"
                "        flt = ds.get_default_filters()\n"
                "        return self._to_float(len(flt))\n\n"
                "class OtherService:\n"
                "    def _to_float(self, v):\n"
                "        return float(v)\n"
                "    def ping(self):\n"
                "        return LiveService().compute('orders')\n",
                encoding="utf-8",
            )

            # 2. Qt virtual hooks (direct & transitive Q* inheritance) vs non-Qt same-name method & dead slot
            (proj / "ui" / "views.py").write_text(
                "from PySide6.QtCore import QAbstractTableModel\n"
                "from PySide6.QtWidgets import QDialog, QStyledItemDelegate\n\n"
                "class BaseModal(QDialog):\n"
                "    pass\n\n"
                "class ReportDialog(BaseModal):\n"
                "    def closeEvent(self, event):\n"
                "        return None\n"
                "    def eventFilter(self, obj, event):\n"
                "        return False\n"
                "    def _on_old_excel_export(self):\n"
                "        return None\n\n"
                "class StatusDelegate(QStyledItemDelegate):\n"
                "    def paint(self, painter, option, index):\n"
                "        return None\n"
                "    def sizeHint(self, option, index):\n"
                "        return (100, 24)\n\n"
                "class OrderTableModel(QAbstractTableModel):\n"
                "    def rowCount(self, parent=None):\n"
                "        return 0\n"
                "    def data(self, index, role=0):\n"
                "        return None\n\n"
                "class PlainNonQtRecord:\n"
                "    def data(self):\n"
                "        return 123\n",
                encoding="utf-8",
            )
            (proj / "app" / "boot.py").write_text(
                "from app.datasets import OtherService\n"
                "from ui.views import OrderTableModel, PlainNonQtRecord, ReportDialog, StatusDelegate\n\n"
                "def run_app():\n"
                "    _ = (ReportDialog(), StatusDelegate(), OrderTableModel(), PlainNonQtRecord())\n"
                "    return OtherService().ping()\n",
                encoding="utf-8",
            )
            (proj / "tests" / "test_datasets.py").write_text(
                "from app.datasets import OrderDataset, UserDataset\n\n"
                "def test_ds():\n"
                "    assert OrderDataset() and UserDataset()\n",
                encoding="utf-8",
            )

            data = load_graph_data(project_root=proj)
            res = query_dead_code_candidates(data, project_root=proj)
            unref_names = {c["name"] for c in res["unreferenced"]}
            test_names = {c["name"] for c in res["test_only"]}
            dyn_names = {c["name"] for c in res["dynamic_callbacks"]}

            # Polymorphic .get_default_filters() + @register classes + Qt virtual methods are all dynamic_callbacks
            for live_sym in (
                "DatasetBase.get_default_filters",
                "OrderDataset",
                "OrderDataset.get_default_filters",
                "UserDataset",
                "UserDataset.get_default_filters",
                "ReportDialog.closeEvent",
                "ReportDialog.eventFilter",
                "StatusDelegate.paint",
                "StatusDelegate.sizeHint",
                "OrderTableModel.rowCount",
                "OrderTableModel.data",
            ):
                self.assertIn(live_sym, dyn_names, f"expected {live_sym} in dynamic_callbacks")
                self.assertNotIn(live_sym, unref_names)
                self.assertNotIn(live_sym, test_names)

            # Duplicate unused private method OtherService._to_float, dead slot _on_old_excel_export,
            # and non-Qt PlainNonQtRecord.data remain genuinely unreferenced!
            self.assertIn("OtherService._to_float", unref_names)
            self.assertIn("ReportDialog._on_old_excel_export", unref_names)
            self.assertIn("PlainNonQtRecord.data", unref_names)

            # 3. Pagination (offset / limit / next_offset) + reviews / unreviewed_only + non-dead ok collision safety
            revs = [
                {
                    "code": "DEAD-UNREF-01",
                    "file": "app/datasets.py",
                    "target": "OtherService._to_float",
                    "verdict": "info",
                    "kind": "dead_code_unreferenced",
                    "title": "Confirmed duplicate unused helper",
                },
                {
                    "code": "DEAD-OK-01",
                    "file": "ui/views.py",
                    "target": "PlainNonQtRecord.data",
                    "flag": "DEAD_CODE",
                    "verdict": "ok",
                    "title": "Called dynamically by external serializer",
                },
                {
                    # Normal non-dead-code review with verdict='ok' and no flag: must NOT dismiss dead code!
                    "code": "M01-OK-99",
                    "file": "ui/views.py",
                    "target": "ReportDialog._on_old_excel_export",
                    "verdict": "ok",
                    "title": "Unrelated style check",
                },
            ]
            rev_file = proj / "reviews.json"
            rev_file.write_text(json.dumps(revs), encoding="utf-8")

            # Page through raw candidates with limit=2, offset=0 then offset=2
            p1 = query_dead_code_candidates(data, project_root=proj, offset=0, limit=2)
            self.assertEqual(p1["shown"], 2)
            self.assertTrue(p1["truncated"])
            self.assertEqual(p1["next_offset"], 2)
            p2 = query_dead_code_candidates(data, project_root=proj, offset=2, limit=2)
            self.assertGreaterEqual(p2["shown"], 1)
            self.assertTrue({c["name"] for c in p1["candidates"]}.isdisjoint({c["name"] for c in p2["candidates"]}))

            # MCP dead_code with reviews, unreviewed_only=True, and lang='tr'
            mcp_unrev = mcp_handle(
                {
                    "jsonrpc": "2.0",
                    "id": 88,
                    "method": "tools/call",
                    "params": {
                        "name": "mindmap_query",
                        "arguments": {
                            "kind": "dead_code",
                            "project": str(proj),
                            "reviews": "reviews.json",
                            "unreviewed_only": True,
                            "offset": 0,
                            "limit": 50,
                            "lang": "tr",
                        },
                    },
                },
                workspace_root=tmp,
            )
            self.assertFalse(mcp_unrev["result"]["isError"], mcp_unrev)
            sc_u = mcp_unrev["result"]["structuredContent"]
            rem_names = {c["name"] for c in sc_u["candidates"]}
            self.assertNotIn("OtherService._to_float", rem_names)  # reviewed DEAD-UNREF-01
            self.assertNotIn("PlainNonQtRecord.data", rem_names)  # dismissed DEAD-OK-01
            self.assertIn("ReportDialog._on_old_excel_export", rem_names)  # NOT dismissed by M01-OK-99!
            self.assertEqual(sc_u["summary"]["verified"], 1)
            self.assertEqual(sc_u["summary"]["dismissed_ok"], 1)
            self.assertIn("İnceleme Durumu:", mcp_unrev["result"]["content"][0]["text"])

            # Standalone `mindmap report` without -p auto-discovers sibling code_graph.json in mindmap-out
            out_dir = proj / "mindmap-out"
            with redirect_stdout(io.StringIO()):
                rc_b = cli_main(["build", str(proj), "-o", str(out_dir), "--reviews", str(rev_file), "--lang", "tr"])
            self.assertEqual(rc_b, 0)
            out_rev = out_dir / "reviews.json"
            out_rev.write_text(rev_file.read_text(encoding="utf-8"), encoding="utf-8")
            standalone_html = out_dir / "audit_report.html"
            with redirect_stdout(io.StringIO()):
                rc_r = cli_main(["report", str(out_rev), "-o", str(standalone_html), "--lang", "tr"])
            self.assertEqual(rc_r, 0)
            rep_txt = standalone_html.read_text(encoding="utf-8")
            self.assertIn('"dead_code":{"summary":', rep_txt)
            self.assertIn("_on_old_excel_export", rep_txt)

    def test_dead_code_review_fixes_uncapped_tiers_fallback_qr_and_js_language(self):
        # 1. In-memory fallback (no project root): name-only .save() credits multi-class methods
        mem = {
            "files": {
                "a.py": {"lang": "python", "role": "code", "symbols": [
                    {"name": "A", "kind": "class", "line": 1, "bases": []},
                    {"name": "save", "kind": "method", "parent": "A", "line": 2},
                    {"name": "B", "kind": "class", "line": 4, "bases": []},
                    {"name": "save", "kind": "method", "parent": "B", "line": 5},
                ]},
                "run.py": {"lang": "python", "role": "code", "symbols": [
                    {"name": "go", "kind": "function", "line": 1},
                ]},
            },
            "callers": {"save": [{"file": "run.py", "line": 2, "caller": "go", "confidence": "name-only"}]},
            "callers_by_id": {},
        }
        fb = query_dead_code_candidates(mem)
        self.assertEqual({c["name"] for c in fb["dynamic_callbacks"]}, {"A.save", "B.save"})

        # 2. limit=None keeps both tiers complete (HTML report); paged limit slices the combined list
        many = {
            "files": {
                "m.py": {"lang": "python", "role": "code", "symbols": [
                    {"name": f"dead_{i}", "kind": "function", "line": i + 1} for i in range(30)
                ] + [{"name": "tested_fn", "kind": "function", "line": 99}]},
                "tests/test_m.py": {"lang": "python", "role": "test", "symbols": []},
            },
            "callers": {"tested_fn": [{"file": "tests/test_m.py", "line": 3, "caller": "t", "confidence": "name-only"}]},
        }
        full = query_dead_code_candidates(many, limit=None)
        self.assertEqual(len(full["unreferenced"]), 30)
        self.assertEqual([c["name"] for c in full["test_only"]], ["tested_fn"])
        self.assertFalse(full["truncated"])
        paged = query_dead_code_candidates(many, limit=10)
        self.assertEqual(paged["shown"], 10)
        self.assertEqual(paged["next_offset"], 10)

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "qr_js"
            (proj / "app").mkdir(parents=True)
            (proj / "web").mkdir(parents=True)
            # 3. Project class named like Qt (QRCodeService) must NOT grant Qt virtual-hook immunity
            (proj / "app" / "qr.py").write_text(
                "class QRCodeService:\n"
                "    def make(self):\n"
                "        return 1\n\n"
                "class LabelPrinter(QRCodeService):\n"
                "    def validate(self):\n"
                "        return True\n"
                "    def persist_label(self):\n"
                "        return 2\n\n"
                "class OtherStore:\n"
                "    def persist_label(self):\n"
                "        return 3\n\n"
                "def main():\n"
                "    return LabelPrinter().make() + OtherStore().persist_label()\n",
                encoding="utf-8",
            )
            # 4. JS `api.persist_label(` must not keep Python LabelPrinter.persist_label alive
            (proj / "web" / "client.ts").write_text(
                "export function send(api: any) { return api.persist_label(); }\n",
                encoding="utf-8",
            )
            data = load_graph_data(project_root=proj)
            res = query_dead_code_candidates(data, project_root=proj)
            unref = {c["name"] for c in res["unreferenced"]}
            self.assertIn("LabelPrinter.validate", unref)
            self.assertIn("LabelPrinter.persist_label", unref)
            self.assertNotIn("OtherStore.persist_label", unref)

            # 5. Standalone report whose graph sits two levels below the project root: no raw AST dead-code payload
            nested = proj / "out" / "deep"
            nested.mkdir(parents=True)
            graph_src = proj / "mindmap-out" / "code_graph.json"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(cli_main(["build", str(proj), "-o", str(proj / "mindmap-out"), "--no-html"]), 0)
            (nested / "code_graph.json").write_text(graph_src.read_text(encoding="utf-8"), encoding="utf-8")
            (nested / "reviews.json").write_text("[]", encoding="utf-8")
            nested_html = nested / "audit.html"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(cli_main(["report", str(nested / "reviews.json"), "-o", str(nested_html)]), 0)
            self.assertNotIn('"dead_code":{"summary":', nested_html.read_text(encoding="utf-8"))

            # 6. CLI rejects dead_code-only paging flags on other query kinds
            err = io.StringIO()
            with redirect_stdout(io.StringIO()), redirect_stderr(err):
                rc_bad = cli_main(["query", "callers", "main", "-p", str(proj), "--offset", "5"])
            self.assertEqual(rc_bad, 1)
            self.assertIn("only apply to query kind 'dead_code'", err.getvalue())


if __name__ == "__main__":
    unittest.main()
