"""Tests for Phase 11: import line tracking, forbid_deps / allowed_deps, and CI exit codes."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mindmap_design.cli import main as cli_main  # noqa: E402
from mindmap_design.config import ConfigError, load_config  # noqa: E402
from mindmap_design.modules import build_modules, check_arch_rules  # noqa: E402
from mindmap_design.scanner import CodeGraph  # noqa: E402


class TestArchRules(unittest.TestCase):
    def _make_layered_project(self, root: Path, config_extra: dict | None = None) -> None:
        (root / "domain").mkdir(parents=True, exist_ok=True)
        (root / "presentation").mkdir(parents=True, exist_ok=True)
        (root / "persistence").mkdir(parents=True, exist_ok=True)
        (root / "presentation" / "views.py").write_text(
            "def render_view():\n    return 'ok'\n", encoding="utf-8"
        )
        (root / "persistence" / "repo.py").write_text(
            "def save_item():\n    return True\n", encoding="utf-8"
        )
        # Violation on line 3 (import from presentation) and line 4 (import from persistence)
        (root / "domain" / "service.py").write_text(
            "# domain service\n"
            "\n"
            "from presentation.views import render_view\n"
            "from persistence.repo import save_item\n\n"
            "def run():\n"
            "    return render_view(), save_item()\n",
            encoding="utf-8",
        )
        cfg_data = {
            "modules": [
                {"id": "domain", "title": "Domain", "include": ["domain/*"]},
                {"id": "presentation", "title": "Presentation", "include": ["presentation/*"]},
                {"id": "persistence", "title": "Persistence", "include": ["persistence/*"]},
            ],
        }
        if config_extra:
            cfg_data.update(config_extra)
        (root / "mindmap.config.json").write_text(json.dumps(cfg_data), encoding="utf-8")

    def test_import_lines_and_forbid_deps(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            self._make_layered_project(proj, {"forbid_deps": {"domain": ["presentation"]}})
            cfg = load_config(proj)
            graph = CodeGraph(cfg).scan()
            self.assertEqual(graph.edge_lines.get(("domain/service.py", "presentation/views.py")), 3)
            self.assertEqual(graph.edge_lines.get(("domain/service.py", "persistence/repo.py")), 4)

            mods = build_modules(graph, cfg)
            violations = check_arch_rules(graph, mods, cfg)
            self.assertEqual(len(violations), 1)
            v = violations[0]
            self.assertEqual(v["rule"], "forbid_deps")
            self.assertEqual(v["from_id"], "domain")
            self.assertEqual(v["to_id"], "presentation")
            self.assertEqual(v["src_file"], "domain/service.py")
            self.assertEqual(v["line"], 3)

    def test_allowed_deps_and_layer_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            self._make_layered_project(proj, {"allowed_deps": {"domain": ["persistence"]}})
            cfg = load_config(proj)
            graph = CodeGraph(cfg).scan()
            mods = build_modules(graph, cfg)
            violations = check_arch_rules(graph, mods, cfg)
            self.assertEqual(len(violations), 1)
            self.assertEqual(violations[0]["rule"], "allowed_deps")
            self.assertEqual(violations[0]["to_id"], "presentation")

    def test_unknown_module_or_layer_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            self._make_layered_project(proj, {"forbid_deps": {"domain": ["nonexistent_mod"]}})
            with self.assertRaisesRegex(ConfigError, "unknown module or layer"):
                load_config(proj)

    def test_cli_fail_on_arch_violations_and_static_findings(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            self._make_layered_project(proj, {"forbid_deps": {"domain": ["presentation"]}})
            out_dir = proj / "mindmap-out"
            buf_fail = io.StringIO()
            with contextlib.redirect_stdout(buf_fail), contextlib.redirect_stderr(io.StringIO()):
                rc_fail = cli_main(["build", str(proj), "-o", str(out_dir), "--fail-on-arch-violations"])
            self.assertEqual(rc_fail, 1)
            self.assertIn("Arch violations", buf_fail.getvalue())

            sf_md = (out_dir / "static_findings.md").read_text(encoding="utf-8")
            self.assertIn("Architectural Rule Violations", sf_md)
            self.assertIn("domain/service.py:3", sf_md)
            sf_json = json.loads((out_dir / "static_findings.json").read_text(encoding="utf-8"))
            self.assertEqual(len(sf_json["arch_violations"]), 1)
            self.assertEqual(sf_json["arch_violations"][0]["line"], 3)

            # Without violations -> exit 0
            self._make_layered_project(proj, {"forbid_deps": {"presentation": ["domain"]}})
            buf_ok = io.StringIO()
            with contextlib.redirect_stdout(buf_ok), contextlib.redirect_stderr(io.StringIO()):
                rc_ok = cli_main(["build", str(proj), "-o", str(out_dir), "--fail-on-arch-violations"])
            self.assertEqual(rc_ok, 0)
            self.assertIn("Scanned", buf_ok.getvalue())


if __name__ == "__main__":
    unittest.main()
