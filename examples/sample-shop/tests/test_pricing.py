"""Pricing rule tests."""

from shop.domain.models import OrderItem
from shop.domain.pricing import calculate_total


def test_bulk_discount():
    """Ten or more units get 10% off."""
    assert calculate_total([OrderItem("a", 10, 1.0)]) == 9.0
