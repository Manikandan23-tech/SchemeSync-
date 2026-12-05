import type { RecommendationItem } from "../../types";
import RecommendationList from "./RecommendationList";

export interface ChatMessageData {
  id: string;
  role: "user" | "assistant";
  content: string;
  recommendations?: RecommendationItem[];
  total?: number;
}

export default function ChatMessage({ message }: { message: ChatMessageData }) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[78%] rounded-2xl rounded-br-sm bg-indigo-600 px-4 py-2.5 text-sm text-white shadow-sm">
          {message.content}
        </div>
      </div>
    );
  }

  return (
    <div className="flex justify-start">
      <div className="max-w-[85%] rounded-2xl rounded-bl-sm border border-slate-200 bg-white px-4 py-2.5 shadow-sm">
        <div className="flex items-center gap-2 text-xs text-slate-500">
          <span className="flex h-6 w-6 items-center justify-center rounded-full bg-indigo-600 text-[10px] font-bold text-white">
            EG
          </span>
          SchemeSync
        </div>
        <p className="mt-1.5 whitespace-pre-line text-sm text-slate-800">
          {message.content}
        </p>
        {message.recommendations && message.recommendations.length > 0 && (
          <RecommendationList
            recommendations={message.recommendations}
            total={message.total ?? message.recommendations.length}
          />
        )}
      </div>
    </div>
  );
}