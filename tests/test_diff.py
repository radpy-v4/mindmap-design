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

        # 5. Self-audit on mindmap-design itself: 0 unreferenced and 0 test_only dead symbols!
        self_data = load_graph_data(project_root=ROOT)
        self_dc = query_dead_code_candidates(self_data, project_root=ROOT)
        self.assertEqual(self_dc["unreferenced"], [])
        self.assertEqual(self_dc["test_only"], [])
        self.assertGreaterEqual(len(self_dc["dynamic_callbacks"]), 25)


if __name__ == "__main__":
    unittest.main()
