import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PackagePage } from "./PackagePage";

afterEach(() => {
  vi.unstubAllGlobals();
});

function stubHotelsThenGreeting(): void {
  const hotelsResponse = new Response(
    JSON.stringify([
      { id: 1, name: "Grand Hotel", city: "Berlin" },
      { id: 2, name: "Seaside Inn", city: "Hamburg" },
    ]),
    { status: 200 }
  );
  const greetingRaw =
    'event: session\ndata: {"session_id": "s1"}\n\n' +
    'event: addons\ndata: [{"id": 1, "name": "Spa Evening", "description": "Relax", ' +
    '"price": "49.00", "currency": "EUR"}]\n\n' +
    "event: token\ndata: Welcome to Grand Hotel!\n\n" +
    "event: done\ndata: \n\n";
  const greetingResponse = new Response(
    new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(new TextEncoder().encode(greetingRaw));
        controller.close();
      },
    }),
    { status: 200 }
  );

  const fetchMock = vi.fn((url: string) => {
    if (url.includes("/hotels")) return Promise.resolve(hotelsResponse.clone());
    return Promise.resolve(greetingResponse);
  });
  vi.stubGlobal("fetch", fetchMock);
}

describe("PackagePage — proactive greeting (Feature C)", () => {
  it("loads hotels, auto-selects the first one, and fires the greeting without any user input", async () => {
    stubHotelsThenGreeting();

    render(<PackagePage />);

    expect(await screen.findByText("Welcome to Grand Hotel!")).toBeInTheDocument();
    expect(screen.getByText("Spa Evening")).toBeInTheDocument();
    expect(screen.getByRole("combobox")).toHaveValue("1");
  });

  it("lists every hotel in the dropdown", async () => {
    stubHotelsThenGreeting();

    render(<PackagePage />);
    await screen.findByText("Welcome to Grand Hotel!");

    expect(screen.getByRole("option", { name: "Grand Hotel — Berlin" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Seaside Inn — Hamburg" })).toBeInTheDocument();
  });
});
