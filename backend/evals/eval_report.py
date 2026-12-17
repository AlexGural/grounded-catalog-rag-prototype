from pathlib import Path
from typing import Literal, Self, final

from pydantic import BaseModel, ConfigDict

from evals.case_result import CaseResult
from evals.run_metadata import RunMetadata


@final
class EvalReport(BaseModel):
    """The JSON file a run writes, and the input `compare` reads."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["extraction", "retrieval"]
    metadata: RunMetadata
    # Headline numbers, e.g. pass_rate, mrr. All in [0, 1] except latency.
    summary: dict[str, float]
    # Slices of the same data, e.g. {"by_tag": {"typo": 0.8}, "by_field": {...}}.
    breakdowns: dict[str, dict[str, float]]
    cases: tuple[CaseResult, ...]

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.model_dump_json(indent=2) + "\n")

    @classmethod
    def load(cls, path: Path) -> Self:
        return cls.model_validate_json(path.read_text())
