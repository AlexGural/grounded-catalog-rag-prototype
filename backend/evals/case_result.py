from typing import final

from pydantic import BaseModel, ConfigDict, Field


@final
class CaseResult(BaseModel):
    """How one case did across all its runs, plus what to read when it failed."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    tags: tuple[str, ...]
    passed_runs: int = Field(ge=0)
    total_runs: int = Field(ge=1)
    # What went wrong, one line per distinct failure, with how many runs hit it.
    failures: tuple[str, ...] = ()
    # What the system actually produced, one line per distinct output.
    outputs: tuple[str, ...] = ()

    @property
    def pass_rate(self) -> float:
        return self.passed_runs / self.total_runs

    @property
    def majority_pass(self) -> bool:
        """The verdict used for regressions: one lucky or unlucky run shouldn't flip it."""
        return self.passed_runs * 2 > self.total_runs

    @property
    def flaky(self) -> bool:
        return 0 < self.passed_runs < self.total_runs
