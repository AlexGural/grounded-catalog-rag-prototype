import hashlib
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Self, final

from pydantic import BaseModel, ConfigDict


@final
class RunMetadata(BaseModel):
    """Everything needed to tell two runs apart and to reproduce one.

    A score means nothing without the exact prompt, model and dataset it came from,
    so each gets a hash: two runs are comparable only when the dataset hash matches.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    created_at: str
    git_commit: str | None
    dataset: str
    dataset_sha256: str
    config: dict[str, str]

    @classmethod
    def collect(cls, *, dataset: Path, config: dict[str, str]) -> Self:
        return cls(
            created_at=datetime.now(UTC).isoformat(timespec="seconds"),
            git_commit=_git_commit(),
            dataset=dataset.name,
            dataset_sha256=sha256_of(dataset.read_text()),
            config=config,
        )


def sha256_of(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def _git_commit() -> str | None:
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None

    return completed.stdout.strip() or None
