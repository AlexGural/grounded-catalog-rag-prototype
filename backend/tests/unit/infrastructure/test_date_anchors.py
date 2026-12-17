"""Cases covered:
- midweek: "this weekend" is the coming Saturday-Sunday, "next weekend" a week later
- on a Saturday "this weekend" is today + tomorrow; on a Sunday, just today
- a month named without a year rolls into next year once it has passed (December -> June)
- the current month counts as its own next occurrence, and month lengths are right (February)
"""

from datetime import date

from app.infrastructure.llm.date_anchors import format_date_anchors


def _line(anchors: str, label: str) -> str:
    return next(line.strip() for line in anchors.splitlines() if line.strip().startswith(label))


def test_midweek_weekends() -> None:
    anchors = format_date_anchors(date(2026, 12, 16))  # a Wednesday

    assert "Wednesday" in _line(anchors, "today:")
    assert _line(anchors, "this weekend:").endswith("date_from 2026-12-19, date_to 2026-12-20")
    assert _line(anchors, "next weekend:").endswith("date_from 2026-12-26, date_to 2026-12-27")


def test_this_weekend_on_saturday_and_sunday() -> None:
    saturday = format_date_anchors(date(2026, 12, 19))
    sunday = format_date_anchors(date(2026, 12, 20))

    assert _line(saturday, "this weekend:").endswith("date_from 2026-12-19, date_to 2026-12-20")
    assert _line(sunday, "this weekend:").endswith("date_from 2026-12-20, date_to 2026-12-20")


def test_a_passed_month_rolls_into_next_year() -> None:
    anchors = format_date_anchors(date(2026, 12, 16))

    assert _line(anchors, "June:") == "June: date_from 2027-06-01, date_to 2027-06-30"
    assert _line(anchors, "next month:").endswith("date_from 2027-01-01, date_to 2027-01-31")


def test_current_month_is_its_own_next_occurrence_and_lengths_are_right() -> None:
    anchors = format_date_anchors(date(2027, 2, 10))

    assert _line(anchors, "February:") == "February: date_from 2027-02-01, date_to 2027-02-28"
    assert _line(anchors, "January:") == "January: date_from 2028-01-01, date_to 2028-01-31"
