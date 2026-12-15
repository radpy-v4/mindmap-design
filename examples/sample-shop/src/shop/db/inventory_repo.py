"""SQLite persistence for inventory and discount coupons."""

from __future__ import annotations

import sqlite3


class InventoryRepository:
    """Tracks available SKU stock and validates discount coupons."""

    def __init__(self, path: str):
        self.conn = sqlite3.connect(path)

    def get_stock(self, sku: str) -> int:
        """Return available stock units for a SKU."""
        row = self.conn.execute("SELECT stock - reserved FROM inventory WHERE sku = ?", (sku,)).fetchone()
        return int(row[0]) if row else 0

    def reserve(self, sku: str, quantity: int) -> bool:
        """Reserve stock units if enough inventory exists."""
        if self.get_stock(sku) < quantity:
            return False
        self.conn.execute("UPDATE inventory SET reserved = reserved + ? WHERE sku = ?", (quantity, sku))
        self.conn.commit()
        return True

    def lookup_coupon(self, code: str) -> float:
        """Return discount percentage (0.0 if inactive or missing)."""
        row = self.conn.execute("SELECT discount_pct FROM coupons WHERE code = ? AND active = 1", (code,)).fetchone()
        return float(row[0]) if row else 0.0
