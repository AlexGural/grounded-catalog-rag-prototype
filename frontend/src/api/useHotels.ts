import { useEffect, useState } from "react";
import { getJson } from "./client";
import type { HotelSummary } from "./types";

export interface HotelsState {
  hotels: HotelSummary[];
  isLoading: boolean;
  error: string | null;
}

export function useHotels(): HotelsState {
  const [state, setState] = useState<HotelsState>({ hotels: [], isLoading: true, error: null });

  useEffect(() => {
    let cancelled = false;

    getJson<HotelSummary[]>("/hotels")
      .then((hotels) => {
        if (!cancelled) setState({ hotels, isLoading: false, error: null });
      })
      .catch((err: Error) => {
        if (!cancelled) setState({ hotels: [], isLoading: false, error: err.message });
      });

    return () => {
      cancelled = true;
    };
  }, []);

  return state;
}
