"""The hotel read paths must not select `embedding vector(384)` — none of them use
it, and pulling it for every row is what made loading the catalogue expensive.

Test cases:
- The shared hotel projection selects exactly the columns the `Hotel` entity needs.
- `embedding` is not among the selected columns, so no vector crosses the wire.
"""

from app.infrastructure.db.repositories.sqlalchemy_hotel_repository import (
    SqlAlchemyHotelRepository,
)


def _selected_column_names() -> list[str]:
    stmt = SqlAlchemyHotelRepository._select_with_city()  # noqa: SLF001 — asserting the projection
    return [column.name for column in stmt.selected_columns]


def test_projection_selects_only_what_the_entity_needs() -> None:
    assert _selected_column_names() == [
        "id",
        "name",
        "description",
        "city_name",
        "latitude",
        "longitude",
    ]


def test_projection_never_selects_the_embedding_vector() -> None:
    assert "embedding" not in _selected_column_names()
