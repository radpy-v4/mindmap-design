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
from mindmap_design.modules import find_scc_cycles  # noqa: E402


def run_cli(*argv: str) -> tuple[int, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli_main(list(argv))
    return code, out.getvalue() + err.getvalue()


class CyclesAndDiffArchV234Tests(unittest.TestCase):
    def test_find_scc_cycles_deterministic_and_iterative(self):
        # 3-node cycle + self-loop + acyclic branch
        edges = [
            ("c", "a"), ("b", "c"), ("a", "b"),
            ("solo", "solo"),
            ("x", "y"), ("y", "z"),
        ]
        cycles = find_scc_cycles(edges)
        self.assertEqual(cycles, [["a", "b", "c"], ["solo"]])

        # Acyclic diamond graph
        self.assertEqual(find_scc_cycles([("a", "b"), ("a", "c"), ("b", "d"), ("c", "d")]), [])

        # Deep linear chain of 1500 nodes must not hit RecursionError
        deep = [(f"n{i}", f"n{i + 1}") for i in range(1500)]
        self.assertEqual(find_scc_cycles(deep), [])

    def test_python_and_typescript_cycles_reported_deterministically(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            (proj / "mod_a").mkdir(parents=True)
            (proj / "mod_b").mkdir(parents=True)
            (proj / "mod_a" / "a.py").write_text("from mod_b import b\n", encoding="utf-8")
            (proj / "mod_b" / "b.py").write_text("from mod_a import a\n", encoding="utf-8")
            (proj / "mod_a" / "x.ts").write_text("import { y } from '../mod_b/y';\n", encoding="utf-8")
            (proj / "mod_b" / "y.ts").write_text("import { x } from '../mod_a/x';\n", encoding="utf-8")

            out_dir = Path(tmp) / "out"
            rc, stdout = run_cli("build", str(proj), "-o", str(out_dir), "--docs", "--cache", "--lang", "tr")
            self.assertEqual(rc, 0, stdout)
            self.assertIn("Import cycles", stdout)

            docs_readme = (out_dir / "docs" / "README.md").read_text(encoding="utf-8")
            self.assertIn("Döngüsel Bağımlılıklar", docs_readme)
            self.assertIn("mod_a/a.py -> mod_b/b.py -> mod_a/a.py", docs_readme)
            self.assertIn("mod_a/x.ts -> mod_b/y.ts -> mod_a/x.ts", docs_readme)

            sf_md = (out_dir / "static_findings.md").read_text(encoding="utf-8")
            self.assertIn("Tarjan SCC", sf_md)
            self.assertIn("mod_a/a.py -> mod_b/b.py -> mod_a/a.py", sf_md)

    def test_clean_acyclic_project_omits_cycle_sections(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            (proj / "a.py").write_text("import b\ndef fa():\n    return b.fb()\n", encoding="utf-8")
            (proj / "b.py").write_text("def fb():\n    return 1\n", encoding="utf-8")
            out_dir = Path(tmp) / "out"
            rc, stdout = run_cli("build", str(proj), "-o", str(out_dir), "--docs", "--cache")
            self.assertEqual(rc, 0, stdout)
            self.assertNotIn("Import cycles", stdout)
            self.assertNotIn("Circular Dependencies", (out_dir / "docs" / "README.md").read_text(encoding="utf-8"))
            self.assertNotIn("Circular Dependencies", (out_dir / "static_findings.md").read_text(encoding="utf-8"))

    def test_diff_arch_detects_regression_and_resolution(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            base_proj = Path(tmp) / "base_proj"
            reg_proj = Path(tmp) / "reg_proj"
            base_proj.mkdir()
            reg_proj.mkdir()

            # Baseline: acyclic and clean
            (base_proj / "a.py").write_text("import b\ndef fa():\n    return b.fb()\n", encoding="utf-8")
            (base_proj / "b.py").write_text("def fb():\n    return 1\n", encoding="utf-8")

            # Regressed: introduces cycle + swallowed exception
            (reg_proj / "a.py").write_text(
                "import b\ndef fa():\n    try:\n        return b.fb()\n    except Exception:\n        pass\n",
                encoding="utf-8",
            )
            (reg_proj / "b.py").write_text("import a\ndef fb():\n    return 1\n", encoding="utf-8")

            base_out = Path(tmp) / "base_out"
            reg_out = Path(tmp) / "reg_out"
            self.assertEqual(run_cli("build", str(base_proj), "-o", str(base_out), "--cache")[0], 0)
            self.assertEqual(run_cli("build", str(reg_proj), "-o", str(reg_out), "--cache")[0], 0)

            rc_reg, out_json = run_cli("diff-arch", str(base_out), str(reg_out), "--json", "--fail-on-regression")
            self.assertEqual(rc_reg, 1)
            diff = json.loads(out_json)
            self.assertTrue(diff["has_regression"])
            self.assertEqual(diff["deltas"]["file_cycle_count"], 1)
            self.assertEqual(diff["new_file_cycles"], [["a.py", "b.py"]])
            self.assertGreaterEqual(diff["deltas"]["bug_risk_findings"], 1)

            rc_tr, out_tr = run_cli("diff-arch", str(base_out), str(reg_out), "--lang", "tr")
            self.assertEqual(rc_tr, 0)
            self.assertIn("GERİLEME", out_tr)
            self.assertIn("Yeni dosya döngüleri", out_tr)

            # Reverse direction: cycle & risk resolved -> exit 0 even with --fail-on-regression
            rc_fix, out_fix = run_cli("diff-arch", str(reg_out), str(base_out), "--json", "--fail-on-regression")
            self.assertEqual(rc_fix, 0, out_fix)
            fix_diff = json.loads(out_fix)
            self.assertFalse(fix_diff["has_regression"])
            self.assertEqual(fix_diff["resolved_file_cycles"], [["a.py", "b.py"]])


if __name__ == "__main__":
    unittest.main()
