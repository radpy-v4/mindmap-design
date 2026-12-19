"""Tests for Phase 12a (JS/TS tsconfig alias & barrel re-exports) and Phase 12b (cross-stack bridges)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mindmap_design.config import load_config  # noqa: E402
from mindmap_design.scanner import CodeGraph  # noqa: E402


class TestJsTsResolver(unittest.TestCase):
    def test_tsconfig_paths_with_comments_and_barrel_reexports(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "web"
            (proj / "src" / "components").mkdir(parents=True)
            (proj / "src" / "pages").mkdir(parents=True)
            (proj / "tsconfig.json").write_text(
                "{\n"
                "  // line comment\n"
                "  /* block\n"
                "     comment */\n"
                '  "compilerOptions": {\n'
                '    "baseUrl": ".",\n'
                '    "paths": {\n'
                '      "@components/*": ["src/components/*"],\n'
                "    },\n"
                "  },\n"
                "}\n",
                encoding="utf-8",
            )
            (proj / "src" / "components" / "Button.tsx").write_text(
                "export function Button() { return null; }\n", encoding="utf-8"
            )
            (proj / "src" / "components" / "index.ts").write_text(
                'export { Button } from "./Button";\n', encoding="utf-8"
            )
            (proj / "src" / "pages" / "Home.tsx").write_text(
                'import { Button } from "@components/index";\n'
                'export function Home() { return Button(); }\n',
                encoding="utf-8",
            )

            cfg = load_config(proj)
            graph = CodeGraph(cfg).scan()
            self.assertIn(("src/pages/Home.tsx", "src/components/index.ts"), graph.edges)
            self.assertIn(("src/pages/Home.tsx", "src/components/Button.tsx"), graph.edges)
            self.assertIn(("src/components/index.ts", "src/components/Button.tsx"), graph.edges)

    def test_corrupt_tsconfig_and_circular_barrel_do_not_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "broken"
            (proj / "src").mkdir(parents=True)
            (proj / "tsconfig.json").write_text("{ invalid jsonc !!!", encoding="utf-8")
            (proj / "src" / "a.ts").write_text('export * from "./b";\n', encoding="utf-8")
            (proj / "src" / "b.ts").write_text('export * from "./a";\n', encoding="utf-8")
            (proj / "src" / "app.ts").write_text('import "./a";\n', encoding="utf-8")

            cfg = load_config(proj)
            graph = CodeGraph(cfg).scan()
            self.assertIn(("src/app.ts", "src/a.ts"), graph.edges)
            self.assertIn(("src/app.ts", "src/b.ts"), graph.edges)


if __name__ == "__main__":
    unittest.main()
