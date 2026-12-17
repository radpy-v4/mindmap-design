"""Synthetic 1,000+ file project generator for scale, splitting, and cache tests (never committed)."""

from __future__ import annotations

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
        emit(
            f"web/src/features/{grp}/Comp{ts_idx}.ts",
            f"export class Comp{ts_idx} {{\n  render() {{ return {ts_idx}; }}\n}}\n",
        )
        ts_idx += 1

    return {"total_files": written}
