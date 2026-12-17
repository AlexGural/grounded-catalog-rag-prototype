from dataclasses import dataclass
from decimal import Decimal
from typing import final


@final
@dataclass(frozen=True)
class Price:
    amount: Decimal
    currency: str = "EUR"

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError(f"Price amount must be non-negative, got {self.amount}")
        if len(self.currency) != 3:
            raise ValueError(f"Currency must be a 3-letter ISO code, got {self.currency!r}")
