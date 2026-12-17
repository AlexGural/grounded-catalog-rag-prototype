"""Exercises a real FastAPI router end-to-end over ASGI (via httpx), with
only the use-case swapped for a fake — this is the one place that would
have caught the SSE-framing bug: unit tests on `StreamChunk`/`format_sse`
pass even when the wire format a real client receives is malformed.
"""

from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

import httpx
import pytest
from httpx import ASGITransport

from app.application.dto.stream_chunk import StreamChunk

if TYPE_CHECKING:
    from fastapi import FastAPI


class _FakeGreetingUseCase:
    async def execute(self, *, hotel_id: int) -> AsyncIterator[StreamChunk]:
        yield StreamChunk.session("s1")
        yield StreamChunk.token("Hello")
        yield StreamChunk.token(" there")
        yield StreamChunk.done()


class _FakeNotFoundUseCase:
    async def execute(self, *, hotel_id: int) -> AsyncIterator[StreamChunk]:
        yield StreamChunk.error(f"Hotel {hotel_id} was not found.")


@pytest.fixture
def app(monkeypatch: pytest.MonkeyPatch) -> "FastAPI":
    # `app.presentation.main` builds `Settings()` at import time, which
    # requires these two env vars with no defaults. Setting them here (via
    # a function-scoped fixture, not module-level `os.environ`) keeps the
    # override local to this test file instead of leaking into
    # `test_experience_repository_security.py`'s own DATABASE_URL default.
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test")
    monkeypatch.setenv("REPLICATE_API_TOKEN", "test-token")
    from app.presentation.main import app as fastapi_app

    return fastapi_app


async def _get_raw_sse_body(app: "FastAPI", path: str) -> tuple[int, str, str]:
    transport = ASGITransport(app=app)
    async with (
        httpx.AsyncClient(transport=transport, base_url="http://test") as client,
        client.stream("GET", path) as response,
    ):
        body = b"".join([chunk async for chunk in response.aiter_bytes()])
    return response.status_code, response.headers.get("content-type", ""), body.decode()


@pytest.mark.asyncio
async def test_greeting_endpoint_streams_well_formed_sse_over_the_wire(app: "FastAPI") -> None:
    container = app.state.container
    container.package_greeting_use_case.override(_FakeGreetingUseCase())

    try:
        status, content_type, text = await _get_raw_sse_body(app, "/package-page-greeting/1")
    finally:
        container.package_greeting_use_case.reset_override()

    assert status == 200
    assert content_type.startswith("text/event-stream")
    assert text == (
        'event: session\ndata: {"session_id": "s1"}\n\n'
        "event: token\ndata: Hello\n\n"
        "event: token\ndata:  there\n\n"
        "event: done\ndata: \n\n"
    )


@pytest.mark.asyncio
async def test_greeting_endpoint_streams_an_error_frame_for_an_unknown_hotel(
    app: "FastAPI",
) -> None:
    container = app.state.container
    container.package_greeting_use_case.override(_FakeNotFoundUseCase())

    try:
        status, _, text = await _get_raw_sse_body(app, "/package-page-greeting/999")
    finally:
        container.package_greeting_use_case.reset_override()

    assert status == 200
    assert text == 'event: error\ndata: {"message": "Hotel 999 was not found."}\n\n'
