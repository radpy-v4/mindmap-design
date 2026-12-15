"""Order workflow: price, charge, persist."""

from shop.db.repository import OrderRepository
from shop.domain.models import Order, OrderItem
from shop.domain.pricing import calculate_total
from shop.services.payments import PaymentGateway


class OrderService:
    """Coordinates pricing, payment and persistence for an order."""

    def __init__(self, repo: OrderRepository):
        self.repo = repo
        self.payments = PaymentGateway()

    def place_order(self, customer_id: str, raw_items: list) -> Order:
        """Validate items, compute the total, take payment and store the order."""
        items = [OrderItem(**i) for i in raw_items]
        order = Order(customer_id=customer_id, items=items)
        order.total = calculate_total(items)
        self.payments.charge(customer_id, order.total)
        self.repo.save(order)
        return order

    def get_order(self, order_id: str) -> Order:
        """Load an order by id."""
        return self.repo.find(order_id)
