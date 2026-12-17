import { afterEach, describe, expect, it, vi } from "vitest";
import { postSse, type SseFrame } from "./client";

/** Builds a mock `Response` streaming `rawText` as UTF-8 bytes, optionally
 * split into fixed-size chunks to simulate a real network read boundary
 * landing mid-frame — exactly the case the buffering logic has to handle.
 */
function streamResponse(rawText: string, chunkSize = rawText.length): Response {
  const bytes = new TextEncoder().encode(rawText);
  let offset = 0;
  const stream = new ReadableStream<Uint8Array>({
    pull(controller) {
      if (offset >= bytes.length) {
        controller.close();
        return;
      }
      controller.enqueue(bytes.slice(offset, offset + chunkSize));
      offset += chunkSize;
    },
  });
  return new Response(stream, { status: 200 });
}

async function collect(rawText: string, chunkSize?: number): Promise<SseFrame[]> {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(streamResponse(rawText, chunkSize)));
  const frames: SseFrame[] = [];
  for await (const frame of postSse("/x", {})) frames.push(frame);
  return frames;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("SSE frame parsing (backend's format_sse <-> frontend's parseFrame)", () => {
  it("preserves a token's leading space instead of trimming it away", async () => {
    // Regression test: word-boundary spaces used to be eaten by .trim(),
    // turning "Great" + " match!" into "Greatmatch!" in the UI.
    const raw = "event: token\ndata: Great\n\nevent: token\ndata:  match!\n\n";

    const frames = await collect(raw);

    expect(frames.map((f) => f.data).join("")).toBe("Great match!");
  });

  it("reassembles a token with an embedded newline from multiple data: lines", async () => {
    // Regression test: a raw newline inside data used to desync the frame
    // parser, silently dropping everything after the first line.
    const raw = "event: token\ndata: line one\ndata: line two\n\n";

    const frames = await collect(raw);

    expect(frames).toHaveLength(1);
    expect(frames[0].data).toBe("line one\nline two");
  });

  it("parses a frame split across multiple network reads", async () => {
    const raw = 'event: session\ndata: {"session_id": "s1"}\n\n';

    const frames = await collect(raw, 5);

    expect(frames).toEqual([{ event: "session", data: '{"session_id": "s1"}' }]);
  });

  it("passes JSON event payloads through unchanged", async () => {
    const raw = 'event: addons\ndata: [{"id": 1, "name": "Spa"}]\n\n';

    const frames = await collect(raw);

    expect(JSON.parse(frames[0].data)).toEqual([{ id: 1, name: "Spa" }]);
  });

  it("parses consecutive frames of different event types in one stream", async () => {
    const raw =
      'event: session\ndata: {"session_id": "s1"}\n\n' +
      "event: token\ndata: Hi\n\n" +
      "event: done\ndata: \n\n";

    const frames = await collect(raw);

    expect(frames.map((f) => f.event)).toEqual(["session", "token", "done"]);
  });
});
