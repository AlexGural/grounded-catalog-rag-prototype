from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    llm_provider: Literal["replicate", "openai"] = "replicate"
    replicate_api_token: str | None = None
    replicate_generation_model: str = "meta/meta-llama-3-8b-instruct"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    embedding_model_name: str = "BAAI/bge-small-en-v1.5"
    cors_allowed_origins: str = "http://localhost:5173"

    # --- Business tuning (counts/limits/thresholds, not provider wiring) ---
    search_result_limit: int = 8  # max experiences per search
    nearby_hotel_limit: int = 2  # hotels shown per experience
    addons_per_nearby_hotel: int = 3  # addons per hotel preview
    addon_recommendation_limit: int = 3  # addons per recommendation reply
    addon_full_list_limit: int = 20  # addons shown when nothing specific asked
    alternative_hotel_limit: int = 3  # alt. hotels suggested
    greeting_addon_count: int = 3  # addons shown in greeting
    generation_max_tokens: int = 150  # LLM reply length cap
    nearest_fallback_limit: int = 3  # results when no radius given
    nearest_fallback_max_km: float = 150.0  # cap for "nearest" fallback
    semantic_distance_threshold: float = 0.5  # cosine cutoff, see `make eval-retrieval`
    conversation_history_turns: int = 3  # chat turns kept in context

    @property
    def cors_allowed_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_allowed_origins.split(",") if origin.strip()]
