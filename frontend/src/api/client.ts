// Relative by default ("/api"), proxied to the backend by Vite's dev server — same origin on localhost or a tunnel.
export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api";

export interface SseFrame {
  event: string;
  data: string;
}

export async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`);
  if (!response.ok) {
    throw new Error(`Request to ${path} failed with status ${response.status}`);
  }
  return (await response.json()) as T;
}

export async function* postSse(path: string, body: unknown): AsyncGenerator<SseFrame> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  yield* readSseStream(response);
}

export async function* getSse(path: string): AsyncGenerator<SseFrame> {
  const response = await fetch(`${API_BASE_URL}${path}`);
  yield* readSseStream(response);
}

async function* readSseStream(response: Response): AsyncGenerator<SseFrame> {
  if (!response.ok || !response.body) {
    throw new Error(`Request failed with status ${response.status}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let boundary = buffer.indexOf("\n\n");
    while (boundary !== -1) {
      const rawFrame = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const frame = parseFrame(rawFrame);
      if (frame) yield frame;
      boundary = buffer.indexOf("\n\n");
    }
  }
}

/** SSE spec: strip exactly one leading space after the colon, if present —
 * never trim(), which would eat meaningful leading/trailing whitespace
 * inside a streamed token (turning "Great" + " match!" into "Greatmatch!").
 */
function stripOneLeadingSpace(value: string): string {
  return value.startsWith(" ") ? value.slice(1) : value;
}

function parseFrame(raw: string): SseFrame | null {
  let event = "message";
  const dataLines: string[] = [];
  for (const line of raw.split("\n")) {
    if (line.startsWith("event:")) {
      event = stripOneLeadingSpace(line.slice("event:".length));
    } else if (line.startsWith("data:")) {
      // A multi-line data field is sent as several "data:" lines — rejoin with "\n", not direct concatenation.
      dataLines.push(stripOneLeadingSpace(line.slice("data:".length)));
    }
  }
  return dataLines.length > 0 || event !== "message"
    ? { event, data: dataLines.join("\n") }
    : null;
}
