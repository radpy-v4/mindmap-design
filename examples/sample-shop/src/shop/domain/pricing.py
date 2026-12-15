"""Pure pricing rules (no I/O)."""

from shop.domain.models import OrderItem

BULK_THRESHOLD = 10


def calculate_total(items: list[OrderItem]) -> float:
    """Sum the order lines, applying the bulk discount."""
    total = 0.0
    for item in items:
        line = item.quantity * item.unit_price
        if item.quantity >= BULK_THRESHOLD:
            line *= 0.9
        total += line
    return round(total, 2)
