"""Stock reservation and release helpers."""

from __future__ import annotations

from shop.db.inventory_repo import InventoryRepository


class StockManager:
    """Coordinates SKU stock checks and reservations."""

    def __init__(self, repo: InventoryRepository | None = None):
        self.repo = repo

    def reserve_item(self, sku: str, quantity: int) -> bool:
        """Reserve ``quantity`` units for ``sku`` if stock is available."""
        if quantity <= 0:
            return False
        if self.repo is None:
            return True
        return self.repo.reserve(sku, quantity)

    def discount_for(self, coupon_code: str) -> float:
        """Look up an active coupon discount ratio."""
        if not coupon_code or self.repo is None:
            return 0.0
        return self.repo.lookup_coupon(coupon_code)
