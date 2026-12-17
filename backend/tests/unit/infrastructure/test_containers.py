"""Verifies the LLM_PROVIDER Selector actually wires up the right concrete
classes — this is the one piece of DI config that silently breaks if
someone mistypes the config key or default, since `providers.Selector`
only resolves the chosen branch and would otherwise fail lazily/oddly.
Doesn't touch a real DB: `create_engine`/`create_async_engine` are lazy
and never connect until a query actually runs.
"""

from app.application.use_cases.search_experiences_use_case import SearchExperiencesUseCase
from app.infrastructure.di.containers import Container
from app.infrastructure.llm.openai_extraction_service import OpenAIExtractionService
from app.infrastructure.llm.openai_generation_service import OpenAIGenerationService
from app.infrastructure.llm.replicate_extraction_service import ReplicateExtractionService
from app.infrastructure.llm.replicate_generation_service import ReplicateGenerationService

_BASE_CONFIG = {
    "database_url": "postgresql+asyncpg://user:pass@localhost/db",
    "embedding_model_name": "BAAI/bge-small-en-v1.5",
    "replicate_api_token": "r8_dummy",
    "replicate_generation_model": "meta/meta-llama-3-8b-instruct",
    "openai_api_key": "sk-dummy",
    "openai_model": "gpt-4o-mini",
    "search_result_limit": 8,
    "nearby_hotel_limit": 2,
    "addons_per_nearby_hotel": 3,
    "addon_recommendation_limit": 3,
    "addon_full_list_limit": 20,
    "alternative_hotel_limit": 3,
    "greeting_addon_count": 3,
    "generation_max_tokens": 150,
    "nearest_fallback_limit": 3,
    "nearest_fallback_max_km": 150.0,
    "semantic_distance_threshold": 0.55,
    "conversation_history_turns": 3,
}


def _container(llm_provider: str) -> Container:
    # Each test builds its own `Container()` instance — Singleton caching in
    # dependency-injector is per-instance, so no state leaks between tests.
    container = Container()
    container.config.from_dict({**_BASE_CONFIG, "llm_provider": llm_provider})
    return container


def test_replicate_provider_wires_replicate_services() -> None:
    container = _container("replicate")

    assert isinstance(container.extraction_service(), ReplicateExtractionService)
    assert isinstance(container.generation_service(), ReplicateGenerationService)


def test_openai_provider_wires_openai_services() -> None:
    container = _container("openai")

    assert isinstance(container.extraction_service(), OpenAIExtractionService)
    assert isinstance(container.generation_service(), OpenAIGenerationService)


def test_search_experiences_use_case_resolves_with_all_dependencies() -> None:
    # A missing/misnamed constructor kwarg here is invisible to mypy (Factory
    # takes **kwargs), so only actually resolving it catches a wiring bug.
    container = _container("replicate")

    use_case = container.search_experiences_use_case()

    assert isinstance(use_case, SearchExperiencesUseCase)
