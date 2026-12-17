import { useCallback, useEffect, useState } from "react";
import { postSse, type SseFrame } from "./client";
import { runStream, type StreamState } from "./runStream";
import type { AddonSummary, ErrorEventData, SessionEventData } from "./types";

export interface AddonStreamState extends StreamState {
  sessionId: string | null;
  addons: AddonSummary[];
  answer: string;
  isStreaming: boolean;
}

function initialState(sessionId: string | null): AddonStreamState {
  return { sessionId, addons: [], answer: "", error: null, isStreaming: false };
}

function reduce(state: AddonStreamState, frame: SseFrame): AddonStreamState {
  switch (frame.event) {
    case "session":
      return { ...state, sessionId: (JSON.parse(frame.data) as SessionEventData).session_id };
    case "addons":
      return { ...state, addons: JSON.parse(frame.data) as AddonSummary[] };
    case "token":
      return { ...state, answer: state.answer + frame.data };
    case "error":
      return { ...state, error: (JSON.parse(frame.data) as ErrorEventData).message };
    default:
      return state;
  }
}

export function useAddonStream(hotelId: number, initialSessionId: string | null) {
  const [state, setState] = useState<AddonStreamState>(() => initialState(initialSessionId));

  useEffect(() => {
    // The greeting's session_id resolves after mount — adopt it once available, unless the chat has its own already.
    if (initialSessionId && state.sessionId === null) {
      setState((prev) => ({ ...prev, sessionId: initialSessionId }));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialSessionId]);

  const send = useCallback(
    async (message: string) => {
      setState((prev) => ({ ...prev, isStreaming: true, answer: "", error: null }));

      const frames = postSse(`/recommend-addons/${hotelId}`, {
        session_id: state.sessionId,
        message,
      });
      await runStream(frames, reduce, setState);

      setState((prev) => ({ ...prev, isStreaming: false }));
    },
    [hotelId, state.sessionId]
  );

  return { ...state, send };
}
