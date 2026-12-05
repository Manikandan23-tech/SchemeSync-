/// Session persistence for the chat page.
///
/// The backend stores the structured profile/requirement and full message
/// history per session; this store only keeps the active session id plus a
/// snapshot of the last profile/requirement so the sidebars recover instantly
/// on a page refresh.

import type { ChatQuestion, Profile, Requirement } from "../types";

const SESSION_KEY = "eduguide.chat.sessionId";
const PROFILE_KEY = "eduguide.chat.profile";
const REQUIREMENT_KEY = "eduguide.chat.requirement";
const QUESTION_KEY = "eduguide.chat.question";

export function storeChatSession(sessionId: string): void {
  sessionStorage.setItem(SESSION_KEY, sessionId);
}

export function loadChatSession(): string | null {
  return sessionStorage.getItem(SESSION_KEY);
}

export function clearChatSession(): void {
  sessionStorage.removeItem(SESSION_KEY);
  sessionStorage.removeItem(PROFILE_KEY);
  sessionStorage.removeItem(REQUIREMENT_KEY);
  sessionStorage.removeItem(QUESTION_KEY);
}

export function storeChatProfile(profile: Partial<Profile>): void {
  sessionStorage.setItem(PROFILE_KEY, JSON.stringify(profile));
}

export function loadChatProfile(): Partial<Profile> | null {
  const raw = sessionStorage.getItem(PROFILE_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as Partial<Profile>;
  } catch {
    return null;
  }
}

export function storeChatRequirement(requirement: Requirement): void {
  sessionStorage.setItem(REQUIREMENT_KEY, JSON.stringify(requirement));
}

export function loadChatRequirement(): Requirement | null {
  const raw = sessionStorage.getItem(REQUIREMENT_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as Requirement;
  } catch {
    return null;
  }
}

export function storeChatQuestion(question: ChatQuestion | null): void {
  if (question) {
    sessionStorage.setItem(QUESTION_KEY, JSON.stringify(question));
  } else {
    sessionStorage.removeItem(QUESTION_KEY);
  }
}

export function loadChatQuestion(): ChatQuestion | null {
  const raw = sessionStorage.getItem(QUESTION_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as ChatQuestion;
  } catch {
    return null;
  }
}
