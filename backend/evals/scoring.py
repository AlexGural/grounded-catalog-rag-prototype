"""Pure scoring functions, kept apart from the runners so they can be unit-tested.

A wrong scorer silently produces wrong numbers, so the metric code gets tests like any
other code (`tests/unit/evals/test_scoring.py`).
"""

import math
from collections.abc import Collection, Sequence
from datetime import date

from app.domain.value_objects.conversation_snapshot import ConversationSnapshot
from evals.extraction_case import SCORED_FIELDS, ExtractionCase, ScoredField
from evals.field_verdict import FieldVerdict

# Numbers the model writes as text ("100 km", "under 30 euros") should match exactly;
# the tolerance only absorbs float/Decimal noise, not a different number.
_NUMERIC_TOLERANCE = 0.01


def score_extraction(
    case: ExtractionCase, snapshot: ConversationSnapshot
) -> tuple[FieldVerdict, ...]:
    """Field-by-field verdicts for every scored field the case doesn't ignore."""

    return tuple(
        _score_field(field, case, snapshot)
        for field in SCORED_FIELDS
        if field not in case.ignore_fields
    )


def _score_field(
    field: ScoredField,
    case: ExtractionCase,
    snapshot: ConversationSnapshot,
) -> FieldVerdict:

    match field:
        case "semantic_query":
            return _keyword_verdict(case.semantic_query, snapshot.semantic_query)
        case "location":
            return _text_verdict(field, case.location, snapshot.location)
        case "category":
            return _exact_verdict(field, case.category, snapshot.category)
        case "party_type":
            return _exact_verdict(field, case.party_type, snapshot.party_type)
        case "date_from":
            return _date_verdict(field, case.date_from, snapshot.date_from)
        case "date_to":
            return _date_verdict(field, case.date_to, snapshot.date_to)
        case "max_price":
            actual_price = float(snapshot.max_price.amount) if snapshot.max_price else None
            return _number_verdict(field, case.max_price, actual_price)
        case "max_distance_km":
            return _number_verdict(field, case.max_distance_km, snapshot.max_distance_km)


def _keyword_verdict(keywords: tuple[str, ...] | None, actual: str | None) -> FieldVerdict:
    expected_text = " | ".join(keywords) if keywords is not None else None
    if keywords is None:
        passed = actual is None
    else:
        passed = actual is not None and any(
            word.casefold() in actual.casefold() for word in keywords
        )

    return FieldVerdict("semantic_query", expected_text, actual, passed)


def _text_verdict(field: ScoredField, expected: str | None, actual: str | None) -> FieldVerdict:
    passed = _normalize(expected) == _normalize(actual)

    return FieldVerdict(field, expected, actual, passed)


def _exact_verdict(field: ScoredField, expected: str | None, actual: str | None) -> FieldVerdict:
    # Enum members are str subclasses: compare as enums, report as plain strings.
    return FieldVerdict(field, _str(expected), _str(actual), expected == actual)


def _date_verdict(field: ScoredField, expected: date | None, actual: date | None) -> FieldVerdict:
    return FieldVerdict(field, _iso(expected), _iso(actual), expected == actual)


def _number_verdict(
    field: ScoredField,
    expected: float | None,
    actual: float | None,
) -> FieldVerdict:

    if expected is None or actual is None:
        passed = expected is None and actual is None
    else:
        passed = math.isclose(expected, actual, abs_tol=_NUMERIC_TOLERANCE)

    return FieldVerdict(field, _num(expected), _num(actual), passed)


def first_relevant_rank(titles: Sequence[str], relevant: Collection[str]) -> int | None:
    """1-based rank of the first relevant result, None if none came back."""

    for rank, title in enumerate(titles, start=1):
        if title in relevant:
            return rank

    return None


def reciprocal_rank(rank: int | None) -> float:
    """1/rank, the per-query term of MRR: 1.0 for a top hit, 0.5 for second, 0 for a miss."""

    return 0.0 if rank is None else 1.0 / rank


def hit_at_k(rank: int | None, k: int) -> bool:
    return rank is not None and rank <= k


def percentile(values: Sequence[float], q: float) -> float:
    """Nearest-rank percentile; enough for p50/p95 latency over a few dozen runs."""

    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, math.ceil(q / 100 * len(ordered)) - 1)

    return ordered[index]


def _normalize(text: str | None) -> str | None:
    return text.strip().casefold() if text is not None else None


def _str(value: str | None) -> str | None:
    return str(value) if value is not None else None


def _iso(value: date | None) -> str | None:
    return value.isoformat() if value is not None else None


def _num(value: float | None) -> str | None:
    return f"{value:g}" if value is not None else None
