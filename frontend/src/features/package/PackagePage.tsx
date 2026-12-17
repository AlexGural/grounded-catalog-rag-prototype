import { useEffect, useState } from "react";
import { useGreeting } from "../../api/useGreeting";
import { useHotels } from "../../api/useHotels";
import { GreetingBanner } from "./GreetingBanner";
import { PackageChat } from "./PackageChat";

export function PackagePage() {
  const { hotels, isLoading, error: hotelsError } = useHotels();
  const [hotelId, setHotelId] = useState<number | null>(null);

  useEffect(() => {
    if (hotelId === null && hotels.length > 0) {
      setHotelId(hotels[0].id);
    }
  }, [hotels, hotelId]);

  const greeting = useGreeting(hotelId ?? 0);

  useEffect(() => {
    if (hotelId === null) return;
    void greeting.fetchGreeting();
    // Only re-fetch when the selected hotel changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hotelId]);

  return (
    <section>
      <h2>Package page</h2>
      {isLoading && <p className="hint">Loading hotels…</p>}
      {hotelsError && <p className="error">{hotelsError}</p>}
      {hotelId !== null && (
        <label className="hotel-select">
          Hotel:
          <select value={hotelId} onChange={(event) => setHotelId(Number(event.target.value))}>
            {hotels.map((hotel) => (
              <option key={hotel.id} value={hotel.id}>
                {hotel.name} — {hotel.city}
              </option>
            ))}
          </select>
        </label>
      )}

      {greeting.isStreaming && !greeting.greeting && <p className="hint">Loading greeting…</p>}
      <GreetingBanner greeting={greeting.greeting} addons={greeting.addons} />
      {greeting.error && <p className="error">{greeting.error}</p>}

      {/* Remounted per hotel so chat state/session never leaks across hotels. */}
      {hotelId !== null && (
        <PackageChat key={hotelId} hotelId={hotelId} initialSessionId={greeting.sessionId} />
      )}
    </section>
  );
}
