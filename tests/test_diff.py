"""Tests for Phase 10: mindmap diff impact analysis, dead-code candidates, and git error handling."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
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

            # Edit compute() in working tree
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


if __name__ == "__main__":
    unittest.main()
