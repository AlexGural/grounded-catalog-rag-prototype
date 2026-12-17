from app.infrastructure.config import Settings
from app.infrastructure.di.containers import Container


def build_container(settings: Settings, *, database_url: str) -> Container:
    """The production container and config, with only the DB address swapped for the host's.

    Evals go through the same wiring as the API, so they measure what actually ships.
    """

    container = Container()
    config = settings.model_dump()
    config["database_url"] = database_url
    container.config.from_dict(config)

    return container
