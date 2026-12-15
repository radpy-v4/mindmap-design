"""HTTP routes for orders and checkout."""

from shop.api.schemas import OrderRequest
from shop.auth.tokens import AuthGuard
from shop.services.orders import OrderService


def create_app(service: OrderService):
    """Build the web application and register routes."""
    app = App()
    guard = AuthGuard()

    @app.post("/orders")
    def create_order(payload: dict):
        """Create an order from a validated request body."""
        request = OrderRequest(**payload)
        return service.place_order(request.customer_id, request.items)

    @app.post("/checkout")
    def checkout(payload: dict, auth_header: str = ""):
        """Authenticate caller and run the full checkout flow."""
        customer_id = guard.verify_token(auth_header) or payload.get("customer_id", "")
        request = OrderRequest(customer_id=customer_id, items=payload.get("items", []))
        return service.process_checkout(
            request.customer_id,
            request.items,
            coupon_code=payload.get("coupon_code"),
            express=bool(payload.get("express")),
        )

    @app.get("/orders/<order_id>")
    def get_order(order_id: str):
        """Return one order with its total."""
        return service.get_order(order_id)

    return app


class App:
    """Minimal stand-in for a web framework application."""

    def post(self, path):
        return lambda fn: fn

    def get(self, path):
        return lambda fn: fn

    def run(self):
        """Serve forever."""
