"""Regression tests for custom ``cfg.layers`` ordering in ``build_arch_spec`` (roadmap A7)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design.autospec import build_arch_spec  # noqa: E402
from mindmap_design.config import load_config  # noqa: E402
from mindmap_design.modules import build_modules  # noqa: E402
from mindmap_design.scanner import CodeGraph  # noqa: E402


def _write_project(root: Path, files: dict[str, str], config_obj: dict | None = None) -> None:
    for rel, content in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    if config_obj is not None:
        (root / "mindmap.config.json").write_text(json.dumps(config_obj), encoding="utf-8")


class CustomLayerOrderTests(unittest.TestCase):
    def test_custom_layers_preserve_declared_config_order_not_module_encounter_order(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            # Alphabetical / configured module order is storage -> engine -> gateway -> misc,
            # while declared layers order is gateway -> engine -> storage (plus unmatched 'other' last).
            _write_project(
                proj,
                {
                    "a_storage/db.py": "class Store:\n    pass\n",
                    "b_engine/core.py": "from a_storage.db import Store\nclass Engine:\n    pass\n",
                    "c_gateway/http.py": "from b_engine.core import Engine\ndef handle():\n    return Engine()\n",
                    "z_misc/extra.py": "X = 1\n",
                },
                {
                    "modules": [
                        {"id": "storage", "title": "Storage", "include": ["a_storage/*"]},
                        {"id": "engine", "title": "Engine", "include": ["b_engine/*"]},
                        {"id": "gateway", "title": "Gateway", "include": ["c_gateway/*"]},
                        {"id": "misc", "title": "Misc", "include": ["z_misc/*"]},
                    ],
                    "layers": [
                        {"id": "gateway_layer", "name": "1. Edge Gateway", "match": ["c_gateway/*"]},
                        {"id": "engine_layer", "name": "2. Core Engine", "match": ["b_engine/*"]},
                        {"id": "storage_layer", "name": "3. Storage", "match": ["a_storage/*"]},
                    ],
                },
            )
            cfg = load_config(proj)
            graph = CodeGraph(cfg).scan()
            modules = build_modules(graph, cfg)
            spec = build_arch_spec(graph, modules, cfg)
            zone_ids = [z["id"] for z in spec["zones"]]
            self.assertEqual(zone_ids, ["gateway_layer", "engine_layer", "storage_layer", "other"])

    def test_custom_layers_override_builtin_id_ordering_when_reusing_standard_ids(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            # Built-in default order puts presentation before domain,
            # but user explicitly declared domain first in mindmap.config.json.
            _write_project(
                proj,
                {
                    "ui/views.py": "def view():\n    return 'ok'\n",
                    "core/domain.py": "class Entity:\n    pass\n",
                },
                {
                    "modules": [
                        {"id": "ui", "title": "UI", "include": ["ui/*"]},
                        {"id": "core", "title": "Core", "include": ["core/*"]},
                    ],
                    "layers": [
                        {"id": "domain", "name": "Core First", "match": ["core/*"]},
                        {"id": "presentation", "name": "UI Second", "match": ["ui/*"]},
                    ],
                },
            )
            cfg = load_config(proj)
            graph = CodeGraph(cfg).scan()
            modules = build_modules(graph, cfg)
            spec = build_arch_spec(graph, modules, cfg)
            self.assertEqual([z["id"] for z in spec["zones"]], ["domain", "presentation"])

    def test_default_layer_order_unchanged_without_custom_layers(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            proj = Path(tmp)
            _write_project(
                proj,
                {
                    "db/repo.py": "class Repo:\n    pass\n",
                    "domain/model.py": "class Model:\n    pass\n",
                    "services/svc.py": "class Svc:\n    pass\n",
                    "ui/page.py": "def render():\n    return 1\n",
                },
                {
                    "modules": [
                        {"id": "db", "title": "DB", "include": ["db/*"]},
                        {"id": "domain", "title": "Domain", "include": ["domain/*"]},
                        {"id": "services", "title": "Services", "include": ["services/*"]},
                        {"id": "ui", "title": "UI", "include": ["ui/*"]},
                    ],
                },
            )
            cfg = load_config(proj)
            graph = CodeGraph(cfg).scan()
            modules = build_modules(graph, cfg)
            spec = build_arch_spec(graph, modules, cfg)
            self.assertEqual([z["id"] for z in spec["zones"]], ["presentation", "application", "domain", "persistence"])


if __name__ == "__main__":
    unittest.main()
