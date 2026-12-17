from datetime import date

from dependency_injector import containers, providers

from app.application.use_cases.list_hotels_use_case import ListHotelsUseCase
from app.application.use_cases.package_greeting_use_case import PackageGreetingUseCase
from app.application.use_cases.recommend_addons_use_case import RecommendAddonsUseCase
from app.application.use_cases.search_experiences_use_case import SearchExperiencesUseCase
from app.infrastructure.conversation.in_memory_conversation_repository import (
    InMemoryConversationRepository,
)
from app.infrastructure.db.repositories.sqlalchemy_addon_repository import SqlAlchemyAddonRepository
from app.infrastructure.db.repositories.sqlalchemy_city_repository import SqlAlchemyCityRepository
from app.infrastructure.db.repositories.sqlalchemy_experience_repository import (
    SqlAlchemyExperienceRepository,
)
from app.infrastructure.db.repositories.sqlalchemy_hotel_repository import SqlAlchemyHotelRepository
from app.infrastructure.db.session import create_engine, create_session_factory
from app.infrastructure.embedding.local_embedding_service import LocalEmbeddingService
from app.infrastructure.llm.create_openai_client import create_openai_client
from app.infrastructure.llm.create_replicate_client import create_replicate_client
from app.infrastructure.llm.openai_extraction_service import OpenAIExtractionService
from app.infrastructure.llm.openai_generation_service import OpenAIGenerationService
from app.infrastructure.llm.replicate_extraction_service import ReplicateExtractionService
from app.infrastructure.llm.replicate_generation_service import ReplicateGenerationService


class Container(containers.DeclarativeContainer):
    """Wires every domain Protocol to its implementation; routers inject the assembled use-cases."""

    config = providers.Configuration()

    engine = providers.Singleton(create_engine, database_url=config.database_url)
    session_factory = providers.Singleton(create_session_factory, engine=engine)

    city_repository = providers.Factory(SqlAlchemyCityRepository, session_factory=session_factory)

    embedding_service = providers.Singleton(
        LocalEmbeddingService, model_name=config.embedding_model_name
    )
    replicate_client = providers.Singleton(
        create_replicate_client, api_token=config.replicate_api_token
    )
    openai_client = providers.Singleton(create_openai_client, api_key=config.openai_api_key)
    # The clock the extractors resolve "this weekend" against; overridden by the evals.
    today = providers.Object(date.today)

    # Selector resolves lazily — only LLM_PROVIDER's branch is built; others may lack config.
    extraction_service = providers.Selector(
        config.llm_provider,
        replicate=providers.Singleton(
            ReplicateExtractionService,
            client=replicate_client,
            model=config.replicate_generation_model,
            city_repository=city_repository,
            today=today,
        ),
        openai=providers.Singleton(
            OpenAIExtractionService,
            client=openai_client,
            model=config.openai_model,
            city_repository=city_repository,
            today=today,
        ),
    )
    generation_service = providers.Selector(
        config.llm_provider,
        replicate=providers.Singleton(
            ReplicateGenerationService,
            client=replicate_client,
            model=config.replicate_generation_model,
            max_tokens=config.generation_max_tokens,
        ),
        openai=providers.Singleton(
            OpenAIGenerationService,
            client=openai_client,
            model=config.openai_model,
            max_tokens=config.generation_max_tokens,
        ),
    )
    conversation_repository = providers.Singleton(InMemoryConversationRepository)

    experience_repository = providers.Factory(
        SqlAlchemyExperienceRepository,
        session_factory=session_factory,
        semantic_distance_threshold=config.semantic_distance_threshold,
        nearest_fallback_limit=config.nearest_fallback_limit,
        nearest_fallback_max_km=config.nearest_fallback_max_km,
    )
    hotel_repository = providers.Factory(
        SqlAlchemyHotelRepository,
        session_factory=session_factory,
        semantic_distance_threshold=config.semantic_distance_threshold,
    )
    addon_repository = providers.Factory(SqlAlchemyAddonRepository, session_factory=session_factory)

    search_experiences_use_case = providers.Factory(
        SearchExperiencesUseCase,
        experience_repository=experience_repository,
        hotel_repository=hotel_repository,
        addon_repository=addon_repository,
        conversation_repository=conversation_repository,
        embedding_service=embedding_service,
        extraction_service=extraction_service,
        generation_service=generation_service,
        search_result_limit=config.search_result_limit,
        nearby_hotel_limit=config.nearby_hotel_limit,
        addons_per_nearby_hotel=config.addons_per_nearby_hotel,
        conversation_history_turns=config.conversation_history_turns,
    )
    recommend_addons_use_case = providers.Factory(
        RecommendAddonsUseCase,
        hotel_repository=hotel_repository,
        addon_repository=addon_repository,
        conversation_repository=conversation_repository,
        embedding_service=embedding_service,
        extraction_service=extraction_service,
        generation_service=generation_service,
        addon_recommendation_limit=config.addon_recommendation_limit,
        addon_full_list_limit=config.addon_full_list_limit,
        alternative_hotel_limit=config.alternative_hotel_limit,
        conversation_history_turns=config.conversation_history_turns,
    )
    package_greeting_use_case = providers.Factory(
        PackageGreetingUseCase,
        hotel_repository=hotel_repository,
        addon_repository=addon_repository,
        generation_service=generation_service,
        greeting_addon_count=config.greeting_addon_count,
    )
    list_hotels_use_case = providers.Factory(ListHotelsUseCase, hotel_repository=hotel_repository)
