from decimal import Decimal

import pytest

from app.domain.value_objects.price import Price


def test_rejects_negative_amount() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        Price(amount=Decimal("-1.00"))


def test_rejects_invalid_currency_code() -> None:
    with pytest.raises(ValueError, match="3-letter"):
        Price(amount=Decimal("10.00"), currency="EURO")


def test_accepts_zero_amount() -> None:
    price = Price(amount=Decimal("0.00"))
    assert price.amount == Decimal("0.00")
    assert price.currency == "EUR"
