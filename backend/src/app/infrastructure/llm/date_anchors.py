"""Calendar arithmetic for the extraction prompt, done in code instead of by the model.

The eval showed the LLM getting relative dates wrong even when told today's date: it put
"next June" in the past and "this weekend" on a Thursday. Weekdays and year roll-over are
deterministic, so code computes them and the model only picks the matching line.
"""

import calendar
from datetime import date, timedelta

_SATURDAY = 5


def format_date_anchors(today: date) -> str:
    this_weekend = _this_weekend(today)
    next_weekend = (this_weekend[0] + timedelta(days=7), this_weekend[1] + timedelta(days=7))
    lines = [
        f"today: {today.isoformat()} ({today.strftime('%A')})",
        f"this weekend: {_span(*this_weekend)}",
        f"next weekend: {_span(*next_weekend)}",
        f"next month: {_span(*_month_span(*_add_months(today, 1)))}",
        "a month named without a year (its next occurrence, this month included):",
    ]
    for offset in range(12):
        year, month = _add_months(today, offset)
        lines.append(f"  {calendar.month_name[month]}: {_span(*_month_span(year, month))}")

    return "\n".join(lines)


def _this_weekend(today: date) -> tuple[date, date]:
    """The coming Saturday-Sunday; on a weekend day, the rest of the current weekend."""

    if today.weekday() == 6:
        return today, today
    saturday = today + timedelta(days=(_SATURDAY - today.weekday()) % 7)

    return saturday, saturday + timedelta(days=1)


def _add_months(today: date, offset: int) -> tuple[int, int]:
    index = today.month - 1 + offset

    return today.year + index // 12, index % 12 + 1


def _month_span(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def _span(start: date, end: date) -> str:
    return f"date_from {start.isoformat()}, date_to {end.isoformat()}"
