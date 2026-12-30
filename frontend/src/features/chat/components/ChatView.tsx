import { useState, useRef, useEffect, type FormEvent, type KeyboardEvent } from "react";
import { IconSend, IconStop, IconCode, IconChat as IconChatIcon, IconRobot, IconChevronDown } from "@/components/icons";
import { MessageBubble } from "./MessageBubble";
import { SlashAutocomplete, useSlashAutocomplete } from "@/features/plugins/components/SlashAutocomplete";

interface Message {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  model?: string;
  usage?: Record<string, unknown>;
  streaming?: boolean;
}

interface ChatViewProps {
  chatId?: string;
  onChatCreated?: (id: string) => void;
}

export function ChatView({ chatId, onChatCreated }: ChatViewProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [mode, setMode] = useState<"chat" | "code" | "agent">("chat");
  const [streaming, setStreaming] = useState(false);
  const [currentChatId, setCurrentChatId] = useState(chatId || "");
  const [modeOpen, setModeOpen] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const dropdownRef = useRef<HTMLDivElement>(null);
  const { showAutocomplete, handleInputChange } = useSlashAutocomplete();

  const modes = [
    { key: "chat" as const, label: "Chat", icon: <IconChatIcon size={14} />, desc: "General conversation with your local AI" },
    { key: "code" as const, label: "Code", icon: <IconCode size={14} />, desc: "Get help writing, debugging, and explaining code" },
    { key: "agent" as const, label: "Agent", icon: <IconRobot size={14} />, badge: "Alpha", desc: "Autonomous coding agent that can edit files and run commands" },
  ];

  const activeMode = modes.find(m => m.key === mode)!;

  useEffect(() => {
    function onClickOutside(e: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) setModeOpen(false);
    }
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  function autoResize() {
    const ta = textareaRef.current;
    if (!ta) return;
    ta.style.height = "auto";
    ta.style.height = Math.min(ta.scrollHeight, 160) + "px";
  }

  useEffect(() => {
    setCurrentChatId(chatId || "");
    if (chatId) {
      loadMessages(chatId);
    } else {
      setMessages([]);
    }
  }, [chatId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function loadMessages(id: string) {
    try {
      const res = await fetch(`/api/chats/${id}/messages`, { credentials: "same-origin" });
      if (res.ok) {
        const data = await res.json();
        setMessages(data.messages.map((m: Record<string, unknown>) => ({
          id: (m.id as string) || crypto.randomUUID(),
          role: m.role as "user" | "assistant",
          content: m.content as string,
          model: m.model as string | undefined,
          usage: m.usage as Record<string, unknown> | undefined,
        })));
      }
    } catch {}
  }

  async function handleSend(e: FormEvent) {
    e.preventDefault();
    if (!input.trim() || streaming) return;

    const userMsg: Message = { id: crypto.randomUUID(), role: "user", content: input };
    setMessages((prev) => [...prev, userMsg]);
    const sentInput = input;
    setInput("");

    let cid = currentChatId;
    if (!cid) {
      try {
        const res = await fetch("/api/chats", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ title: sentInput.slice(0, 50), mode }),
          credentials: "same-origin",
        });
        const data = await res.json();
        cid = data.id;
        setCurrentChatId(cid);
        onChatCreated?.(cid);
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
        body: JSON.stringify({ chat_id: cid, content: sentInput, mode }),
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

      {/* Composer */}
      <div className="px-4 py-4">
        <form onSubmit={handleSend} className="max-w-3xl mx-auto">
          <div className="flex items-end gap-2 bg-bg-surface border border-border-subtle rounded-pill px-3 py-2">
            {/* Mode dropdown */}
            <div ref={dropdownRef} className="relative shrink-0">
              <button
                type="button"
                onClick={() => setModeOpen(!modeOpen)}
                className={`flex items-center gap-1.5 h-9 px-3 rounded-pill text-xs font-medium transition-all duration-200 ${
                  mode === "agent" ? "bg-status-warning-fill/20 text-status-warning-text" : "bg-btn-primary/10 text-btn-primary"
                }`}
              >
                {activeMode.icon}
                <span>{activeMode.label}</span>
                {activeMode.badge && (
                  <span className="text-[8px] font-bold uppercase tracking-wider px-1 py-px rounded-pill bg-status-warning-fill/20 text-status-warning-text leading-tight">
                    {activeMode.badge}
                  </span>
                )}
                <IconChevronDown size={12} className={`transition-transform duration-200 ${modeOpen ? "rotate-180" : ""}`} />
              </button>

              {modeOpen && (
                <div className="absolute bottom-full left-0 mb-2 w-72 bg-bg-surface border border-border-subtle rounded-xl shadow-lg overflow-hidden animate-fadeIn z-50">
                  {modes.map(m => (
                    <button
                      key={m.key}
                      type="button"
                      onClick={() => { setMode(m.key); setModeOpen(false); }}
                      className={`w-full flex items-start gap-3 px-4 py-3 text-left transition-colors ${
                        mode === m.key ? "bg-btn-primary/10" : "hover:bg-bg"
                      }`}
                    >
                      <span className={`mt-0.5 shrink-0 ${mode === m.key ? (m.key === "agent" ? "text-status-warning-text" : "text-btn-primary") : "text-text-muted"}`}>
                        {m.icon}
                      </span>
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5">
                          <span className={`text-sm font-medium ${mode === m.key ? "text-text-primary" : "text-text-secondary"}`}>{m.label}</span>
                          {m.badge && (
                            <span className="text-[8px] font-bold uppercase tracking-wider px-1 py-px rounded-pill bg-status-warning-fill/20 text-status-warning-text leading-tight">
                              {m.badge}
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-text-muted mt-0.5 leading-snug">{m.desc}</p>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div className="flex-1 relative min-w-0">
              <SlashAutocomplete
                text={input}
                onSelect={(name) => setInput(`/${name} `)}
                visible={showAutocomplete}
              />
              <textarea
                ref={textareaRef}
                value={input}
                rows={1}
                onChange={(e) => { setInput(e.target.value); handleInputChange(e.target.value); autoResize(); }}
                onKeyDown={(e: KeyboardEvent<HTMLTextAreaElement>) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    handleSend(e as unknown as FormEvent);
                  }
                }}
                placeholder={mode === "agent" ? "Describe the task for the coding agent..." : mode === "code" ? "Describe the code task..." : "Ask anything..."}
                className="w-full bg-transparent text-sm text-text-primary placeholder:text-text-muted focus:outline-none py-2 px-2 resize-none overflow-y-auto"
                style={{ maxHeight: 160 }}
              />
            </div>

            {streaming ? (
              <button
                type="button"
                onClick={handleStop}
                className="shrink-0 w-9 h-9 flex items-center justify-center rounded-pill bg-status-danger-fill text-text-on-pastel hover:opacity-90 transition-all active:scale-95 mb-0.5"
                title="Stop generating"
              >
                <IconStop size={16} />
              </button>
            ) : (
              <button
                type="submit"
                disabled={!input.trim()}
                className="shrink-0 w-9 h-9 flex items-center justify-center rounded-pill bg-btn-primary text-text-on-pastel hover:bg-btn-primary-hover transition-all active:scale-95 disabled:opacity-40 disabled:cursor-not-allowed mb-0.5"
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
