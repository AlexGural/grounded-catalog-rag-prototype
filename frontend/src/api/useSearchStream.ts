import { useCallback, useRef, useState } from "react";
import { postSse, type SseFrame } from "./client";
import { runStream, type StreamState } from "./runStream";
import type {
  ErrorEventData,
  ExperienceSummary,
  HotelPackageSummary,
  SessionEventData,
} from "./types";

export interface SearchStreamState extends StreamState {
  sessionId: string | null;
  results: ExperienceSummary[];
  hotelPackages: HotelPackageSummary[];
  answer: string;
  isStreaming: boolean;
}

const INITIAL_STATE: SearchStreamState = {
  sessionId: null,
  results: [],
  hotelPackages: [],
  answer: "",
  error: null,
  isStreaming: false,
};

function reduce(state: SearchStreamState, frame: SseFrame): SearchStreamState {
  switch (frame.event) {
    case "session":
      return { ...state, sessionId: (JSON.parse(frame.data) as SessionEventData).session_id };
    case "results":
      return { ...state, results: JSON.parse(frame.data) as ExperienceSummary[] };
    case "hotel_packages":
      return { ...state, hotelPackages: JSON.parse(frame.data) as HotelPackageSummary[] };
    case "token":
      return { ...state, answer: state.answer + frame.data };
    case "error":
      return { ...state, error: (JSON.parse(frame.data) as ErrorEventData).message };
    default:
      return state;
  }
}

export function useSearchStream() {
  const [state, setState] = useState<SearchStreamState>(INITIAL_STATE);
  const sessionIdRef = useRef<string | null>(null);

  const search = useCallback(async (message: string) => {
    setState((prev) => ({
      ...prev,
      isStreaming: true,
      answer: "",
      error: null,
      results: [],
      hotelPackages: [],
    }));

    const frames = postSse("/search-experiences", { session_id: sessionIdRef.current, message });
    await runStream(frames, reduce, (updater) =>
      setState((prev) => {
        const next = updater(prev);
        sessionIdRef.current = next.sessionId;
        return next;
      })
    );

    setState((prev) => ({ ...prev, isStreaming: false }));
  }, []);

  const reset = useCallback(() => {
    // A genuinely fresh start — stale results/hotelPackages or session id would otherwise leak into the next search.
    setState(INITIAL_STATE);
    sessionIdRef.current = null;
  }, []);

  return { ...state, search, reset };
}
