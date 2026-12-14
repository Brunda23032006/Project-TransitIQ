import { useState, useRef, useEffect } from "react";
import { api } from "../services/api";

interface ChatMessage {
  id: string;
  sender: "user" | "assistant";
  text: string;
  timestamp: string;
  cards?: Array<{
    type: string;
    title?: string;
    route_number?: string;
    route_name?: string;
    origin?: string;
    destination?: string;
    distance_km?: number;
    fare?: number;
    duration_min?: number;
    has_disruption?: boolean;
    skipped_stop?: string;
    alternative_stop?: string | null;
    valid_until?: string;
    notes?: string | null;
  }>;
}

const INITIAL_MESSAGES: ChatMessage[] = [
  {
    id: "welcome",
    sender: "assistant",
    text: "Namaskara! I am your **TransitIQ Assistant** for Mysore City Buses.\n\nI can help you plan journeys, compute official fares, check active road diversions, and log complaints.",
    timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
  },
];

const SUGGESTIONS = [
  "Can I board at Mysore Palace today?",
  "What is the fare from City Bus Stand to Infosys?",
  "Tell me about Route 201 to Chamundi Hill",
  "How to go from Railway Station to KRS Dam?",
  "Route 119 was 30 minutes late and overcrowded",
];

export default function Assistant() {
  const [messages, setMessages] = useState<ChatMessage[]>(INITIAL_MESSAGES);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, loading]);

  const handleSend = async (messageText = input) => {
    const trimmed = messageText.trim();
    if (!trimmed || loading) return;

    const userMsg: ChatMessage = {
      id: `user-${Date.now()}`,
      sender: "user",
      text: trimmed,
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      const res = await api.chatAssistant(trimmed);
      const assistantMsg: ChatMessage = {
        id: `assistant-${Date.now()}`,
        sender: "assistant",
        text: res.reply,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        cards: res.cards as any,
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          sender: "assistant",
          text: "I am having difficulty connecting to the TransitIQ transport database right now. Please try again shortly.",
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto flex h-[calc(100vh-120px)] max-w-4xl flex-col rounded-2xl border border-slate-200 bg-white shadow-xs overflow-hidden">
      {/* Top Header */}
      <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50/80 px-6 py-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-600 font-bold text-white shadow-xs">
            IQ
          </div>
          <div>
            <h1 className="text-base font-bold text-slate-900">TransitIQ Assistant</h1>
            <p className="text-xs text-slate-500">
              Grounded in Mysore KSRTC database &amp; active road diversions
            </p>
          </div>
        </div>
        <button
          onClick={() => setMessages(INITIAL_MESSAGES)}
          className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
        >
          Clear Chat
        </button>
      </div>

      {/* Messages Scroll Area */}
      <div className="flex-1 overflow-y-auto p-6 space-y-4">
        {messages.map((m) => {
          const isUser = m.sender === "user";
          return (
            <div
              key={m.id}
              className={`flex flex-col ${isUser ? "items-end" : "items-start"}`}
            >
              <div
                className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-xs ${
                  isUser
                    ? "bg-blue-600 text-white rounded-br-none"
                    : "bg-slate-100 text-slate-900 rounded-bl-none"
                }`}
              >
                <div className="whitespace-pre-wrap">{m.text}</div>

                {/* Render Cards inside Assistant bubble */}
                {m.cards && m.cards.length > 0 && (
                  <div className="mt-3 space-y-2">
                    {m.cards.map((c, idx) => {
                      if (c.type === "diversion_alert") {
                        return (
                          <div
                            key={idx}
                            className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950"
                          >
                            <p className="font-bold text-amber-900">⚠️ {c.title}</p>
                            <p className="mt-1">
                              <strong>Skipped Stop:</strong> {c.skipped_stop}
                            </p>
                            {c.alternative_stop && (
                              <p className="mt-0.5 text-emerald-800 font-semibold">
                                ✓ Board at: {c.alternative_stop}
                              </p>
                            )}
                            {c.valid_until && (
                              <p className="mt-0.5 text-slate-500 text-[10px]">
                                Valid until: {c.valid_until}
                              </p>
                            )}
                          </div>
                        );
                      }

                      if (c.type === "journey_card") {
                        return (
                          <div
                            key={idx}
                            className="rounded-xl border border-blue-200 bg-white p-3 text-xs text-slate-900 shadow-xs"
                          >
                            <div className="flex items-center justify-between font-bold">
                              <span className="rounded-md bg-blue-600 px-2 py-0.5 text-white">
                                Route {c.route_number}
                              </span>
                              <span className="text-sm font-extrabold text-slate-900">
                                ₹{c.fare?.toFixed(2)}
                              </span>
                            </div>
                            <p className="mt-1 font-semibold text-slate-800">{c.route_name}</p>
                            <div className="mt-1 flex gap-4 text-slate-500">
                              <span>Distance: {c.distance_km} km</span>
                              <span>Duration: ~{c.duration_min} mins</span>
                            </div>
                          </div>
                        );
                      }

                      return null;
                    })}
                  </div>
                )}
              </div>
              <span className="mt-1 px-1 text-[10px] text-slate-400">{m.timestamp}</span>
            </div>
          );
        })}

        {loading && (
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <div className="flex space-x-1">
              <div className="h-2 w-2 rounded-full bg-slate-400 animate-bounce" />
              <div className="h-2 w-2 rounded-full bg-slate-400 animate-bounce delay-100" />
              <div className="h-2 w-2 rounded-full bg-slate-400 animate-bounce delay-200" />
            </div>
            <span>Consulting TransitIQ transport database...</span>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Quick Prompts Ticker */}
      <div className="border-t border-slate-100 bg-slate-50/50 px-6 py-2">
        <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar py-1">
          <span className="text-[11px] font-semibold text-slate-600 shrink-0">Try asking:</span>
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              onClick={() => handleSend(s)}
              className="shrink-0 rounded-full border border-slate-200 bg-white px-3 py-1 text-xs text-slate-700 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700 transition-colors"
            >
              {s}
            </button>
          ))}
        </div>
      </div>

      {/* Input Form */}
      <div className="border-t border-slate-200 bg-white p-4">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="flex items-center gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about routes, stops, fares, or active road diversions in Mysore..."
            className="flex-1 rounded-xl border border-slate-300 px-4 py-2.5 text-sm text-slate-900 focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
          />
          <button
            type="submit"
            disabled={!input.trim() || loading}
            className="rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-blue-700 disabled:opacity-50 transition-colors"
          >
            Send
          </button>
        </form>
      </div>
    </div>
  );
}
