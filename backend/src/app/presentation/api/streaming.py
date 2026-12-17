from app.application.dto.stream_chunk import StreamChunk


def format_sse(chunk: StreamChunk) -> str:
    """Encodes one SSE frame — an embedded newline becomes multiple `data:` lines, not raw `\n`."""
    data_lines = "\n".join(f"data: {line}" for line in chunk.data.split("\n"))
    return f"event: {chunk.event}\n{data_lines}\n\n"
