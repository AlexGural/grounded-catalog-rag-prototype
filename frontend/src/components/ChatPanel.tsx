import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import type { ChatMessage } from "../api/types";
import { MessageBubble } from "./MessageBubble";

export function ChatPanel({
  messages,
  onSend,
  disabled,
  placeholder = "Type a message...",
  footer,
}: {
  messages: ChatMessage[];
  onSend: (message: string) => void;
  disabled: boolean;
  placeholder?: string;
  /** Rendered inside the scrollable log, after the messages — e.g. result
   * cards attached to the latest reply, so they scroll with the conversation
   * instead of sitting in a disconnected block below the whole chat widget.
   */
  footer?: ReactNode;
}) {
  const [value, setValue] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, footer]);

  useEffect(() => {
    // Auto-grow with content instead of scrolling inside a fixed one-row box —
    // reset to "auto" first so shrinking (e.g. after send) isn't stuck at the tallest height reached.
    const textarea = textareaRef.current;
    if (!textarea) return;
    textarea.style.height = "auto";
    textarea.style.height = `${textarea.scrollHeight}px`;
  }, [value]);

  const submit = () => {
    if (value.trim().length === 0) return;
    onSend(value.trim());
    setValue("");
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    // Enter sends, Shift+Enter inserts a newline — standard chat convention.
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submit();
    }
  };

  return (
    <div className="chat-panel">
      <div className="chat-log">
        {messages.map((message, index) => (
          <MessageBubble key={`${message.role}-${index}`} message={message} />
        ))}
        {footer}
        <div ref={bottomRef} />
      </div>
      <form
        className="chat-input-shell"
        onSubmit={(event) => {
          event.preventDefault();
          submit();
        }}
      >
        <textarea
          ref={textareaRef}
          className="chat-input"
          placeholder={placeholder}
          value={value}
          onChange={(event) => setValue(event.target.value)}
          onKeyDown={handleKeyDown}
          disabled={disabled}
          rows={1}
        />
        <button type="submit" className="send-button" disabled={disabled} aria-label="Send">
          <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
            <path
              d="M4 12L20 4L13 20L11 13L4 12Z"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinejoin="round"
              strokeLinecap="round"
            />
          </svg>
        </button>
      </form>
    </div>
  );
}
