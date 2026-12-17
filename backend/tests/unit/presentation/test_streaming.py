from app.application.dto.stream_chunk import StreamChunk
from app.presentation.api.streaming import format_sse


def test_simple_token_becomes_one_data_line() -> None:
    frame = format_sse(StreamChunk.token("hello"))

    assert frame == "event: token\ndata: hello\n\n"


def test_session_event_carries_its_json_payload_verbatim() -> None:
    frame = format_sse(StreamChunk.session("s1"))

    assert frame == 'event: session\ndata: {"session_id": "s1"}\n\n'


def test_done_event_has_an_empty_data_line() -> None:
    frame = format_sse(StreamChunk.done())

    assert frame == "event: done\ndata: \n\n"


def test_a_token_with_an_embedded_newline_becomes_multiple_data_lines() -> None:
    """Regression test: a raw '\\n' inside a single `data:` line breaks SSE
    framing on the client — the continuation must be prefixed with its own
    `data:` per spec, or a client reading line-by-line silently drops it.
    """
    frame = format_sse(StreamChunk.token("line one\nline two"))

    assert frame == "event: token\ndata: line one\ndata: line two\n\n"
    # Every content line must carry its own "data:" prefix — no bare
    # continuation line that a spec-compliant parser would ignore.
    body = frame.removesuffix("\n\n").split("\n", 1)[1]
    assert all(line.startswith("data:") for line in body.split("\n"))
