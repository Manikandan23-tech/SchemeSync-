import { useEffect, useRef } from "react";
import type { ChatMessageData } from "./ChatMessage";
import ChatMessage from "./ChatMessage";
import TypingIndicator from "./TypingIndicator";

export default function ChatWindow({
  messages,
  typing,
}: {
  messages: ChatMessageData[];
  typing?: boolean;
}) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, typing]);

  return (
    <div className="flex max-h-[calc(100vh-16rem)] min-h-[26rem] flex-col gap-4 overflow-y-auto px-4 py-4">
      {messages.map((message) => (
        <ChatMessage key={message.id} message={message} />
      ))}
      {typing && (
        <div className="flex justify-start">
          <div className="rounded-2xl rounded-bl-sm border border-slate-200 bg-white px-4 py-2 shadow-sm">
            <TypingIndicator />
          </div>
        </div>
      )}
      <div ref={bottomRef} />
    </div>
  );
}