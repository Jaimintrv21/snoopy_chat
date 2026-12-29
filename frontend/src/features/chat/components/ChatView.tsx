import { useState, useRef, useEffect, type FormEvent } from "react";
import { IconSend, IconStop, IconCode, IconChat as IconChatIcon } from "@/components/icons";
import { MessageBubble } from "./MessageBubble";

interface Message {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  model?: string;
  usage?: Record<string, unknown>;
  streaming?: boolean;
}

export function ChatView() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [mode, setMode] = useState<"chat" | "code">("chat");
  const [streaming, setStreaming] = useState(false);
  const [currentChatId, setCurrentChatId] = useState("");
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function handleSend(e: FormEvent) {
    e.preventDefault();
    if (!input.trim() || streaming) return;

    const userMsg: Message = { id: crypto.randomUUID(), role: "user", content: input };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");

    let chatId = currentChatId;
    if (!chatId) {
      try {
        const res = await fetch("/api/chats", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ title: input.slice(0, 50), mode }),
          credentials: "same-origin",
        });
        const data = await res.json();
        chatId = data.id;
        setCurrentChatId(chatId);
      } catch {
        setMessages((prev) => [...prev, { id: crypto.randomUUID(), role: "assistant", content: "Failed to create chat. Is the backend running?" }]);
        return;
      }
    }

    const assistantMsg: Message = { id: crypto.randomUUID(), role: "assistant", content: "", streaming: true };
    setMessages((prev) => [...prev, assistantMsg]);
    setStreaming(true);

    const abort = new AbortController();
    abortRef.current = abort;

    try {
      const res = await fetch("/api/chat/send", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ chat_id: chatId, content: input, mode }),
        credentials: "same-origin",
        signal: abort.signal,
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({ error: "Request failed" }));
        setMessages((prev) =>
          prev.map((m) => m.id === assistantMsg.id ? { ...m, content: err.error, streaming: false } : m)
        );
        setStreaming(false);
        return;
      }

      const reader = res.body?.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      if (reader) {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          buffer = lines.pop() || "";

          for (const line of lines) {
            if (!line.startsWith("data: ")) continue;
            try {
              const data = JSON.parse(line.slice(6));
              if (data.text) {
                setMessages((prev) =>
                  prev.map((m) => m.id === assistantMsg.id ? { ...m, content: m.content + data.text } : m)
                );
              }
              if (data.done) {
                setMessages((prev) =>
                  prev.map((m) => m.id === assistantMsg.id ? { ...m, streaming: false, usage: data.usage } : m)
                );
              }
            } catch {}
          }
        }
      }
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setMessages((prev) =>
          prev.map((m) => m.id === assistantMsg.id ? { ...m, content: m.content || "Connection error", streaming: false } : m)
        );
      }
    } finally {
      setStreaming(false);
      abortRef.current = null;
    }
  }

  function handleStop() {
    abortRef.current?.abort();
    setStreaming(false);
  }

  return (
    <div className="flex flex-col h-full">
      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-6">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full text-center">
            <div className="mb-4 opacity-50">
              <svg width="80" height="80" viewBox="0 0 256 256" fill="none">
                <g stroke="var(--text-muted)" strokeWidth="4" strokeLinecap="round">
                  <path d="M74 118 C62 118 54 108 58 96 C62 84 78 82 92 84 C98 62 122 52 146 58 C170 64 182 88 176 114 C172 132 158 144 142 148 L146 184 L104 184 L108 146 C92 142 82 130 74 118 Z" fill="var(--bg-surface)" />
                  <path d="M107 148 L143 148" stroke="var(--brand-accent-red)" strokeWidth="6" />
                </g>
              </svg>
            </div>
            <h2 className="text-xl font-heading font-bold mb-1">Start a conversation</h2>
            <p className="text-text-muted text-sm max-w-sm">
              Ask a question, write code, or explore ideas. Everything runs locally on your machine.
            </p>
          </div>
        )}

        <div className="max-w-3xl mx-auto space-y-4">
          {messages.map((msg) => (
            <MessageBubble key={msg.id} message={msg} />
          ))}
          <div ref={messagesEndRef} />
        </div>
      </div>

      {/* Composer — outer pill wrapping everything */}
      <div className="px-4 py-4">
        <form onSubmit={handleSend} className="max-w-3xl mx-auto">
          <div className="flex items-center gap-2 bg-bg-surface border border-border-subtle rounded-pill px-2 py-1.5">
            {/* Mode selector — inner pill */}
            <button
              type="button"
              onClick={() => setMode(mode === "chat" ? "code" : "chat")}
              className={`flex items-center gap-1.5 h-9 px-4 rounded-pill text-sm font-medium transition-all duration-200 shrink-0 ${
                mode === "code"
                  ? "bg-status-info-fill/20 text-status-info-text"
                  : "bg-bg text-text-muted hover:text-text-primary"
              }`}
              title={`Mode: ${mode}`}
            >
              {mode === "code" ? <IconCode size={15} /> : <IconChatIcon size={15} />}
              {mode === "code" ? "Code" : "Chat"}
            </button>

            {/* Input — fills the middle */}
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  handleSend(e);
                }
              }}
              placeholder={mode === "code" ? "Describe the code task..." : "Ask anything..."}
              className="flex-1 bg-transparent text-sm text-text-primary placeholder:text-text-muted focus:outline-none min-w-0 py-2 px-2"
            />

            {/* Send/Stop — inner pill */}
            {streaming ? (
              <button
                type="button"
                onClick={handleStop}
                className="shrink-0 w-9 h-9 flex items-center justify-center rounded-pill bg-status-danger-fill text-text-on-pastel hover:opacity-90 transition-all active:scale-95"
                title="Stop generating"
              >
                <IconStop size={16} />
              </button>
            ) : (
              <button
                type="submit"
                disabled={!input.trim()}
                className="shrink-0 w-9 h-9 flex items-center justify-center rounded-pill bg-btn-primary text-text-on-pastel hover:bg-btn-primary-hover transition-all active:scale-95 disabled:opacity-40 disabled:cursor-not-allowed"
                title="Send message"
              >
                <IconSend size={16} />
              </button>
            )}
          </div>
        </form>
      </div>
    </div>
  );
}
