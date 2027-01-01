import { useState, useRef, useEffect, useCallback, type FormEvent, type KeyboardEvent } from "react";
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
  const [modelOpen, setModelOpen] = useState(false);
  const [availableModels, setAvailableModels] = useState<{ name: string; category: string }[]>([]);
  const [selectedModel, setSelectedModel] = useState("");
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const streamingRef = useRef(false);
  const chatIdRef = useRef(currentChatId);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const dropdownRef = useRef<HTMLDivElement>(null);
  const modelDropdownRef = useRef<HTMLDivElement>(null);
  const { showAutocomplete, handleInputChange } = useSlashAutocomplete();

  useEffect(() => { chatIdRef.current = currentChatId; }, [currentChatId]);

  const modes = [
    { key: "chat" as const, label: "Chat", icon: <IconChatIcon size={14} />, desc: "General conversation with your local AI" },
    { key: "code" as const, label: "Code", icon: <IconCode size={14} />, desc: "Get help writing, debugging, and explaining code" },
    { key: "agent" as const, label: "Agent", icon: <IconRobot size={14} />, desc: "Autonomous agent that can create tasks, set reminders, and manage your calendar" },
  ];

  const activeMode = modes.find(m => m.key === mode)!;

  useEffect(() => {
    function onClickOutside(e: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) setModeOpen(false);
      if (modelDropdownRef.current && !modelDropdownRef.current.contains(e.target as Node)) setModelOpen(false);
    }
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  useEffect(() => {
    async function fetchModels() {
      try {
        const res = await fetch("/api/models/status", { credentials: "same-origin" });
        if (res.ok) {
          const data = await res.json();
          const models: { name: string; category: string }[] = [];
          for (const name of (data.models?.chat?.available || [])) models.push({ name, category: "chat" });
          for (const b of (data.models?.chat?.busy || [])) models.push({ name: b.name, category: "chat" });
          for (const name of (data.models?.coding?.available || [])) models.push({ name, category: "coding" });
          for (const b of (data.models?.coding?.busy || [])) models.push({ name: b.name, category: "coding" });
          const unique = models.filter((m, i, arr) => arr.findIndex(x => x.name === m.name) === i);
          setAvailableModels(unique);
        }
      } catch {}
    }
    fetchModels();
    const interval = setInterval(fetchModels, 15000);
    return () => clearInterval(interval);
  }, []);

  function autoResize() {
    const ta = textareaRef.current;
    if (!ta) return;
    ta.style.height = "0";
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

  const scrollToBottom = useCallback(() => {
    requestAnimationFrame(() => {
      messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    });
  }, []);

  useEffect(scrollToBottom, [messages, scrollToBottom]);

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
    if (!input.trim() || streamingRef.current) return;

    const userMsg: Message = { id: crypto.randomUUID(), role: "user", content: input };
    setMessages((prev) => [...prev, userMsg]);
    const sentInput = input;
    setInput("");
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }

    let skillContext = "";
    let actualContent = sentInput;

    if (sentInput.startsWith("/") && sentInput.includes(" ")) {
      try {
        const cmdRes = await fetch("/api/skills/command", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: sentInput }),
          credentials: "same-origin",
        });
        if (cmdRes.ok) {
          const cmdData = await cmdRes.json();
          skillContext = cmdData.system_prompt || "";
          const spaceIdx = sentInput.indexOf(" ");
          actualContent = sentInput.slice(spaceIdx + 1).trim();
        }
      } catch {}
    }

    let cid = chatIdRef.current;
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
        chatIdRef.current = cid;
        onChatCreated?.(cid);
      } catch {
        setMessages((prev) => [...prev, { id: crypto.randomUUID(), role: "assistant", content: "Failed to create chat. Is the backend running?" }]);
        return;
      }
    }

    const assistantMsg: Message = { id: crypto.randomUUID(), role: "assistant", content: "", streaming: true };
    setMessages((prev) => [...prev, assistantMsg]);
    streamingRef.current = true;
    setStreaming(true);

    const abort = new AbortController();
    abortRef.current = abort;

    try {
      const res = await fetch("/api/chat/send", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          chat_id: cid,
          content: actualContent,
          mode,
          ...(selectedModel ? { model: selectedModel } : {}),
          ...(skillContext ? { skill_context: skillContext } : {}),
        }),
        credentials: "same-origin",
        signal: abort.signal,
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({ error: "Request failed" }));
        setMessages((prev) =>
          prev.map((m) => m.id === assistantMsg.id ? { ...m, content: err.error, streaming: false } : m)
        );
        return;
      }

      const reader = res.body?.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      if (reader) {
        try {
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
        } finally {
          reader.releaseLock();
        }
      }

      setMessages((prev) =>
        prev.map((m) => m.id === assistantMsg.id && m.streaming ? { ...m, streaming: false } : m)
      );
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setMessages((prev) =>
          prev.map((m) => m.id === assistantMsg.id ? { ...m, content: m.content || "Connection error", streaming: false } : m)
        );
      } else {
        setMessages((prev) =>
          prev.map((m) => m.id === assistantMsg.id ? { ...m, streaming: false } : m)
        );
      }
    } finally {
      streamingRef.current = false;
      setStreaming(false);
      abortRef.current = null;
    }
  }

  function handleStop() {
    abortRef.current?.abort();
    streamingRef.current = false;
    setStreaming(false);
    setMessages((prev) =>
      prev.map((m) => m.streaming ? { ...m, streaming: false } : m)
    );
  }

  async function handleRetry(assistantMsgId: string) {
    if (streamingRef.current) return;
    const idx = messages.findIndex((m) => m.id === assistantMsgId);
    if (idx < 1) return;
    const userMsg = messages[idx - 1] as Message | undefined;
    if (!userMsg || userMsg.role !== "user") return;
    const retryContent = userMsg.content;

    setMessages((prev) =>
      prev.map((m) => m.id === assistantMsgId ? { ...m, content: "", streaming: true } : m)
    );
    streamingRef.current = true;
    setStreaming(true);

    const abort = new AbortController();
    abortRef.current = abort;

    try {
      const res = await fetch("/api/chat/send", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ chat_id: chatIdRef.current, content: retryContent, mode }),
        credentials: "same-origin",
        signal: abort.signal,
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({ error: "Request failed" }));
        setMessages((prev) =>
          prev.map((m) => m.id === assistantMsgId ? { ...m, content: err.error, streaming: false } : m)
        );
        return;
      }

      const reader = res.body?.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      if (reader) {
        try {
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
                    prev.map((m) => m.id === assistantMsgId ? { ...m, content: m.content + data.text } : m)
                  );
                }
                if (data.done) {
                  setMessages((prev) =>
                    prev.map((m) => m.id === assistantMsgId ? { ...m, streaming: false, usage: data.usage } : m)
                  );
                }
              } catch {}
            }
          }
        } finally {
          reader.releaseLock();
        }
      }

      setMessages((prev) =>
        prev.map((m) => m.id === assistantMsgId && m.streaming ? { ...m, streaming: false } : m)
      );
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setMessages((prev) =>
          prev.map((m) => m.id === assistantMsgId ? { ...m, content: m.content || "Connection error", streaming: false } : m)
        );
      } else {
        setMessages((prev) =>
          prev.map((m) => m.id === assistantMsgId ? { ...m, streaming: false } : m)
        );
      }
    } finally {
      streamingRef.current = false;
      setStreaming(false);
      abortRef.current = null;
    }
  }

  return (
    <div className="flex flex-col h-full">
      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-6 scroll-smooth-gpu">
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
            <div key={msg.id} className="animate-slideUp">
              <MessageBubble message={msg} onRetry={msg.role === "assistant" ? () => handleRetry(msg.id) : undefined} />
            </div>
          ))}
          <div ref={messagesEndRef} />
        </div>
      </div>

      {/* Composer */}
      <div className="px-4 py-4">
        <form onSubmit={handleSend} className="max-w-3xl mx-auto">
          <div className="bg-bg-surface border border-border-subtle rounded-2xl shadow-[0_0_20px_rgba(99,102,241,0.08)]">
            {/* Textarea row */}
            <div className="flex items-end gap-2 px-3 py-2">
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
                  placeholder={mode === "code" ? "Describe the code task..." : "Ask anything..."}
                  className="w-full bg-transparent text-sm text-text-primary placeholder:text-text-muted focus:outline-none py-2 px-1 resize-none overflow-y-auto leading-relaxed"
                  style={{ maxHeight: 160 }}
                />
              </div>

              {streaming ? (
                <button
                  type="button"
                  onClick={handleStop}
                  className="shrink-0 w-9 h-9 flex items-center justify-center rounded-full bg-status-danger-fill text-text-on-pastel hover:opacity-90 transition-all active:scale-95"
                  title="Stop generating"
                >
                  <IconStop size={16} />
                </button>
              ) : (
                <button
                  type="submit"
                  disabled={!input.trim()}
                  className="shrink-0 w-9 h-9 flex items-center justify-center rounded-full bg-btn-primary text-text-on-pastel hover:bg-btn-primary-hover transition-all active:scale-95 disabled:opacity-30 disabled:cursor-not-allowed"
                  title="Send message"
                >
                  <IconSend size={16} />
                </button>
              )}
            </div>

            {/* Bottom toolbar */}
            <div className="flex items-center justify-between px-3 py-1.5">
              {/* Left: Mode selector */}
              <div ref={dropdownRef} className="relative shrink-0">
                <button
                  type="button"
                  onClick={() => setModeOpen(!modeOpen)}
                  className="flex items-center gap-1.5 h-7 px-2.5 rounded-lg text-xs font-medium text-btn-primary bg-btn-primary/10 shadow-[0_0_8px_rgba(99,102,241,0.15)] hover:shadow-[0_0_12px_rgba(99,102,241,0.25)] transition-all duration-200"
                >
                  {activeMode.icon}
                  <span>{activeMode.label}</span>
                  <IconChevronDown size={10} className={`transition-transform duration-200 ${modeOpen ? "rotate-180" : ""}`} />
                </button>

                {modeOpen && (
                  <div className="absolute bottom-full left-0 mb-2 w-72 bg-bg-surface border border-border-subtle rounded-xl shadow-lg overflow-hidden animate-fadeIn z-50">
                    {modes.map(m => {
                      const isDisabled = "disabled" in m && m.disabled;
                      return (
                        <button
                          key={m.key}
                          type="button"
                          onClick={() => { if (!isDisabled) { setMode(m.key); setModeOpen(false); } }}
                          className={`w-full flex items-start gap-3 px-4 py-3 text-left transition-colors ${
                            isDisabled ? "opacity-50 cursor-not-allowed" : mode === m.key ? "bg-btn-primary/10" : "hover:bg-bg"
                          }`}
                        >
                          <span className={`mt-0.5 shrink-0 ${isDisabled ? "text-text-muted" : mode === m.key ? "text-btn-primary" : "text-text-muted"}`}>
                            {m.icon}
                          </span>
                          <div className="min-w-0">
                            <div className="flex items-center gap-1.5">
                              <span className={`text-sm font-medium ${isDisabled ? "text-text-muted" : mode === m.key ? "text-text-primary" : "text-text-secondary"}`}>{m.label}</span>
                              {"badge" in m && (m as any).badge && (
                                <span className={`text-[8px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded-pill leading-tight ${
                                  isDisabled ? "bg-text-muted/15 text-text-muted" : "bg-status-warning-fill/20 text-status-warning-text"
                                }`}>
                                  {(m as any).badge}
                                </span>
                              )}
                            </div>
                            <p className="text-xs text-text-muted mt-0.5 leading-snug">{m.desc}</p>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Right: Model selector + status */}
              <div className="flex items-center gap-2">
                <div ref={modelDropdownRef} className="relative shrink-0">
                  <button
                    type="button"
                    onClick={() => setModelOpen(!modelOpen)}
                    className="flex items-center gap-1.5 h-7 px-2.5 rounded-lg text-[11px] font-mono text-text-muted hover:text-text-primary hover:bg-bg/50 transition-all truncate max-w-[160px]"
                    title={selectedModel || "Auto"}
                  >
                    <span className="w-1.5 h-1.5 rounded-full bg-status-success-fill shrink-0" />
                    <span className="truncate">{selectedModel || "Auto"}</span>
                    <IconChevronDown size={10} className={`shrink-0 transition-transform duration-200 ${modelOpen ? "rotate-180" : ""}`} />
                  </button>

                  {modelOpen && (
                    <div className="absolute bottom-full right-0 mb-2 w-56 bg-bg-surface border border-border-subtle rounded-xl shadow-lg overflow-hidden animate-fadeIn z-50 max-h-60 overflow-y-auto scrollbar-thin">
                      <button
                        type="button"
                        onClick={() => { setSelectedModel(""); setModelOpen(false); }}
                        className={`w-full flex items-center gap-2 px-3 py-2 text-left text-xs transition-colors ${!selectedModel ? "bg-btn-primary/10 text-btn-primary" : "text-text-muted hover:bg-bg"}`}
                      >
                        <span className="w-1.5 h-1.5 rounded-full bg-status-success-fill" />
                        Auto
                      </button>
                      {availableModels.map(m => (
                        <button
                          key={m.name}
                          type="button"
                          onClick={() => { setSelectedModel(m.name); setModelOpen(false); }}
                          className={`w-full flex items-center justify-between gap-2 px-3 py-2 text-left text-xs transition-colors ${selectedModel === m.name ? "bg-btn-primary/10 text-btn-primary" : "text-text-primary hover:bg-bg"}`}
                        >
                          <span className="truncate font-mono">{m.name}</span>
                          <span className={`text-[10px] px-1.5 py-0.5 rounded-pill shrink-0 ${m.category === "coding" ? "bg-blue-500/15 text-blue-400" : "bg-btn-primary/15 text-btn-primary"}`}>{m.category}</span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
