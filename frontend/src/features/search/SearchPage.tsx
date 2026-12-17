import { useEffect, useRef, useState } from "react";
import { useAddonStream } from "../../api/useAddonStream";
import { useSearchStream } from "../../api/useSearchStream";
import type { ChatMessage, HotelSummary } from "../../api/types";
import { Button } from "../../components/Button";
import { ChatPanel } from "../../components/ChatPanel";
import { ExperienceCard } from "./ExperienceCard";
import { HotelPackageList } from "./HotelPackageList";
import { ResultsList } from "./ResultsList";

const _HOTEL_SELECTED_PROMPT =
  "I'm interested in this hotel — what would you recommend for us?";

export function SearchPage() {
  const searchStream = useSearchStream();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [selectedExperienceId, setSelectedExperienceId] = useState<number | null>(null);
  const [selectedHotelId, setSelectedHotelId] = useState<number | null>(null);
  // Hooks can't be called conditionally — always instantiated, but `.send`
  // is only ever invoked once a real hotel is selected (see handlers below).
  const addonStream = useAddonStream(selectedHotelId ?? -1, searchStream.sessionId);
  // Fired from an effect keyed on `selectedHotelId`, not synchronously — `addonStream.send` would still close over the stale hotelId otherwise.
  const greetedHotelIdRef = useRef<number | null>(null);

  useEffect(() => {
    // Only the active stream should fill the trailing bubble — a late update from the other could clobber it.
    if (selectedHotelId !== null) return;

    setMessages((prev) => {
      if (prev.length === 0) return prev;
      const updated = [...prev];
      updated[updated.length - 1] = { role: "assistant", text: searchStream.answer };
      return updated;
    });
  }, [searchStream.answer, selectedHotelId]);

  useEffect(() => {
    // Without this, a failed search leaves the optimistic assistant bubble empty instead of showing the error.
    if (selectedHotelId !== null) return;
    const errorMessage = searchStream.error;
    if (!errorMessage) return;

    setMessages((prev) => {
      if (prev.length === 0) return prev;
      const updated = [...prev];
      updated[updated.length - 1] = { role: "assistant", text: errorMessage };
      return updated;
    });
  }, [searchStream.error, selectedHotelId]);

  useEffect(() => {
    // Guards on the ref, not just `selectedHotelId` — this effect runs before the auto-greet effect appends its bubble.
    if (selectedHotelId === null || greetedHotelIdRef.current !== selectedHotelId) return;

    setMessages((prev) => {
      if (prev.length === 0) return prev;
      const updated = [...prev];
      updated[updated.length - 1] = { role: "assistant", text: addonStream.answer };
      return updated;
    });
  }, [addonStream.answer, selectedHotelId]);

  useEffect(() => {
    if (selectedHotelId === null || greetedHotelIdRef.current !== selectedHotelId) return;
    const errorMessage = addonStream.error;
    if (!errorMessage) return;

    setMessages((prev) => {
      if (prev.length === 0) return prev;
      const updated = [...prev];
      updated[updated.length - 1] = { role: "assistant", text: errorMessage };
      return updated;
    });
  }, [addonStream.error, selectedHotelId]);

  useEffect(() => {
    // No fake "user" bubble — the guest never typed this; the pinned hotel card already makes the context obvious.
    if (selectedHotelId === null || greetedHotelIdRef.current === selectedHotelId) return;
    greetedHotelIdRef.current = selectedHotelId;

    setMessages((prev) => [...prev, { role: "assistant", text: "" }]);
    void addonStream.send(_HOTEL_SELECTED_PROMPT);
    // addonStream is intentionally omitted — new identity every render; only `selectedHotelId` should re-trigger this.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedHotelId]);

  const handleSend = (text: string) => {
    // Guards a race: the trailing bubble matches its reply by array position, so a second send mid-stream would strand it.
    const busy = selectedHotelId !== null ? addonStream.isStreaming : searchStream.isStreaming;
    if (busy) return;

    setMessages((prev) => [...prev, { role: "user", text }, { role: "assistant", text: "" }]);
    if (selectedHotelId !== null) {
      void addonStream.send(text);
      return;
    }
    setSelectedExperienceId(null);
    void searchStream.search(text);
  };

  const handleSelectHotel = (hotel: HotelSummary) => {
    // Same overlap guard as handleSend — a hotel card stays clickable mid-stream, but selecting one then must not race it.
    if (addonStream.isStreaming || searchStream.isStreaming) return;
    setSelectedHotelId(hotel.id);
  };

  // Each package is tagged with its nearest experience — filtering here is what makes a different event card show its own hotels.
  const relevantHotelPackages = searchStream.hotelPackages.filter(
    (pkg) => pkg.experience_id === selectedExperienceId
  );
  const selectedExperience = searchStream.results.find(
    (experience) => experience.id === selectedExperienceId
  );

  const handleNewSearch = () => {
    searchStream.reset();
    setSelectedExperienceId(null);
    setSelectedHotelId(null);
    setMessages([]);
    greetedHotelIdRef.current = null;
  };

  return (
    <section>
      <h2>Find your next experience</h2>
      <p className="hint">Try one, then click the event card, then the hotel card:</p>
      <ul className="hint">
        <li>&quot;aquapark family weekend within 100km of Berlin&quot;</li>
        <li>&quot;romantic musical getaway near Hamburg&quot;</li>
        <li>&quot;zoo safari with the kids near Berlin&quot;</li>
      </ul>
      {selectedHotelId !== null && (
        <>
          <Button type="button" onClick={handleNewSearch}>
            ← New search
          </Button>
          {/* Pinned above the chat, not the footer — a fixed reference point once a hotel is selected. */}
          {selectedExperience && <ExperienceCard experience={selectedExperience} />}
          <HotelPackageList
            packages={relevantHotelPackages}
            selectedId={selectedHotelId}
            onSelect={handleSelectHotel}
            liveAddons={addonStream.addons}
          />
        </>
      )}
      <ChatPanel
        messages={messages}
        onSend={handleSend}
        disabled={selectedHotelId !== null ? addonStream.isStreaming : searchStream.isStreaming}
        placeholder={
          selectedHotelId !== null
            ? "Ask about add-ons, or tell us more about your stay..."
            : 'Try "aquapark family weekend" or "events near Dortmund"'
        }
        footer={
          selectedHotelId === null && (
            <>
              <ResultsList
                results={searchStream.results}
                selectedId={selectedExperienceId}
                onSelect={(experience) => setSelectedExperienceId(experience.id)}
              />
              {/* Filtering by experience_id already yields an empty list where an explicit gate used to be needed. */}
              <HotelPackageList
                packages={relevantHotelPackages}
                selectedId={selectedHotelId}
                onSelect={handleSelectHotel}
                liveAddons={addonStream.addons}
              />
            </>
          )
        }
      />
    </section>
  );
}
