import { vi } from "vitest";

export interface MockSseFrame {
  event: string;
  data: string;
}

function toRawSse(frames: MockSseFrame[]): string {
  return frames.map((f) => `event: ${f.event}\ndata: ${f.data}\n\n`).join("");
}

function streamResponse(rawText: string): Response {
  const bytes = new TextEncoder().encode(rawText);
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      controller.enqueue(bytes);
      controller.close();
    },
  });
  return new Response(stream, { status: 200 });
}

/** Stubs `global.fetch` to return a single SSE response built from `frames`,
 * regardless of which URL/method it's called with — good enough for tests
 * that only make one stream request per render.
 */
export function stubSseFetch(frames: MockSseFrame[]): ReturnType<typeof vi.fn> {
  const fn = vi.fn().mockResolvedValue(streamResponse(toRawSse(frames)));
  vi.stubGlobal("fetch", fn);
  return fn;
}

/** Stubs `global.fetch` to return a plain JSON response for `getJson` calls. */
export function stubJsonFetch(body: unknown): ReturnType<typeof vi.fn> {
  const fn = vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status: 200 }));
  vi.stubGlobal("fetch", fn);
  return fn;
}
