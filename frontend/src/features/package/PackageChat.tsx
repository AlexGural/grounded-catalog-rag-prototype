import { useEffect, useState } from "react";
import { useAddonStream } from "../../api/useAddonStream";
import type { ChatMessage } from "../../api/types";
import { AddonGrid } from "../../components/AddonGrid";
import { ChatPanel } from "../../components/ChatPanel";

/**
 * Keyed by `hotelId` in the parent (see PackagePage) so switching hotels
 * remounts this component — a fresh `useAddonStream` (and its session_id)
 * instead of stale chat state leaking across hotels.
 */
export function PackageChat({
  hotelId,
  initialSessionId,
}: {
  hotelId: number;
  initialSessionId: string | null;
}) {
  const addonStream = useAddonStream(hotelId, initialSessionId);
  const [messages, setMessages] = useState<ChatMessage[]>([]);

  useEffect(() => {
    setMessages((prev) => {
      if (prev.length === 0) return prev;
      const updated = [...prev];
      updated[updated.length - 1] = { role: "assistant", text: addonStream.answer };
      return updated;
    });
  }, [addonStream.answer]);

  useEffect(() => {
    // Without this, a failed extraction leaves the optimistic assistant bubble empty instead of showing the error.
    const errorMessage = addonStream.error;
    if (!errorMessage) return;

    setMessages((prev) => {
      if (prev.length === 0) return prev;
      const updated = [...prev];
      updated[updated.length - 1] = { role: "assistant", text: errorMessage };
      return updated;
    });
  }, [addonStream.error]);

  const handleSend = (text: string) => {
    setMessages((prev) => [...prev, { role: "user", text }, { role: "assistant", text: "" }]);
    void addonStream.send(text);
  };

  return (
    <ChatPanel
      messages={messages}
      onSend={handleSend}
      disabled={addonStream.isStreaming}
      footer={<AddonGrid addons={addonStream.addons} />}
    />
  );
}
