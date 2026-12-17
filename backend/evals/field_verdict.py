from dataclasses import dataclass
from typing import final

from evals.extraction_case import ScoredField


@final
@dataclass(frozen=True)
class FieldVerdict:
    """One field of one run: what was expected, what came back, and whether that counts."""

    field: ScoredField
    expected: str | None
    actual: str | None
    passed: bool
