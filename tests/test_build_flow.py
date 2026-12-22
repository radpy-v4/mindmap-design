"""Default build flow tests (roadmap A2 + A3 + A4)."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design.cli import main as cli_main  # noqa: E402
from mindmap_design.config import Config, load_config  # noqa: E402
from mindmap_design.scanner import CodeGraph  # noqa: E402


def _write(base: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


def _run(argv: list[str]) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
        code = cli_main(argv)
    return code, buf.getvalue()


PROJECT = {
    "app/core.py": "def core():\n    return 1\n",
    "app/api.py": "from app.core import core\n\ndef handler():\n    return core()\n",
    "examples/demo/main.py": "def demo():\n    return 0\n",
    "tests/fixtures/sample.py": "def fixture_fn():\n    return 0\n",
    "third_party/lib.py": "def vendored():\n    return 0\n",
}


class BuildFlowTests(unittest.TestCase):
    def test_build_without_cache_writes_queryable_graph(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            _write(base, PROJECT)
            out = base / "mindmap-out"
            code, _ = _run(["build", str(base), "-o", str(out)])
            self.assertEqual(code, 0)
            self.assertTrue((out / "code_graph.json").is_file())
            self.assertFalse((out / "scan_cache.json").exists())
            code, text = _run(["query", "callers", "core", "-g", str(out / "code_graph.json")])
            self.assertEqual(code, 0)
            self.assertIn("app/api.py", text)

    def test_non_cache_build_removes_stale_scan_cache(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            _write(base, PROJECT)
            out = base / "mindmap-out"
            _run(["build", str(base), "-o", str(out), "--cache"])
            self.assertTrue((out / "scan_cache.json").is_file())
            _run(["build", str(base), "-o", str(out)])
            self.assertFalse((out / "scan_cache.json").exists())

    def test_sample_and_fixture_dirs_are_skipped_and_reported(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            _write(base, PROJECT)
            out = base / "mindmap-out"
            code, text = _run(["build", str(base), "-o", str(out), "--no-html"])
            self.assertEqual(code, 0)
            files = json.loads((out / "code_graph.json").read_text(encoding="utf-8"))["files"]
            self.assertEqual(sorted(files), ["app/api.py", "app/core.py"])
            self.assertIn("Skipped sample/fixture dirs:", text)
            for rel in ("examples", "tests/fixtures", "third_party"):
                self.assertIn(rel, text)

    def test_unexclude_dirs_opts_back_in(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            _write(base, {**PROJECT, "mindmap.config.json": json.dumps({"unexclude_dirs": ["examples"]})})
            g = CodeGraph(load_config(base)).scan()
            self.assertIn("examples/demo/main.py", g.files)
            self.assertNotIn("third_party/lib.py", g.files)

    def test_scanned_root_itself_is_never_excluded(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "examples" / "shop"
            _write(root, {"svc.py": "def svc():\n    return 1\n"})
            g = CodeGraph(Config(root=root)).scan()
            self.assertEqual(list(g.files), ["svc.py"])
            self.assertEqual(g.skipped_noise_dirs, set())

    def test_no_html_writes_graph_and_docs_only(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            _write(base, PROJECT)
            out = base / "mindmap-out"
            code, _ = _run(["build", str(base), "-o", str(out), "--no-html", "--docs"])
            self.assertEqual(code, 0)
            self.assertTrue((out / "code_graph.json").is_file())
            self.assertTrue((out / "docs" / "README.md").is_file())
            for name in ("index.html", "mindmap.html", "architecture.html", "static_findings.md"):
                self.assertFalse((out / name).exists(), name)


if __name__ == "__main__":
    unittest.main()
