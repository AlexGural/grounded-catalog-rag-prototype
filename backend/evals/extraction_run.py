from dataclasses import dataclass
from typing import final

from evals.field_verdict import FieldVerdict


@final
@dataclass(frozen=True)
class ExtractionRun:
    """One pass of one case through the real extraction service."""

    passed: bool
    latency_ms: float
    verdicts: tuple[FieldVerdict, ...]
    # The final filter state as the app would see it, or the reason it was rejected.
    output: str
    invalid_output: bool = False
