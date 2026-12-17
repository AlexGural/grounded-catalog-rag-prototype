"""Integration tests run against a dedicated `matching_test` database, never the
development one. They plant rows, and reading whatever happened to be seeded in
the dev catalogue made assertions depend on unrelated data.

The database and its schema (from `db/init.sql`) are created here, so a clean
clone needs no manual step beyond `docker-compose up`. Tests that need Postgres
depend on `session_factory`/`session`; tests that don't (e.g. router tests over
ASGI) stay untouched and keep running without a database.
"""

import os
import re
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy import make_url, text
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.infrastructure.db.session import create_engine, create_session_factory

_TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://app:app@localhost:5432/matching_test"
)
_SCHEMA_PATH = Path(__file__).resolve().parents[2] / "db" / "init.sql"
# Child-first, so foreign keys never block the wipe.
_TABLES = ("hotel_addons", "experiences", "hotels", "cities")
_SAFE_DB_NAME = re.compile(r"\A[A-Za-z_][A-Za-z0-9_]*\Z")


async def _ensure_database_exists(url: URL) -> None:
    """`CREATE DATABASE` can't run inside a transaction, hence AUTOCOMMIT, and its
    target is an identifier, which can't be a bound parameter — so the name is
    pattern-checked before it is ever interpolated.
    """
    name = url.database
    if name is None or not _SAFE_DB_NAME.match(name):
        pytest.skip(f"TEST_DATABASE_URL has no usable database name ({name!r}).")

    # `str(URL)` masks the password as "***" — the DSN has to be rendered explicitly.
    admin_dsn = url.set(database="postgres").render_as_string(hide_password=False)
    admin_engine = create_async_engine(admin_dsn, isolation_level="AUTOCOMMIT")
    try:
        async with admin_engine.connect() as conn:
            found = (
                await conn.execute(
                    text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": name}
                )
            ).scalar()
            if found is None:
                await conn.execute(text(f'CREATE DATABASE "{name}"'))
    finally:
        await admin_engine.dispose()


async def _apply_schema(engine: AsyncEngine) -> None:
    statements = [s.strip() for s in _SCHEMA_PATH.read_text().split(";") if s.strip()]

    async with engine.begin() as conn:
        for statement in statements:
            await conn.exec_driver_sql(statement)


@pytest_asyncio.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    url = make_url(_TEST_DATABASE_URL)
    try:
        await _ensure_database_exists(url)
    except Exception as exc:  # noqa: BLE001 — any setup failure means "skip", not "fail"
        pytest.skip(
            f"Postgres not reachable at {_TEST_DATABASE_URL} ({exc}) "
            "— run via docker-compose first."
        )

    eng = create_engine(_TEST_DATABASE_URL)
    await _apply_schema(eng)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def session_factory(engine: AsyncEngine) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    """Wipes the tables before handing the factory over, so every test starts from
    an empty catalogue and can assert exact results instead of filtering its own
    rows out of someone else's data.
    """
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {', '.join(_TABLES)} RESTART IDENTITY CASCADE"))

    yield create_session_factory(engine)


@pytest_asyncio.fixture
async def session(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    async with session_factory() as db_session:
        yield db_session
