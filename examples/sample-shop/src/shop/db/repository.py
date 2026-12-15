"""SQLite persistence for orders."""

import sqlite3

from shop.domain.models import Order


class OrderRepository:
    """Stores and loads orders."""

    def __init__(self, path: str):
        self.conn = sqlite3.connect(path)

    def save(self, order: Order) -> None:
        """Insert the order and its lines."""
        cur = self.conn.execute("INSERT INTO orders (customer_id, total) VALUES (?, ?)", (order.customer_id, order.total))
        for item in order.items:
            self.conn.execute("INSERT INTO order_items (order_id, sku, quantity, unit_price) VALUES (?, ?, ?, ?)",
                              (cur.lastrowid, item.sku, item.quantity, item.unit_price))
        self.conn.commit()

    def find(self, order_id: str) -> Order:
        """Fetch one order."""
        row = self.conn.execute("SELECT customer_id, total FROM orders WHERE id = ?", (order_id,)).fetchone()
        return Order(customer_id=row[0], total=row[1])
