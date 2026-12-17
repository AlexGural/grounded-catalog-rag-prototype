import type { SseFrame } from "./client";

export interface StreamState {
  error: string | null;
}

/** Feeds every frame through a pure reducer, updating state as it goes. */
export async function runStream<S extends StreamState>(
  frames: AsyncGenerator<SseFrame>,
  reduce: (state: S, frame: SseFrame) => S,
  setState: (updater: (prev: S) => S) => void
): Promise<void> {
  try {
    for await (const frame of frames) {
      setState((prev) => reduce(prev, frame));
    }
  } catch (err) {
    setState((prev) => ({ ...prev, error: (err as Error).message }));
  }
}
