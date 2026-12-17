from pydantic import BaseModel, ConfigDict, Field


class SearchExperiencesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str | None = Field(default=None, max_length=100)
    message: str = Field(..., min_length=1, max_length=500)
