"""Tests for Phase 12a (JS/TS tsconfig alias & barrel re-exports) and Phase 12b (cross-stack bridges)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mindmap_design.autospec import build_arch_spec  # noqa: E402
from mindmap_design.config import load_config  # noqa: E402
from mindmap_design.flow import analyze_project  # noqa: E402
from mindmap_design.modules import build_bridge_edges, build_modules  # noqa: E402
from mindmap_design.query import load_graph_data, query_search  # noqa: E402
from mindmap_design.render import build_archmap  # noqa: E402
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


class TestCrossStackBridges(unittest.TestCase):
    def test_shared_table_and_observational_api_bridges_zero_false_404(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "hybrid"
            (proj / "backend").mkdir(parents=True)
            (proj / "frontend").mkdir(parents=True)
            (proj / "sql").mkdir(parents=True)
            (proj / "sql" / "schema.sql").write_text(
                "CREATE TABLE orders (id INT PRIMARY KEY, total INT);\n",
                encoding="utf-8",
            )
            (proj / "backend" / "orders_api.py").write_text(
                "from fastapi import APIRouter\n"
                'router = APIRouter(prefix="/api")\n\n'
                '@router.get("/orders")\n'
                "def list_orders():\n"
                '    sql = "SELECT id FROM orders"\n'
                "    return sql\n",
                encoding="utf-8",
            )
            (proj / "frontend" / "orders_client.ts").write_text(
                "export async function loadOrders(id: string) {\n"
                '  const sql = "SELECT total FROM orders";\n'
                '  const a = await fetch("/api/orders");\n'
                "  const dyn = await fetch(`/api/dynamic/${id}`);\n"
                '  const ext = await axios.get("/external/unknown");\n'
                "  return [sql, a, dyn, ext];\n"
                "}\n",
                encoding="utf-8",
            )
            (proj / "mindmap.config.json").write_text(
                json.dumps({
                    "modules": [
                        {"id": "backend", "title": "Backend", "include": ["backend/*"]},
                        {"id": "frontend", "title": "Frontend", "include": ["frontend/*"]},
                    ],
                }),
                encoding="utf-8",
            )

            cfg = load_config(proj)
            graph = CodeGraph(cfg).scan()
            mods = build_modules(graph, cfg)
            bridges = build_bridge_edges(graph, mods)

            self.assertEqual(len(bridges["shared_table"]), 1)
            self.assertEqual(bridges["shared_table"][0]["tables"], ["orders"])
            self.assertEqual(len(bridges["api_call"]), 1)
            self.assertEqual(bridges["api_call"][0]["from"], "mod_frontend")
            self.assertEqual(bridges["api_call"][0]["to"], "mod_backend")
            self.assertEqual(bridges["api_call"][0]["confidence"], "exact")
            self.assertIn("GET /api/orders", bridges["api_call"][0]["endpoints"])

            # Zero false 404/orphan flags for dynamic or external URLs
            _, findings = analyze_project(proj, ["backend/orders_api.py"])
            self.assertEqual(findings, [])

            # Balanced table: search returns files from both stacks; route: returns handler + clients
            graph.save(proj / "mindmap-out" / "code_graph.json")
            data = load_graph_data(project_root=proj)
            t_res = query_search(data, "table:orders")
            t_match = t_res["matches"][0]
            self.assertIn("backend/orders_api.py", t_match["files"])
            self.assertIn("frontend/orders_client.ts", t_match["files"])
            self.assertIn("backend", t_match["files_by_module"])
            self.assertIn("frontend", t_match["files_by_module"])

            r_res = query_search(data, "route:/api/orders")
            r_match = r_res["matches"][0]
            self.assertEqual(r_match["label"], "GET /api/orders")
            self.assertEqual(len(r_match["clients"]), 1)
            self.assertEqual(r_match["clients"][0]["file"], "frontend/orders_client.ts")
            self.assertEqual(r_match["clients"][0]["confidence"], "exact")

            # Archmap HTML embeds toggle layers (hidden by default)
            spec = build_arch_spec(graph, mods, cfg)
            html_path = build_archmap(spec, proj / "mindmap-out" / "architecture.html")
            html = html_path.read_text(encoding="utf-8")
            self.assertIn('id="bridgeTableLayer"', html)
            self.assertIn('id="bridgeApiLayer"', html)
            self.assertIn("toggleBridgeTable", html)
            self.assertIn("toggleBridgeApi", html)

    def test_cross_file_express_app_use_prefix_propagation(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "express_app"
            (proj / "src" / "routes").mkdir(parents=True)
            (proj / "src" / "client").mkdir(parents=True)
            (proj / "src" / "serverApp.ts").write_text(
                'import express from "express";\n'
                'import nobetRouter from "./routes/nobet.routes";\n'
                "const app = express();\n"
                'app.use("/api/nobet", nobetRouter);\n',
                encoding="utf-8",
            )
            (proj / "src" / "routes" / "nobet.routes.ts").write_text(
                'import { Router } from "express";\n'
                "const router = Router();\n"
                'router.get("/personel-nobetleri", (_req, res) => res.json({}));\n'
                "export default router;\n",
                encoding="utf-8",
            )
            (proj / "src" / "client" / "api.ts").write_text(
                'export async function loadRoster() {\n'
                '  return fetch("/api/nobet/personel-nobetleri");\n'
                "}\n",
                encoding="utf-8",
            )
            (proj / "mindmap.config.json").write_text(
                json.dumps({
                    "modules": [
                        {"id": "routes", "title": "Routes", "include": ["src/routes/*", "src/serverApp.ts"]},
                        {"id": "client", "title": "Client", "include": ["src/client/*"]},
                    ],
                }),
                encoding="utf-8",
            )

            cfg = load_config(proj)
            graph_path = proj / "mindmap-out" / "code_graph.json"
            g1 = CodeGraph(cfg).scan()
            routes = [r["route"] for r in g1.files["src/routes/nobet.routes.ts"]["routes"]]
            self.assertEqual(routes, ["GET /api/nobet/personel-nobetleri"])
            mods = build_modules(g1, cfg)
            bridges = build_bridge_edges(g1, mods)
            self.assertEqual(len(bridges["api_call"]), 1)
            self.assertEqual(bridges["api_call"][0]["confidence"], "exact")
            self.assertEqual(bridges["api_call"][0]["endpoints"], ["GET /api/nobet/personel-nobetleri"])
            g1.save(graph_path)

            # Cached rescan must not double-prefix
            g2 = CodeGraph(cfg).scan(cache_path=graph_path)
            self.assertEqual(
                [r["route"] for r in g2.files["src/routes/nobet.routes.ts"]["routes"]],
                ["GET /api/nobet/personel-nobetleri"],
            )
            data = load_graph_data(project_root=proj)
            r_res = query_search(data, "route:nobet")
            self.assertEqual(r_res["matches"][0]["label"], "GET /api/nobet/personel-nobetleri")
            self.assertEqual(r_res["matches"][0]["clients"][0]["file"], "src/client/api.ts")


if __name__ == "__main__":
    unittest.main()
