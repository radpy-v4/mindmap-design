"""Payment provider integration."""


class PaymentGateway:
    """Talks to the (fake) payment provider."""

    def charge(self, customer_id: str, amount: float) -> bool:
        """Charge a customer; raises on failure."""
        if amount <= 0:
            raise ValueError("amount must be positive")
        return True
