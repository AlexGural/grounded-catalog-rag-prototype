from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.infrastructure.config import Settings
from app.infrastructure.di.containers import Container
from app.infrastructure.logging_config import configure_logging
from app.presentation.api.routers import (
    addons_router,
    greeting_router,
    hotels_router,
    search_router,
)


def create_app() -> FastAPI:
    configure_logging()
    settings = Settings()

    container = Container()
    container.config.from_dict(
        {
            "database_url": settings.database_url,
            "llm_provider": settings.llm_provider,
            "replicate_api_token": settings.replicate_api_token,
            "replicate_generation_model": settings.replicate_generation_model,
            "openai_api_key": settings.openai_api_key,
            "openai_model": settings.openai_model,
            "embedding_model_name": settings.embedding_model_name,
            "search_result_limit": settings.search_result_limit,
            "nearby_hotel_limit": settings.nearby_hotel_limit,
            "addons_per_nearby_hotel": settings.addons_per_nearby_hotel,
            "addon_recommendation_limit": settings.addon_recommendation_limit,
            "addon_full_list_limit": settings.addon_full_list_limit,
            "alternative_hotel_limit": settings.alternative_hotel_limit,
            "greeting_addon_count": settings.greeting_addon_count,
            "generation_max_tokens": settings.generation_max_tokens,
            "nearest_fallback_limit": settings.nearest_fallback_limit,
            "nearest_fallback_max_km": settings.nearest_fallback_max_km,
            "semantic_distance_threshold": settings.semantic_distance_threshold,
            "conversation_history_turns": settings.conversation_history_turns,
        }
    )
    container.wire(modules=[search_router, addons_router, greeting_router, hotels_router])

    app = FastAPI(title="AI Matching Prototype")
    app.state.container = container

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origin_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(search_router.router)
    app.include_router(addons_router.router)
    app.include_router(greeting_router.router)
    app.include_router(hotels_router.router)

    return app


app = create_app()
