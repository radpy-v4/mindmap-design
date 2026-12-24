"""Synthetic 1,000+ file project generator for scale, splitting, and cache tests (never committed)."""

from __future__ import annotations

import json
from pathlib import Path


def generate_synthetic_project(root: Path, file_count: int = 1020) -> dict[str, int]:
    """Generate a realistic multi-layer Python + TS project in ``root`` with ``>= file_count`` files."""
    written = 0

    def emit(rel: str, text: str) -> None:
        nonlocal written
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        written += 1

    # 1. SQL schema with foreign keys
    emit(
        "src/app/db/schema.sql",
        "CREATE TABLE customers (id INTEGER PRIMARY KEY, email TEXT);\n"
        "CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER REFERENCES customers(id));\n"
        "CREATE TABLE order_items (id INTEGER PRIMARY KEY, order_id INTEGER REFERENCES orders(id));\n",
    )

    # 2. Cyclic domain modules + core repository
    emit(
        "src/app/db/base_repo.py",
        "class BaseRepo:\n    def save(self, obj):\n        return obj\n",
    )
    emit(
        "src/app/domain/cycle_a.py",
        "from app.domain.cycle_b import helper_b\n\ndef helper_a(x):\n    return helper_b(x)\n",
    )
    emit(
        "src/app/domain/cycle_b.py",
        "from app.domain.cycle_a import helper_a\n\ndef helper_b(x):\n    return x\n",
    )

    # 3. Flat legacy mega-folder (45 files, no subdirectories)
    for i in range(45):
        emit(
            f"src/flat_legacy/mod_{i:02d}.py",
            f"def legacy_fn_{i}(v):\n    return v + {i}\n",
        )

    # 4. Test files (Python + TS)
    for i in range(24):
        emit(
            f"tests/test_svc_{i:02d}.py",
            f"from app.services.s0.svc_0 import Service0\n\ndef test_case_{i}():\n    return True\n",
        )
    for i in range(8):
        emit(
            f"web/src/components/Panel{i}.test.ts",
            f"export function runTest{i}() {{ return {i}; }}\n",
        )

    # 4b. Realistic cross-stack checkout, FastAPI routes, and TypeScript API client
    emit(
        "src/app/services/checkout_pipeline.py",
        '"""Enterprise checkout orchestration with stock reservation and payment capture."""\n\n'
        "from app.db.base_repo import BaseRepo\n\n\n"
        "class CheckoutPipeline:\n"
        "    def __init__(self, repo: BaseRepo):\n"
        "        self.repo = repo\n\n"
        "    def _charge_gateway(self, customer_id: str, total: float) -> bool:\n"
        "        return total > 0 and bool(customer_id)\n\n"
        "    def _emit_receipt(self, customer_id: str, total: float) -> None:\n"
        "        _ = (customer_id, total)\n\n"
        "    def execute_checkout(self, customer_id: str, items: list, coupon: str | None = None, express: bool = False):\n"
        '        """Run full checkout with pricing, payment, and order persistence."""\n'
        "        if not items:\n"
        "            return None\n"
        "        subtotal = 0.0\n"
        "        for item in items:\n"
        '            if item.get("qty", 0) <= 0:\n'
        "                continue\n"
        '            subtotal += item.get("price", 0.0) * item["qty"]\n'
        '        if coupon == "VIP20":\n'
        "            subtotal *= 0.80\n"
        "        elif express:\n"
        "            subtotal += 12.50\n"
        '        order = {"customer": customer_id, "total": round(subtotal, 2), "sql": "INSERT INTO orders (customer_id) VALUES (?)"}\n'
        '        _line_sql = "INSERT INTO order_items (order_id) VALUES (?)"\n'
        "        try:\n"
        '            self._charge_gateway(customer_id, order["total"])\n'
        "        except TimeoutError:\n"
        "            pass  # BUG: order is still persisted below after payment timeout!\n"
        "        self.repo.save(order)\n"
        "        try:\n"
        '            self._emit_receipt(customer_id, order["total"])\n'
        "        except Exception:\n"
        "            pass\n"
        "        return order\n",
    )
    emit(
        "src/app/api/orders_api.py",
        "from fastapi import APIRouter\n"
        "from app.db.base_repo import BaseRepo\n"
        "from app.services.checkout_pipeline import CheckoutPipeline\n\n"
        'router = APIRouter(prefix="/api")\n\n\n'
        '@router.post("/orders")\n'
        "def post_order(customer_id: str, items: list):\n"
        "    return CheckoutPipeline(BaseRepo()).execute_checkout(customer_id, items)\n\n\n"
        '@router.get("/orders/{order_id}")\n'
        "def get_order(order_id: int):\n"
        '    return {"sql": "SELECT * FROM orders WHERE id = ?", "id": order_id}\n',
    )
    emit(
        "src/app/api/customers_api.py",
        "from fastapi import APIRouter\n\n"
        'router = APIRouter(prefix="/api")\n\n\n'
        '@router.get("/customers")\n'
        "def list_customers():\n"
        '    return {"sql": "SELECT * FROM customers"}\n',
    )
    emit(
        "web/src/api/client.ts",
        "export async function submitOrder() {\n"
        '  return fetch("/api/orders", { method: "POST" });\n'
        "}\n\n"
        "export async function listCustomers() {\n"
        '  return fetch("/api/customers");\n'
        "}\n",
    )

    # 5. Multi-level Python packages (each subpackage <= 20 files, total > 40 under parent)
    sub_idx = 0
    while written < file_count - 40:
        pkg = f"s{sub_idx // 15}"
        emit(
            f"src/app/services/{pkg}/svc_{sub_idx}.py",
            f"from app.db.base_repo import BaseRepo as Repo\n\n"
            f"class Service{sub_idx}:\n"
            f"    def __init__(self, repo: Repo):\n"
            f"        self.repo = repo\n"
            f"    def validate(self, item):\n"
            f"        return bool(item)\n"
            f"    def run(self, item):\n"
            f"        if not self.validate(item):\n"
            f"            return None\n"
            f"        saved = self.repo.save(item)\n"
            f"        self.repo.save(saved)\n"
            f"        return saved\n",
        )
        sub_idx += 1

    # 6. TypeScript components & API routes until file_count is reached
    ts_idx = 0
    while written < file_count:
        grp = f"g{ts_idx // 15}"
        if ts_idx == 0:
            code = (
                'import { submitOrder } from "../../api/client";\n\n'
                f"export class Comp{ts_idx} {{\n"
                "  render() { return submitOrder(); }\n"
                "}\n"
            )
        else:
            code = f"export class Comp{ts_idx} {{\n  render() {{ return {ts_idx}; }}\n}}\n"
        emit(f"web/src/features/{grp}/Comp{ts_idx}.ts", code)
        ts_idx += 1

    return {"total_files": written}


def write_synthetic_reviews(path: Path) -> Path:
    """Write grounded AI review verdicts (plus one AI ghost) matching the synthetic fixture."""
    reviews = [
        {
            "code": "SYN-00",
            "target": "BaseRepo.save",
            "file": "src/app/db/base_repo.py",
            "line": 2,
            "verdict": "risk",
            "phase": 1,
            "title": "Core BaseRepo.save hub persists unvalidated payloads across 900+ dependents",
            "explanation": "BaseRepo.save accepts empty or non-dict payloads without validation, propagating silent data corruption across every downstream service module.",
            "suggestion": "Enforce non-empty mapping validation in BaseRepo.save before updating downstream checkout callers.",
            "before": "    def save(self, obj):\n        return obj",
            "after": "    def save(self, obj: dict) -> dict:\n        if not obj:\n            raise ValueError(\"Cannot persist empty payload\")\n        return obj",
        },
        {
            "code": "SYN-01",
            "target": "CheckoutPipeline.execute_checkout",
            "file": "src/app/services/checkout_pipeline.py",
            "line": 31,
            "verdict": "bug",
            "phase": 2,
            "depends_on": ["SYN-00"],
            "title": "Payment TimeoutError swallowed before repo.save()",
            "explanation": "TimeoutError is caught with pass, so unpaid orders are persisted downstream.",
            "suggestion": "Abort checkout and raise or mark order pending_payment on TimeoutError.",
            "before": '        try:\n            self._charge_gateway(customer_id, order["total"])\n        except TimeoutError:\n            pass',
            "after": '        try:\n            self._charge_gateway(customer_id, order["total"])\n        except TimeoutError as exc:\n            raise RuntimeError("Payment timed out") from exc',
        },
        {
            "code": "SYN-02",
            "target": "CheckoutPipeline.execute_checkout",
            "file": "src/app/services/checkout_pipeline.py",
            "line": 36,
            "verdict": "risk",
            "phase": 2,
            "title": "Broad except Exception: pass on receipt emission",
            "explanation": "Receipt failures are silently dropped without structured warning logs.",
            "suggestion": "Log warning with order context so failed receipts can be retried.",
            "before": '        try:\n            self._emit_receipt(customer_id, order["total"])\n        except Exception:\n            pass',
        },
        {
            "code": "SYN-03",
            "target": "CheckoutPipeline.execute_checkout",
            "file": "src/app/services/checkout_pipeline.py",
            "line": 19,
            "verdict": "ok",
            "title": "Intentional None return on empty cart",
            "explanation": "Early None return avoids charging or persisting an empty order.",
            "suggestion": "No fix needed.",
        },
        {
            "code": "SYN-04",
            "target": "post_order",
            "file": "src/app/api/orders_api.py",
            "line": 9,
            "verdict": "gap",
            "kind": "ghost",
            "title": "Missing idempotency key on POST /api/orders",
            "explanation": "Retrying POST /api/orders after a timeout can double-charge the customer.",
            "suggestion": "Require an Idempotency-Key header and deduplicate requests before CheckoutPipeline.",
        },
        {
            "code": "SYN-05",
            "target": "post_order",
            "file": "src/app/api/orders_api.py",
            "line": 9,
            "verdict": "risk",
            "phase": 3,
            "depends_on": ["SYN-01"],
            "title": "Unmapped RuntimeError on POST /api/orders leaks 500 instead of 504 Gateway Timeout",
            "explanation": "Once CheckoutPipeline raises on payment timeout (SYN-01), post_order lets unhandled exceptions bubble as generic 500 errors without translating payment timeouts.",
            "suggestion": "Catch payment timeout errors in post_order (after SYN-01 is fixed) and return HTTP 504.",
            "before": "def post_order(customer_id: str, items: list):\n    return CheckoutPipeline(BaseRepo()).execute_checkout(customer_id, items)",
        },
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(reviews, indent=2), encoding="utf-8")
    return path
