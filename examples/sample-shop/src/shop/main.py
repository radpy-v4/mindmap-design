"""Application entry point: wires the API to the services."""

from shop.api.routes import create_app
from shop.db.repository import OrderRepository
from shop.services.orders import OrderService


def main() -> None:
    """Start the HTTP server."""
    repo = OrderRepository("shop.db")
    app = create_app(OrderService(repo))
    app.run()


if __name__ == "__main__":
    main()
