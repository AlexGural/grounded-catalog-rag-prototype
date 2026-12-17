import type { ChatMessage } from "../api/types";

export function MessageBubble({ message }: { message: ChatMessage }) {
  if (message.role === "assistant" && message.text === "") {
    return (
      <div className="bubble bubble-assistant bubble-pending" aria-label="Assistant is typing">
        <span className="typing-dot" />
        <span className="typing-dot" />
        <span className="typing-dot" />
      </div>
    );
  }
  return <p className={`bubble bubble-${message.role}`}>{message.text}</p>;
}
