from dataclasses import dataclass
from datetime import date
from typing import final


@final
@dataclass(frozen=True)
class DateRange:
    date_from: date
    date_to: date

    def __post_init__(self) -> None:
        if self.date_from > self.date_to:
            raise ValueError(
                f"date_from ({self.date_from}) must not be after date_to ({self.date_to})"
            )
