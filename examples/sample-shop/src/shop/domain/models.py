"""Core business entities."""

from dataclasses import dataclass, field


@dataclass
class OrderItem:
    """One line of an order."""

    sku: str
    quantity: int
    unit_price: float


@dataclass
class Order:
    """A customer order."""

    customer_id: str
    items: list = field(default_factory=list)
    total: float = 0.0
