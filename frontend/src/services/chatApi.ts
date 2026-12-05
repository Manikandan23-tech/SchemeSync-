import api from "./api";
import type { ChatHistoryResponse, ChatResponse } from "../types";

export async function sendChatMessage(
  message: string,
  sessionId?: string | null
): Promise<ChatResponse> {
  const { data } = await api.post<ChatResponse>("/api/chat", {
    message,
    ...(sessionId ? { session_id: sessionId } : {}),
  });
  return data;
}

export async function getChatHistory(
  sessionId: string
): Promise<ChatHistoryResponse> {
  const { data } = await api.get<ChatHistoryResponse>(
    `/api/chat/${sessionId}/history`
  );
  return data;
}
