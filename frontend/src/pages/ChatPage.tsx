
import { useEffect, useMemo, useRef, useState } from "react";
import Header from "../components/Header";
import ChatWindow from "../components/chat/ChatWindow";
import type { ChatMessageData } from "../components/chat/ChatMessage";
import ChatInput from "../components/chat/ChatInput";
import QuickReplies, { type QuickReply } from "../components/chat/QuickReplies";

import {
  clearChatSession,
  loadChatProfile,
  loadChatQuestion,
  loadChatRequirement,
  loadChatSession,
  storeChatProfile,
  storeChatQuestion,
  storeChatRequirement,
  storeChatSession,
} from "../lib/chatStore";

import { storeRecommendations } from "../lib/recommendationStore";
import { setUserId } from "../lib/userStore";
import { getChatHistory, sendChatMessage } from "../services/chatApi";
import type { ChatQuestion, Profile, Requirement } from "../types";

const WELCOME_MESSAGE =
  "Hi! I'm SchemeSync. I can help you find scholarships, education loans, government schemes, fellowships and grants. What are you looking for today?";

const INITIAL_REPLIES: QuickReply[] = [
  { label: "Scholarships", message: "I need a scholarship" },
  { label: "Education Loans", message: "I need an education loan" },
  { label: "Government Schemes", message: "Show me government schemes" },
  { label: "Fellowships", message: "I need funding for research" },
  { label: "All Opportunities", message: "Show me everything" },
];

const TYPE_REPLY_MESSAGES: Record<string, string> = {
  scholarships: "I need a scholarship",
  "education loans": "I need an education loan",
  "government schemes": "Show me government schemes",
  fellowships: "I need a fellowship",
  grants: "I need a grant",
  all: "Show me everything",
};

function optionToMessage(question: ChatQuestion, label: string): string {
  if (question.field === "opportunity_type") {
    return TYPE_REPLY_MESSAGES[label.toLowerCase()] ?? label;
  }

  return label;
}

function prepareAnswer(question: ChatQuestion | null, text: string): string {
  const trimmed = text.trim();

  if (!question || !/^\d+(\.\d+)?$/.test(trimmed)) {
    return trimmed;
  }

  const value = Number(trimmed);

  switch (question.field) {
    case "percentage":
      return `I scored ${value}%`;

    case "age":
      return `I am ${value} years old`;

    case "annual_income":
      return value <= 100
        ? `My income is ${value} lakh`
        : `My income is ${value}`;

    default:
      return trimmed;
  }
}

function normalizeRequirement(
  value: Partial<Requirement> | null
): Requirement {
  return {
    opportunity_types: [],
    ...(value ?? {}),
  };
}

let idCounter = 0;

function nextId(): string {
  idCounter += 1;
  return `msg-${Date.now()}-${idCounter}`;
}

export default function ChatPage() {
  const [messages, setMessages] = useState<ChatMessageData[]>([]);

  const [sessionId, setSessionId] = useState<string | null>(
    () => loadChatSession()
  );

  const [profile, setProfile] = useState<Partial<Profile>>(
    () => loadChatProfile() ?? {}
  );

  const [requirement, setRequirement] = useState<Requirement>(() =>
    normalizeRequirement(loadChatRequirement())
  );

  const [pendingQuestion, setPendingQuestion] =
    useState<ChatQuestion | null>(() => loadChatQuestion());

  const [sending, setSending] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [chatError, setChatError] = useState<string | null>(null);

  const hydratedRef = useRef(false);

  // Restore previous conversation.
  useEffect(() => {
    if (hydratedRef.current) return;

    hydratedRef.current = true;

    const saved = loadChatSession();

    if (!saved) {
      setMessages([
        {
          id: nextId(),
          role: "assistant",
          content: WELCOME_MESSAGE,
        },
      ]);
      setLoadingHistory(false);
      return;
    }

    let active = true;

    getChatHistory(saved)
      .then((history) => {
        if (!active) return;

        const restored = history.messages.map((message) => ({
          id: nextId(),
          role: message.role as ChatMessageData["role"],
          content: message.content,
        }));

        setMessages(
          restored.length > 0
            ? restored
            : [
                {
                  id: nextId(),
                  role: "assistant",
                  content: WELCOME_MESSAGE,
                },
              ]
        );
      })
      .catch(() => {
        if (!active) return;

        clearChatSession();
        setSessionId(null);

        setMessages([
          {
            id: nextId(),
            role: "assistant",
            content: WELCOME_MESSAGE,
          },
        ]);
      })
      .finally(() => {
        if (active) setLoadingHistory(false);
      });

    return () => {
      active = false;
    };
  }, []);

  // Dynamic quick replies.
  const quickReplies = useMemo<QuickReply[]>(() => {
    if (pendingQuestion?.options?.length) {
      return pendingQuestion.options.map((label) => ({
        label,
        message: optionToMessage(pendingQuestion, label),
      }));
    }

    if (!pendingQuestion && messages.length <= 1) {
      return INITIAL_REPLIES;
    }

    return [];
  }, [pendingQuestion, messages.length]);

  // Send chat message.
  async function handleSend(text: string) {
    const answer = prepareAnswer(pendingQuestion, text);

    if (!answer || sending || loadingHistory) return;

    setChatError(null);

    const userMessage: ChatMessageData = {
      id: nextId(),
      role: "user",
      content: answer,
    };

    setMessages((previous) => [...previous, userMessage]);
    setSending(true);

    try {
      const result = await sendChatMessage(answer, sessionId);

      setSessionId(result.session_id);
      storeChatSession(result.session_id);

      const nextProfile = result.profile ?? {};
      const nextRequirement = normalizeRequirement(result.requirement);

      setProfile(nextProfile);
      setRequirement(nextRequirement);

      storeChatProfile(nextProfile);
      storeChatRequirement(nextRequirement);

      if (typeof nextProfile.id === "number") {
        setUserId(nextProfile.id);
      }

      setPendingQuestion(result.question);
      storeChatQuestion(result.question);

      if (result.recommendations.length > 0) {
        storeRecommendations({
          recommendations: result.recommendations,
          total_found: result.total_found,
        });
      }

      const assistantMessage: ChatMessageData = {
        id: nextId(),
        role: "assistant",
        content: result.message,
        recommendations:
          result.recommendations.length > 0
            ? result.recommendations
            : undefined,
        total: result.total_found,
      };

      setMessages((previous) => [...previous, assistantMessage]);
    } catch {
      setChatError(
        "Your message could not be sent. Check your connection and try again."
      );

      setMessages((previous) => [
        ...previous,
        {
          id: nextId(),
          role: "assistant",
          content:
            "I'm having trouble reaching the assistant right now. Please try sending your message again.",
        },
      ]);
    } finally {
      setSending(false);
    }
  }

  // Start a fresh conversation.
  function startNewConversation() {
    if (sending) return;

    clearChatSession();

    setSessionId(null);
    setProfile({});
    setRequirement({ opportunity_types: [] });
    setPendingQuestion(null);
    setChatError(null);

    storeChatProfile({});
    storeChatRequirement({ opportunity_types: [] });
    storeChatQuestion(null);

    setMessages([
      {
        id: nextId(),
        role: "assistant",
        content: WELCOME_MESSAGE,
      },
    ]);
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Header />

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:py-8">

        {/* Page heading */}
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-indigo-600">
              Your AI assistant
            </p>

            <h1 className="mt-1 text-2xl font-bold text-slate-900">
              Chat with SchemeSync
            </h1>

            <p className="mt-2 text-sm text-slate-600">
              Tell us about your education goals. We'll help you explore
              relevant funding opportunities.
            </p>
          </div>

          <button
            type="button"
            onClick={startNewConversation}
            disabled={sending}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50"
          >
            + New conversation
          </button>
        </div>

        {/* Full-width chatbot */}
        <div className="mt-6">
          <section className="mx-auto flex min-h-[700px] w-full max-w-5xl flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">

            {/* Chat header */}
            <div className="flex items-center gap-3 border-b border-slate-200 px-5 py-4">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-sm font-bold text-white">
                EG
              </div>

              <div>
                <h2 className="text-sm font-semibold text-slate-900">
                  SchemeSync Assistant
                </h2>

                <p className="mt-0.5 text-xs text-slate-500">
                  Education funding assistant
                </p>
              </div>

              <span className="ml-auto rounded-full bg-green-50 px-3 py-1 text-xs font-medium text-green-700">
                Ready
              </span>
            </div>

            {/* Chat messages */}
            <div className="min-h-[450px] flex-1">
              {loadingHistory ? (
                <div className="flex h-full min-h-[450px] items-center justify-center">
                  <p className="text-sm text-slate-500">
                    Restoring your conversation...
                  </p>
                </div>
              ) : (
                <ChatWindow
                  messages={messages}
                  typing={sending}
                />
              )}
            </div>

            {/* Quick replies */}
            {!loadingHistory && (
              <QuickReplies
                replies={quickReplies}
                onPick={handleSend}
                disabled={sending}
              />
            )}

            {/* Error message */}
            {chatError && (
              <div
                role="alert"
                className="mx-4 mb-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700"
              >
                {chatError}
              </div>
            )}

            {/* Chat input */}
            <div className="border-t border-slate-200 bg-white p-3 sm:p-4">
              <ChatInput
                onSend={handleSend}
                disabled={sending || loadingHistory}
                placeholder={
                  pendingQuestion?.input_type === "number"
                    ? "Enter your answer, e.g. 82"
                    : "Ask SchemeSync anything..."
                }
              />

              <p className="mt-2 text-center text-xs text-slate-400">
                Check official sources before applying for any opportunity.
              </p>
            </div>

          </section>
        </div>
      </main>
    </div>
  );
}
