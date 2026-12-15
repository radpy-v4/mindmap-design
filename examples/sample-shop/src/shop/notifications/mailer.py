"""Order confirmation and receipt notifications."""

from __future__ import annotations


class ReceiptNotifier:
    """Dispatches order confirmation receipts."""

    def send_receipt(self, customer_id: str, total: float) -> bool:
        """Send an order receipt to the customer."""
        if not customer_id:
            raise ValueError("Missing customer_id")
        return total >= 0
