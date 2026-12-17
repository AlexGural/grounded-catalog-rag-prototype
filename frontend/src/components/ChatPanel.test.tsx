import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { ChatMessage } from "../api/types";
import { ChatPanel } from "./ChatPanel";

const MESSAGES: ChatMessage[] = [
  { role: "user", text: "romantic trip for two" },
  { role: "assistant", text: "Great choice — here's what I found." },
];

describe("ChatPanel", () => {
  it("renders each message as a bubble with the right role class", () => {
    render(<ChatPanel messages={MESSAGES} onSend={vi.fn()} disabled={false} />);

    const userBubble = screen.getByText("romantic trip for two");
    const assistantBubble = screen.getByText("Great choice — here's what I found.");
    expect(userBubble).toHaveClass("bubble-user");
    expect(assistantBubble).toHaveClass("bubble-assistant");
  });

  it("sends the trimmed message on Enter and clears the input", async () => {
    const user = userEvent.setup();
    const onSend = vi.fn();
    render(<ChatPanel messages={[]} onSend={onSend} disabled={false} />);

    const textarea = screen.getByPlaceholderText("Type a message...");
    await user.type(textarea, "  a romantic trip  {Enter}");

    expect(onSend).toHaveBeenCalledOnce();
    expect(onSend).toHaveBeenCalledWith("a romantic trip");
    expect(textarea).toHaveValue("");
  });

  it("inserts a newline on Shift+Enter instead of sending", async () => {
    const user = userEvent.setup();
    const onSend = vi.fn();
    render(<ChatPanel messages={[]} onSend={onSend} disabled={false} />);

    const textarea = screen.getByPlaceholderText("Type a message...");
    await user.type(textarea, "line one{Shift>}{Enter}{/Shift}line two");

    expect(onSend).not.toHaveBeenCalled();
    expect(textarea).toHaveValue("line one\nline two");
  });

  it("does not send a whitespace-only message", async () => {
    const user = userEvent.setup();
    const onSend = vi.fn();
    render(<ChatPanel messages={[]} onSend={onSend} disabled={false} />);

    await user.type(screen.getByPlaceholderText("Type a message..."), "   {Enter}");

    expect(onSend).not.toHaveBeenCalled();
  });

  it("disables the input and send button while streaming", () => {
    render(<ChatPanel messages={[]} onSend={vi.fn()} disabled={true} />);

    expect(screen.getByPlaceholderText("Type a message...")).toBeDisabled();
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
  });

  it("shows a typing indicator for a pending (empty) assistant message", () => {
    render(
      <ChatPanel
        messages={[
          { role: "user", text: "romantic trip for two" },
          { role: "assistant", text: "" },
        ]}
        onSend={vi.fn()}
        disabled={true}
      />
    );

    expect(screen.getByLabelText("Assistant is typing")).toBeInTheDocument();
  });

  it("renders the footer inside the scrollable log, after the messages", () => {
    render(
      <ChatPanel
        messages={MESSAGES}
        onSend={vi.fn()}
        disabled={false}
        footer={<div data-testid="attached-results">3 matches</div>}
      />
    );

    expect(screen.getByTestId("attached-results")).toBeInTheDocument();
  });

  it("uses a custom placeholder when provided", () => {
    render(
      <ChatPanel
        messages={[]}
        onSend={vi.fn()}
        disabled={false}
        placeholder='Try "aquapark family weekend"'
      />
    );

    expect(screen.getByPlaceholderText('Try "aquapark family weekend"')).toBeInTheDocument();
  });
});
