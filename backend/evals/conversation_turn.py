from typing import final

from pydantic import BaseModel, ConfigDict, Field


@final
class ConversationTurn(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    user: str = Field(min_length=1)
    assistant: str | None = None
