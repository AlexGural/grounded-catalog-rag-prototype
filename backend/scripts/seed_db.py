import asyncio
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from scripts.seed_data_factory import generate_addons, generate_hotels
from sentence_transformers import SentenceTransformer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.config import Settings
from app.infrastructure.db.models.city_model import CityModel
from app.infrastructure.db.models.experience_model import ExperienceModel
from app.infrastructure.db.models.hotel_addon_model import HotelAddonModel
from app.infrastructure.db.models.hotel_model import HotelModel
from app.infrastructure.db.session import create_engine, create_session_factory

_SEED_DIR = Path(__file__).resolve().parent.parent / "db" / "seed"
_HOTEL_COUNT = 100


def _load(name: str) -> list[dict[str, Any]]:
    data: list[dict[str, Any]] = json.loads((_SEED_DIR / name).read_text())
    return data


def _embed(model: SentenceTransformer, text: str) -> list[float]:
    vector = model.encode(text, normalize_embeddings=True)
    result: list[float] = vector.tolist()
    return result


async def _seed_cities(session: AsyncSession) -> dict[str, int]:
    rows = [CityModel(**city) for city in _load("cities.json")]
    session.add_all(rows)
    await session.flush()
    return {row.name: row.id for row in rows}


async def _seed_experiences(
    session: AsyncSession, model: SentenceTransformer, city_id_by_name: dict[str, int]
) -> int:
    rows = []
    for experience in _load("experiences.json"):
        embedding_text = (
            f"{experience['title']}. {experience['category']}. "
            f"{experience['city']}. {experience['description']}"
        )
        rows.append(
            ExperienceModel(
                title=experience["title"],
                category=experience["category"],
                city_id=city_id_by_name[experience["city"]],
                venue=experience["venue"],
                date_from=date.fromisoformat(experience["date_from"]),
                date_to=date.fromisoformat(experience["date_to"]),
                description=experience["description"],
                price_from=Decimal(experience["price_from"]),
                embedding=_embed(model, embedding_text),
            )
        )
    session.add_all(rows)
    await session.flush()
    return len(rows)


async def _seed_hotels_and_addons(
    session: AsyncSession, model: SentenceTransformer, city_id_by_name: dict[str, int]
) -> tuple[int, int]:
    name_templates = _load("hotel_name_templates.json")
    generated_hotels = generate_hotels(
        city_names=list(city_id_by_name.keys()), name_templates=name_templates, count=_HOTEL_COUNT
    )

    hotel_rows = [
        HotelModel(
            name=hotel.name,
            city_id=city_id_by_name[hotel.city],
            description=hotel.description,
            embedding=_embed(model, f"{hotel.name}. {hotel.description}"),
        )
        for hotel in generated_hotels
    ]
    session.add_all(hotel_rows)
    await session.flush()
    hotel_id_by_name = {row.name: row.id for row in hotel_rows}

    generated_addons = generate_addons(generated_hotels, _load("addon_templates.json"))
    addon_rows = [
        HotelAddonModel(
            hotel_id=hotel_id_by_name[addon.hotel_name],
            name=addon.name,
            description=addon.description,
            price=addon.price,
            embedding=_embed(model, f"{addon.name}. {addon.description}"),
        )
        for addon in generated_addons
    ]
    session.add_all(addon_rows)
    await session.flush()
    return len(hotel_rows), len(addon_rows)


async def seed() -> None:
    settings = Settings()
    engine = create_engine(settings.database_url)
    session_factory = create_session_factory(engine)

    async with session_factory() as session:
        already_seeded = (await session.execute(select(ExperienceModel.id).limit(1))).first()
        if already_seeded:
            print("seed_db: experiences already present, skipping.")
            return

        model = SentenceTransformer(settings.embedding_model_name)

        city_id_by_name = await _seed_cities(session)
        experience_count = await _seed_experiences(session, model, city_id_by_name)
        hotel_count, addon_count = await _seed_hotels_and_addons(session, model, city_id_by_name)

        await session.commit()
        print(
            f"seed_db: inserted {len(city_id_by_name)} cities, {experience_count} experiences, "
            f"{hotel_count} hotels, {addon_count} addons."
        )

    await engine.dispose()


def main() -> None:
    asyncio.run(seed())


if __name__ == "__main__":
    main()
