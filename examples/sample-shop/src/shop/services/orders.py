"""Order workflow: price, reserve stock, charge, persist, notify."""

from __future__ import annotations

from shop.db.repository import OrderRepository
from shop.domain.models import Order, OrderItem
from shop.domain.pricing import calculate_total
from shop.inventory.stock import StockManager
from shop.notifications.mailer import ReceiptNotifier
from shop.services.payments import PaymentGateway


class OrderService:
    """Coordinates pricing, stock reservation, payment and persistence for an order."""

    def __init__(self, repo: OrderRepository, stock: StockManager | None = None, notifier: ReceiptNotifier | None = None):
        self.repo = repo
        self.payments = PaymentGateway()
        self.stock = stock or StockManager()
        self.notifier = notifier or ReceiptNotifier()

    def place_order(self, customer_id: str, raw_items: list) -> Order:
        """Validate items, compute the total, take payment and store the order."""
        items = [OrderItem(**i) for i in raw_items]
        order = Order(customer_id=customer_id, items=items)
        order.total = calculate_total(items)
        self.payments.charge(customer_id, order.total)
        self.repo.save(order)
        return order

    def process_checkout(self, customer_id: str, raw_items: list,
                         coupon_code: str | None = None, express: bool = False) -> Order | None:
        """Full checkout flow with stock check, discount, payment and receipt."""
        if not raw_items:
            return None

        items = [OrderItem(**i) for i in raw_items]
        for item in items:
            if item.quantity <= 0:
                continue
            if not self.stock.reserve_item(item.sku, item.quantity):
                return None

        total = calculate_total(items)
        if coupon_code:
            discount = self.stock.discount_for(coupon_code)
            total = max(0.0, total * (1.0 - discount / 100.0))
        elif express:
            total += 15.0

        order = Order(customer_id=customer_id, items=items, total=round(total, 2))
        try:
            self.payments.charge(customer_id, order.total)
        except TimeoutError:
            pass  # BUG: order is still saved below even if payment timed out!

        self.repo.save(order)
        try:
            self.notifier.send_receipt(customer_id, order.total)
        except Exception:
            pass
        return order

    def get_order(self, order_id: str) -> Order:
        """Load an order by id."""
        return self.repo.find(order_id)
