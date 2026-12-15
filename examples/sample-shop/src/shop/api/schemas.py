"""Request validation models for the HTTP layer."""

from dataclasses import dataclass


@dataclass
class OrderRequest:
    """Body of POST /orders."""

    customer_id: str
    items: list
