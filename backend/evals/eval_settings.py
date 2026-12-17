from pathlib import Path
from typing import final

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.infrastructure.config import Settings

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
ENV_FILE = REPO_ROOT / ".env"


@final
class EvalSettings(BaseSettings):
    """Eval-only settings. Evals run on the host, so the DB is `localhost`, not `postgres`."""

    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    eval_database_url: str = "postgresql+asyncpg://app:app@localhost:5432/matching"


def load_app_settings() -> Settings:
    """The app's own settings, read from the repo-root `.env` whatever the working directory."""

    return Settings(_env_file=ENV_FILE)
