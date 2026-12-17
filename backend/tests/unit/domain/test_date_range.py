from datetime import date

import pytest

from app.domain.value_objects.date_range import DateRange


def test_rejects_date_from_after_date_to() -> None:
    with pytest.raises(ValueError, match="must not be after"):
        DateRange(date_from=date(2026, 6, 10), date_to=date(2026, 6, 1))


def test_accepts_single_day_range() -> None:
    day = date(2026, 6, 1)
    date_range = DateRange(date_from=day, date_to=day)
    assert date_range.date_from == date_range.date_to == day
