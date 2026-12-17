import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { stubSseFetch } from "../../test/sseMock";
import { PackageChat } from "./PackageChat";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("PackageChat — addon recommendation chat flow", () => {
  it("shows the user's message immediately and fills the reply with streamed tokens", async () => {
    const user = userEvent.setup();
    stubSseFetch([
      { event: "session", data: '{"session_id": "s1"}' },
      {
        event: "addons",
        data: JSON.stringify([
          { id: 1, name: "Spa Evening", description: "Relax", price: "49.00", currency: "EUR" },
        ]),
      },
      { event: "token", data: "Perfect" },
      { event: "token", data: " for two." },
      { event: "done", data: "" },
    ]);
    render(<PackageChat hotelId={1} initialSessionId={null} />);

    await user.type(screen.getByPlaceholderText("Type a message..."), "romantic trip{Enter}");

    expect(await screen.findByText("romantic trip")).toHaveClass("bubble-user");
    expect(await screen.findByText("Perfect for two.")).toHaveClass("bubble-assistant");
    expect(screen.getByText("Spa Evening")).toBeInTheDocument();
  });

  it("fills the reply bubble with the error message instead of leaving it empty", async () => {
    const user = userEvent.setup();
    stubSseFetch([
      { event: "session", data: '{"session_id": "s1"}' },
      { event: "addons", data: "[]" },
      { event: "error", data: '{"message": "The AI service is temporarily unavailable."}' },
    ]);
    render(<PackageChat hotelId={1} initialSessionId={null} />);

    await user.type(screen.getByPlaceholderText("Type a message..."), "romantic trip{Enter}");

    const assistantBubble = await screen.findByText("The AI service is temporarily unavailable.");
    expect(assistantBubble).toHaveClass("bubble-assistant");
  });

  it("re-enables the input for the next turn once a reply finishes streaming", async () => {
    const user = userEvent.setup();
    stubSseFetch([
      { event: "session", data: '{"session_id": "s1"}' },
      { event: "addons", data: "[]" },
      { event: "token", data: "..." },
      { event: "done", data: "" },
    ]);
    render(<PackageChat hotelId={1} initialSessionId={null} />);

    const textarea = screen.getByPlaceholderText("Type a message...");
    await user.type(textarea, "romantic trip{Enter}");
    await screen.findByText("...");

    expect(textarea).not.toBeDisabled();
    expect(screen.getByRole("button", { name: "Send" })).not.toBeDisabled();
  });
});
