import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { stubSseFetch } from "../../test/sseMock";
import { SearchPage } from "./SearchPage";

afterEach(() => {
  vi.unstubAllGlobals();
});

async function send(text: string): Promise<void> {
  const user = userEvent.setup();
  render(<SearchPage />);
  await user.type(screen.getByPlaceholderText(/aquapark family weekend/), `${text}{Enter}`);
}

/** A fetch stub whose SSE stream never closes — lets a test hold a request
 * "in flight" indefinitely to exercise overlap guards deterministically. */
function stubPendingSseFetch(): ReturnType<typeof vi.fn> {
  const stream = new ReadableStream<Uint8Array>({ start() {} });
  const fn = vi.fn().mockResolvedValue(new Response(stream, { status: 200 }));
  vi.stubGlobal("fetch", fn);
  return fn;
}

describe("SearchPage — chat-mode search flow", () => {
  it("shows the user's query as a bubble immediately, then fills the assistant reply with streamed tokens and renders result cards", async () => {
    stubSseFetch([
      { event: "session", data: '{"session_id": "s1"}' },
      {
        event: "results",
        data: JSON.stringify([
          {
            id: 5,
            title: "Starlight Express",
            category: "musical",
            city: "Bochum",
            venue: "Starlight Express Theater",
            date_from: "2026-01-01",
            date_to: "2026-12-31",
            price_from: "39.00",
            currency: "EUR",
            distance_km: 17.6,
          },
        ]),
      },
      { event: "token", data: "Great" },
      { event: "token", data: " pick!" },
      { event: "done", data: "" },
    ]);

    await send("events near dortmund");

    expect(await screen.findByText("events near dortmund")).toHaveClass("bubble-user");
    expect(await screen.findByText("Great pick!")).toHaveClass("bubble-assistant");
    expect(screen.getByText("Starlight Express")).toBeInTheDocument();
    expect(screen.getByText(/17.6 km away/)).toBeInTheDocument();
  });

  it("shows the error message in the assistant bubble instead of leaving it empty", async () => {
    // Regression test: the query used to disappear and the reply bubble
    // stayed blank on a failed generation call — this is the fix for that.
    stubSseFetch([
      { event: "session", data: '{"session_id": "s1"}' },
      { event: "results", data: "[]" },
      { event: "error", data: '{"message": "The AI service is temporarily unavailable."}' },
    ]);

    await send("skydiving under $5 in the ocean");

    expect(await screen.findByText("skydiving under $5 in the ocean")).toHaveClass("bubble-user");
    const assistantBubble = await screen.findByText("The AI service is temporarily unavailable.");
    expect(assistantBubble).toHaveClass("bubble-assistant");
  });

  it("keeps prior turns in the chat history when a second message is sent", async () => {
    const user = userEvent.setup();
    stubSseFetch([
      { event: "session", data: '{"session_id": "s1"}' },
      { event: "results", data: "[]" },
      { event: "token", data: "First reply" },
      { event: "done", data: "" },
    ]);
    render(<SearchPage />);

    await user.type(
      screen.getByPlaceholderText(/aquapark family weekend/),
      "aquapark{Enter}"
    );
    await screen.findByText("First reply");

    stubSseFetch([
      { event: "session", data: '{"session_id": "s1"}' },
      { event: "results", data: "[]" },
      { event: "token", data: "Second reply" },
      { event: "done", data: "" },
    ]);
    await user.type(
      screen.getByPlaceholderText(/aquapark family weekend/),
      "actually only in June{Enter}"
    );
    await screen.findByText("Second reply");

    expect(screen.getByText("aquapark")).toBeInTheDocument();
    expect(screen.getByText("First reply")).toBeInTheDocument();
    expect(screen.getByText("actually only in June")).toBeInTheDocument();
    expect(screen.getByText("Second reply")).toBeInTheDocument();
  });

  it("renders no result cards when results are empty", async () => {
    stubSseFetch([
      { event: "session", data: '{"session_id": "s1"}' },
      { event: "results", data: "[]" },
      { event: "token", data: "Nothing matched." },
      { event: "done", data: "" },
    ]);

    await send("something very obscure");

    await screen.findByText("Nothing matched.");
    expect(document.querySelector(".results-grid")).toBeNull();
  });

  it("renders a nearby hotel package immediately when there are no experience results to choose from", async () => {
    stubSseFetch([
      { event: "session", data: '{"session_id": "s1"}' },
      { event: "results", data: "[]" },
      {
        event: "hotel_packages",
        data: JSON.stringify([
          {
            experience_id: null, hotel: { id: 1, name: "Altstadt Hotel Aachen", city: "Aachen" },
            addons: [
              { id: 1, name: "Opera Night Package", description: "Dinner and a show.", price: "123.00", currency: "EUR" },
            ],
          },
        ]),
      },
      { event: "token", data: "Nothing matched, but here's a nearby stay." },
      { event: "done", data: "" },
    ]);

    await send("rest near aachen");

    await screen.findByText("Altstadt Hotel Aachen");
    expect(screen.getByText("Aachen")).toBeInTheDocument();
    expect(screen.getByText("Opera Night Package")).toBeInTheDocument();
  });

  it("hides the hotel package until an experience card is selected, when experience results exist", async () => {
    const user = userEvent.setup();
    stubSseFetch([
      { event: "session", data: '{"session_id": "s1"}' },
      {
        event: "results",
        data: JSON.stringify([
          {
            id: 5,
            title: "Starlight Express",
            category: "musical",
            city: "Bochum",
            venue: "Starlight Express Theater",
            date_from: "2026-01-01",
            date_to: "2026-12-31",
            price_from: "39.00",
            currency: "EUR",
            distance_km: 17.6,
          },
        ]),
      },
      {
        event: "hotel_packages",
        data: JSON.stringify([
          {
            experience_id: 5, hotel: { id: 1, name: "Altstadt Hotel Aachen", city: "Aachen" },
            addons: [
              { id: 1, name: "Opera Night Package", description: "Dinner and a show.", price: "123.00", currency: "EUR" },
            ],
          },
        ]),
      },
      { event: "token", data: "Here's a match." },
      { event: "done", data: "" },
    ]);

    render(<SearchPage />);
    await user.type(
      screen.getByPlaceholderText(/aquapark family weekend/),
      "events near dortmund{Enter}"
    );

    await screen.findByText("Starlight Express");
    expect(screen.queryByText("Altstadt Hotel Aachen")).toBeNull();

    await user.click(screen.getByText("Starlight Express"));

    expect(await screen.findByText("Altstadt Hotel Aachen")).toBeInTheDocument();
  });

  it("shows a different event's own hotel packages when a different event card is clicked", async () => {
    // Regression test: a wide-radius search (e.g. "within 500km of Berlin")
    // can return experiences scattered across different cities, but the
    // hotel package list used to be a single static list shown regardless
    // of which event card was clicked — every event appeared to share the
    // same hotels instead of each having its own nearby ones.
    const user = userEvent.setup();
    stubSseFetch([
      { event: "session", data: '{"session_id": "s1"}' },
      {
        event: "results",
        data: JSON.stringify([
          {
            id: 5,
            title: "Starlight Express",
            category: "musical",
            city: "Bochum",
            venue: "Starlight Express Theater",
            date_from: "2026-01-01",
            date_to: "2026-12-31",
            price_from: "39.00",
            currency: "EUR",
            distance_km: 17.6,
          },
          {
            id: 6,
            title: "Zoo Berlin Safari",
            category: "zoo",
            city: "Berlin",
            venue: "Zoo Berlin",
            date_from: "2026-01-01",
            date_to: "2026-12-31",
            price_from: "22.50",
            currency: "EUR",
            distance_km: 439.0,
          },
        ]),
      },
      {
        event: "hotel_packages",
        data: JSON.stringify([
          { experience_id: 5, hotel: { id: 1, name: "Bochum Hotel", city: "Bochum" }, addons: [] },
          { experience_id: 6, hotel: { id: 2, name: "Berlin Hotel", city: "Berlin" }, addons: [] },
        ]),
      },
      { event: "token", data: "Two options found." },
      { event: "done", data: "" },
    ]);

    render(<SearchPage />);
    await user.type(
      screen.getByPlaceholderText(/aquapark family weekend/),
      "events within 500km of Berlin{Enter}"
    );
    await screen.findByText("Starlight Express");

    await user.click(screen.getByText("Starlight Express"));
    expect(await screen.findByText("Bochum Hotel")).toBeInTheDocument();
    expect(screen.queryByText("Berlin Hotel")).toBeNull();

    await user.click(screen.getByText("Zoo Berlin Safari"));
    expect(await screen.findByText("Berlin Hotel")).toBeInTheDocument();
    expect(screen.queryByText("Bochum Hotel")).toBeNull();
  });

  it("routes to the addon chat once a hotel is selected, and back to search after \"New search\"", async () => {
    // Regression test: selecting a hotel used to have no effect on where
    // follow-up messages went — every message kept hitting
    // /search-experiences, so the reply just re-ran a fresh event search
    // and the hotel selection was silently discarded.
    const user = userEvent.setup();
    const searchFetch = stubSseFetch([
      { event: "session", data: '{"session_id": "s1"}' },
      {
        event: "results",
        data: JSON.stringify([
          {
            id: 5,
            title: "Starlight Express",
            category: "musical",
            city: "Bochum",
            venue: "Starlight Express Theater",
            date_from: "2026-01-01",
            date_to: "2026-12-31",
            price_from: "39.00",
            currency: "EUR",
            distance_km: 17.6,
          },
        ]),
      },
      {
        event: "hotel_packages",
        data: JSON.stringify([
          {
            experience_id: 5, hotel: { id: 1, name: "Altstadt Hotel Aachen", city: "Aachen" },
            addons: [
              { id: 1, name: "Opera Night Package", description: "Dinner and a show.", price: "123.00", currency: "EUR" },
            ],
          },
        ]),
      },
      { event: "token", data: "Here's a match." },
      { event: "done", data: "" },
    ]);

    const { container } = render(<SearchPage />);
    await user.type(
      screen.getByPlaceholderText(/aquapark family weekend/),
      "events near dortmund{Enter}"
    );
    await screen.findByText("Starlight Express");
    await user.click(screen.getByText("Starlight Express"));
    await screen.findByText("Altstadt Hotel Aachen");
    expect(searchFetch.mock.calls[0][0]).toBe("/api/search-experiences");

    const addonFetch = stubSseFetch([
      { event: "session", data: '{"session_id": "s1"}' },
      {
        event: "addons",
        data: JSON.stringify([
          { id: 2, name: "Kids Welcome Pack", description: "Gift for kids.", price: "15.00", currency: "EUR" },
        ]),
      },
      { event: "token", data: "Traveling with kids? We have a welcome pack!" },
      { event: "done", data: "" },
    ]);

    await user.click(screen.getByText("Altstadt Hotel Aachen"));

    expect(
      await screen.findByText("Traveling with kids? We have a welcome pack!")
    ).toHaveClass("bubble-assistant");
    expect(screen.getByText("Kids Welcome Pack")).toBeInTheDocument();
    expect(addonFetch.mock.calls[0][0]).toBe("/api/recommend-addons/1");
    // Regression test: selecting a hotel replaces the whole footer (where
    // the event card used to live) with nothing, so the chosen event
    // disappeared entirely instead of staying visible for context.
    expect(screen.getByText("Starlight Express")).toBeInTheDocument();

    await user.type(
      screen.getByPlaceholderText(/Ask about add-ons/),
      "we have 2 kids{Enter}"
    );
    await screen.findByText("we have 2 kids");

    expect(addonFetch.mock.calls[1][0]).toBe("/api/recommend-addons/1");

    // Regression test: a follow-up question used to be appended ABOVE the
    // hotel package cards (they lived in the chat log's trailing footer,
    // always rendered after every message) instead of below them — the
    // cards are now pinned above the chat log entirely, so new turns always
    // land after them in the DOM.
    expect(container.innerHTML.indexOf("Altstadt Hotel Aachen")).toBeLessThan(
      container.innerHTML.indexOf("we have 2 kids")
    );

    await user.click(screen.getByText("← New search"));

    expect(screen.queryByText("events near dortmund")).toBeNull();
    expect(screen.queryByText("← New search")).toBeNull();
    expect(
      screen.getByPlaceholderText(/aquapark family weekend/)
    ).toBeInTheDocument();
  });

  it("hides the hotel package after \"New search\" even when the prior search had zero experience results", async () => {
    // Regression test: "New search" reset the local selection state but not
    // useSearchStream's own `results`/`hotelPackages` — with a prior search
    // that found zero experiences (results: []), the "no experience results
    // → show a hotel package anyway" fallback gate reads `results.length ===
    // 0` as true regardless of WHY it's empty (a genuine no-match, or just
    // stale state left over after a reset), so the old card reappeared
    // immediately after clicking "New search".
    const user = userEvent.setup();
    stubSseFetch([
      { event: "session", data: '{"session_id": "s1"}' },
      { event: "results", data: "[]" },
      {
        event: "hotel_packages",
        data: JSON.stringify([
          { experience_id: null, hotel: { id: 1, name: "Altstadt Hotel Aachen", city: "Aachen" }, addons: [] },
        ]),
      },
      { event: "token", data: "Nothing matched, but here's a nearby stay." },
      { event: "done", data: "" },
    ]);

    render(<SearchPage />);
    await user.type(
      screen.getByPlaceholderText(/aquapark family weekend/),
      "rest near aachen{Enter}"
    );
    await screen.findByText("Altstadt Hotel Aachen");
    await user.click(screen.getByText("Altstadt Hotel Aachen"));
    await screen.findByText("← New search");

    await user.click(screen.getByText("← New search"));

    expect(screen.queryByText("Altstadt Hotel Aachen")).toBeNull();
    expect(document.querySelector(".hotel-packages")).toBeNull();
  });

  it("ignores a second hotel selection while the first one's reply is still streaming", async () => {
    // Regression test: the trailing "assistant is typing" bubble is matched
    // to its reply by array position, not by an id. Selecting a second
    // hotel before the first reply finished used to append another pending
    // bubble that the (single, shared) addon stream's answer-sync effect
    // could never reach — the first bubble's typing-dot loader then spun
    // forever, since only the LAST bubble in the array ever gets filled in.
    const user = userEvent.setup();
    stubSseFetch([
      { event: "session", data: '{"session_id": "s1"}' },
      { event: "results", data: "[]" },
      {
        event: "hotel_packages",
        data: JSON.stringify([
          { experience_id: null, hotel: { id: 1, name: "Altstadt Hotel Aachen", city: "Aachen" }, addons: [] },
          { experience_id: null, hotel: { id: 2, name: "Berlin Grand Hotel", city: "Berlin" }, addons: [] },
        ]),
      },
      { event: "token", data: "Two stays nearby." },
      { event: "done", data: "" },
    ]);

    render(<SearchPage />);
    await user.type(
      screen.getByPlaceholderText(/aquapark family weekend/),
      "romantic weekend{Enter}"
    );
    await screen.findByText("Altstadt Hotel Aachen");
    // Cards render as soon as results arrive, well before the reply text
    // finishes streaming — wait for the reply too, so the click below tests
    // the intended race (a second hotel click while the ADDON reply is
    // pending), not an incidental one (selecting a hotel before the search
    // reply itself even finished).
    await screen.findByText("Two stays nearby.");

    const addonFetch = stubPendingSseFetch();
    await user.click(screen.getByText("Altstadt Hotel Aachen"));
    // The reply never arrives (the stream is held open) — the pending
    // bubble's typing-dot loader stays up, and the first hotel stays busy.
    // Exactly one pending bubble (the addon greet's placeholder) — the
    // search reply bubble must still hold its real text, not get stomped.
    expect(document.querySelectorAll(".bubble-pending")).toHaveLength(1);
    expect(screen.getByText("Two stays nearby.")).toBeInTheDocument();

    await user.click(screen.getByText("Berlin Grand Hotel"));

    // Only the one call from selecting the first hotel — the second click
    // was ignored while streaming, so it never fired a competing request.
    expect(addonFetch).toHaveBeenCalledTimes(1);
    expect(document.querySelectorAll(".bubble-pending")).toHaveLength(1);
  });

  it("renders nothing for hotel packages when the list is empty", async () => {
    stubSseFetch([
      { event: "session", data: '{"session_id": "s1"}' },
      { event: "results", data: "[]" },
      { event: "hotel_packages", data: "[]" },
      { event: "token", data: "Nothing nearby either." },
      { event: "done", data: "" },
    ]);

    await send("something very obscure");

    await screen.findByText("Nothing nearby either.");
    expect(document.querySelector(".hotel-packages")).toBeNull();
  });
});
