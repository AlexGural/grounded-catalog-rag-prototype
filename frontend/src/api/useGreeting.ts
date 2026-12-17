import { useCallback, useState } from "react";
import { getSse, type SseFrame } from "./client";
import { runStream, type StreamState } from "./runStream";
import type { AddonSummary, ErrorEventData, SessionEventData } from "./types";

export interface GreetingState extends StreamState {
  sessionId: string | null;
  addons: AddonSummary[];
  greeting: string;
  isStreaming: boolean;
}

const INITIAL_STATE: GreetingState = {
  sessionId: null,
  addons: [],
  greeting: "",
  error: null,
  isStreaming: false,
};

function reduce(state: GreetingState, frame: SseFrame): GreetingState {
  switch (frame.event) {
    case "session":
      return { ...state, sessionId: (JSON.parse(frame.data) as SessionEventData).session_id };
    case "addons":
      return { ...state, addons: JSON.parse(frame.data) as AddonSummary[] };
    case "token":
      return { ...state, greeting: state.greeting + frame.data };
    case "error":
      return { ...state, error: (JSON.parse(frame.data) as ErrorEventData).message };
    default:
      return state;
  }
}

export function useGreeting(hotelId: number) {
  const [state, setState] = useState<GreetingState>(INITIAL_STATE);

  const fetchGreeting = useCallback(async () => {
    setState({ ...INITIAL_STATE, isStreaming: true });

    await runStream(getSse(`/package-page-greeting/${hotelId}`), reduce, setState);

    setState((prev) => ({ ...prev, isStreaming: false }));
  }, [hotelId]);

  return { ...state, fetchGreeting };
}
