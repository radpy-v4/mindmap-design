from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mindmap_design.autospec import build_arch_spec  # noqa: E402
from mindmap_design.cli import main as cli_main  # noqa: E402
from mindmap_design.config import Config  # noqa: E402
from mindmap_design.diagnostics import run_audit  # noqa: E402
from mindmap_design.modules import build_modules  # noqa: E402
from mindmap_design.scanner import CodeGraph  # noqa: E402


def _write_files(base: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        target = base / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


class ZeroConfigArchetypesTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_fastapi_react_zero_config(self) -> None:
        proj = self.root / "fastapi_react"
        _write_files(
            proj,
            {
                "backend/app/routes.py": (
                    "from fastapi import APIRouter\n"
                    "from .service import create_order\n"
                    "router = APIRouter(prefix='/api')\n"
                    "@router.post('/orders')\n"
                    "def post_order():\n"
                    "    return create_order()\n"
                ),
                "backend/app/service.py": (
                    "from .models import Order\n"
                    "def create_order():\n"
                    "    return {'ok': True, 'order': Order.__name__}\n"
                ),
                "backend/app/models.py": (
                    "class Order:\n"
                    "    pass\n"
                ),
                "frontend/src/api.ts": (
                    "export async function submitOrder() {\n"
                    "  return fetch('/api/orders', { method: 'POST' });\n"
                    "}\n"
                ),
                "frontend/src/App.tsx": (
                    "import { submitOrder } from './api';\n"
                    "export function App() { return submitOrder(); }\n"
                ),
                "frontend/src/Cart.tsx": (
                    "import { submitOrder } from './api';\n"
                    "export function Cart() { return submitOrder(); }\n"
                ),
            },
        )
        cfg = Config(root=proj, name="FastAPI React")
        graph = CodeGraph(cfg).scan()
        mods = build_modules(graph, cfg)
        spec = build_arch_spec(graph, mods, cfg)

        self.assertGreaterEqual(len(graph.files), 6)
        self.assertGreaterEqual(len(mods), 2)
        route_paths = {
            r.get("route", "")
            for f in graph.files.values()
            for r in f.get("routes", [])
        }
        self.assertTrue(any("/api/orders" in p for p in route_paths), f"Expected /api/orders in {route_paths}")
        api_edges = spec.get("bridges", {}).get("api_call", [])
        self.assertGreaterEqual(len(api_edges), 1)

    def test_django_app_zero_config_and_tests_py(self) -> None:
        proj = self.root / "django_app"
        _write_files(
            proj,
            {
                "apps/orders/models.py": "class Order:\n    pass\n",
                "apps/orders/views.py": (
                    "from .models import Order\n"
                    "def order_list(request):\n"
                    "    return Order()\n"
                ),
                "apps/orders/tests.py": (
                    "from .models import Order\n"
                    "def test_order():\n"
                    "    assert Order is not None\n"
                ),
                "apps/billing/models.py": "class Invoice:\n    pass\n",
                "apps/billing/views.py": (
                    "from .models import Invoice\n"
                    "def invoice_list(request):\n"
                    "    return Invoice()\n"
                ),
            },
        )
        cfg = Config(root=proj)
        graph = CodeGraph(cfg).scan()
        tests_meta = graph.files["apps/orders/tests.py"]
        self.assertEqual(tests_meta.get("role"), "test", "Django tests.py should be flagged role='test'")

        mods = build_modules(graph, cfg)
        diag = run_audit(
            {"files": graph.files, "edges": [[a, b, w] for (a, b), w in graph.edges.items()]},
            mods,
        )
        self.assertIn("summary", diag)
        self.assertIn("acyclic_module_ratio", diag["summary"])
        self.assertGreaterEqual(diag["summary"]["module_count"], 2)
        self.assertGreaterEqual(len(mods), 2)

    def test_flask_blueprint_zero_config(self) -> None:
        proj = self.root / "flask_app"
        _write_files(
            proj,
            {
                "app/__init__.py": (
                    "from flask import Flask\n"
                    "from .auth.routes import auth_bp\n"
                    "def create_app():\n"
                    "    app = Flask(__name__)\n"
                    "    app.register_blueprint(auth_bp)\n"
                    "    return app\n"
                ),
                "app/auth/routes.py": (
                    "from flask import Blueprint\n"
                    "from .service import verify_user\n"
                    "auth_bp = Blueprint('auth', __name__, url_prefix='/auth')\n"
                    "@auth_bp.route('/login', methods=['POST'])\n"
                    "def login():\n"
                    "    return verify_user()\n"
                ),
                "app/auth/service.py": (
                    "def verify_user():\n"
                    "    return {'ok': True}\n"
                ),
                "app/orders/routes.py": (
                    "from flask import Blueprint\n"
                    "from .repo import fetch_orders\n"
                    "orders_bp = Blueprint('orders', __name__, url_prefix='/orders')\n"
                    "@orders_bp.route('/list', methods=['GET'])\n"
                    "def list_orders():\n"
                    "    return fetch_orders(None)\n"
                ),
                "app/orders/repo.py": (
                    "def fetch_orders(conn):\n"
                    "    return conn.execute('SELECT * FROM orders')\n"
                ),
            },
        )
        cfg = Config(root=proj)
        graph = CodeGraph(cfg).scan()
        route_paths = {
            r.get("route", "")
            for f in graph.files.values()
            for r in f.get("routes", [])
        }
        self.assertTrue(any("login" in p for p in route_paths), f"Expected login route in {route_paths}")
        mods = build_modules(graph, cfg)
        self.assertGreaterEqual(len(mods), 2)

    def test_data_science_cli_zero_config_build(self) -> None:
        proj = self.root / "ds_cli"
        _write_files(
            proj,
            {
                "src/pipeline/ingest.py": (
                    "def load_rows(path: str) -> list[dict]:\n"
                    "    return [{'id': 1}]\n"
                ),
                "src/pipeline/train.py": (
                    "from .ingest import load_rows\n"
                    "def fit_model(path: str) -> int:\n"
                    "    rows = load_rows(path)\n"
                    "    return len(rows)\n"
                ),
                "src/cli.py": (
                    "from .pipeline.train import fit_model\n"
                    "def main() -> int:\n"
                    "    return fit_model('data.csv')\n"
                ),
                "tests/test_pipeline.py": (
                    "from src.pipeline.train import fit_model\n"
                    "def test_fit():\n"
                    "    assert fit_model('x') == 1\n"
                ),
            },
        )
        out = self.root / "ds_out"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            rc = cli_main(["build", str(proj), "-o", str(out), "--name", "DS CLI"])
        self.assertEqual(rc, 0)
        self.assertIn("Scanned", buf.getvalue())
        self.assertTrue((out / "index.html").is_file())
        self.assertTrue((out / "architecture.html").is_file())
        self.assertFalse((out / "mindmap.html").exists())


if __name__ == "__main__":
    unittest.main()
