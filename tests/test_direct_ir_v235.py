from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design.cli import main as cli_main  # noqa: E402
from mindmap_design.config import load_config  # noqa: E402
from mindmap_design.modules import build_modules  # noqa: E402
from mindmap_design.outline import build_mindmap_tree  # noqa: E402
from mindmap_design.render import _asset  # noqa: E402
from mindmap_design.scanner import CodeGraph  # noqa: E402


def run_cli(*argv: str) -> tuple[int, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli_main(list(argv))
    return code, out.getvalue() + err.getvalue()


def _iter_nodes(node):
    yield node
    for ch in node.children:
        yield from _iter_nodes(ch)


class DirectIrV235Tests(unittest.TestCase):
    def test_build_mindmap_tree_preserves_metadata_and_special_chars(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            (proj / "core").mkdir(parents=True)
            (proj / "core" / "worker.py").write_text(
                "class JobRunner:\n"
                "    \"\"\"Coordinates jobs [priority] #critical.\"\"\"\n\n"
                "    def execute(self, job_id: int) -> int:\n"
                "        \"\"\"Run job #42 with [retry] policy.\"\"\"\n"
                "        return job_id\n",
                encoding="utf-8",
            )
            cfg = load_config(proj)
            graph = CodeGraph(cfg).scan()
            modules = build_modules(graph, cfg)
            tree = build_mindmap_tree(graph, modules, cfg)

            nodes = list(_iter_nodes(tree))
            runner = next(n for n in nodes if n.label == "JobRunner")
            execute = next(n for n in nodes if n.label == "execute()")

            self.assertEqual(runner.file, "core/worker.py")
            self.assertEqual(runner.line, 1)
            self.assertEqual(runner.end_line, 6)
            self.assertEqual(runner.symbol_id, "core/worker.py::JobRunner")
            self.assertEqual(runner.module_id, "core")
            self.assertIn("core/worker.py:1", runner.details or "")
            self.assertIn("[priority]", runner.citation or "")
            self.assertIn("#critical", runner.citation or "")

            self.assertEqual(execute.file, "core/worker.py")
            self.assertEqual(execute.line, 4)
            self.assertEqual(execute.end_line, 6)
            self.assertEqual(execute.symbol_id, "core/worker.py::JobRunner.execute")
            self.assertIn("core/worker.py:4", execute.details or "")
            self.assertIn("#42", execute.citation or "")
            self.assertIn("[retry]", execute.citation or "")

            payload = asdict(tree)
            self.assertEqual(payload["children"][0]["module_id"], "core")

    def test_cli_build_embeds_structural_ir_while_keeping_mindmap_md(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            (proj / "svc.py").write_text(
                "def process():\n"
                "    \"\"\"Handles [batch] #1.\"\"\"\n"
                "    return 1\n",
                encoding="utf-8",
            )
            out_dir = Path(tmp) / "out"
            rc, out = run_cli("build", str(proj), "-o", str(out_dir))
            self.assertEqual(rc, 0, out)
            self.assertFalse((out_dir / "mindmap.md").exists())
            self.assertFalse((out_dir / "mindmap.html").exists())
            self.assertIn('id="frameReport"', (out_dir / "index.html").read_text(encoding="utf-8"))

            rc_mm, out_mm = run_cli("build", str(proj), "-o", str(out_dir), "--mindmap")
            self.assertEqual(rc_mm, 0, out_mm)
            self.assertTrue((out_dir / "mindmap.md").is_file())
            html = (out_dir / "mindmap.html").read_text(encoding="utf-8")
            self.assertIn("svc.py::process", html)
            self.assertIn('"module_id":', html)

    def test_templates_support_structural_drilldown(self):
        mm = _asset("mindmap_template.html")
        self.assertIn("node.symbol_id", mm)
        self.assertIn("node.module_id", mm)
        self.assertIn("node.file", mm)

        uni = _asset("unified_template.html")
        self.assertIn("msg.module_id", uni)
        self.assertIn("msg.symbol_id", uni)

        arch = _asset("archmap_template.html")
        self.assertIn("msg.module_id", arch)

        flow = _asset("flow_template.html")
        self.assertIn("msg.symbol_id", flow)


if __name__ == "__main__":
    unittest.main()
