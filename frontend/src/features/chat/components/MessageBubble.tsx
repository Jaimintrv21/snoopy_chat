import { useState, useEffect } from "react";
import { IconCopy, IconThumbUp, IconThumbDown, IconRefresh, IconCheck } from "@/components/icons";
import { MarkdownContent } from "./MarkdownContent";
import { Avatar } from "@/components/ui/Avatar";
import { useAuthStore } from "@/lib/auth";

interface Message {
  id: string;
  role: string;
  content: string;
  model?: string;
  usage?: Record<string, unknown>;
  streaming?: boolean;
}

const SNOOPY_SVG = `<svg width="24" height="24" viewBox="0 0 256 256" fill="none" xmlns="http://www.w3.org/2000/svg"><g stroke="var(--text-muted)" stroke-width="4" stroke-linecap="round"><path d="M74 118 C62 118 54 108 58 96 C62 84 78 82 92 84 C98 62 122 52 146 58 C170 64 182 88 176 114 C172 132 158 144 142 148 L146 184 L104 184 L108 146 C92 142 82 130 74 118 Z" fill="var(--bg-surface)"/></g></svg>`;

export function MessageBubble({ message, onRetry }: { message: Message; onRetry?: () => void }) {
  const isUser = message.role === "user";
  const { user } = useAuthStore();
  const [copied, setCopied] = useState(false);
  const [rating, setRating] = useState<"" | "like" | "dislike">("");

  async function handleCopy() {
    await navigator.clipboard.writeText(message.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  async function handleRate(value: "like" | "dislike") {
    const newRating = rating === value ? "" : value;
    setRating(newRating);
  }

  if (isUser) {
    const isSlashCommand = message.content.startsWith("/") && message.content.includes(" ");
    const skillName = isSlashCommand ? message.content.slice(1, message.content.indexOf(" ")) : "";
    const displayContent = isSlashCommand ? message.content.slice(message.content.indexOf(" ") + 1) : message.content;

    return (
      <div className="flex justify-end gap-2">
        <div className="max-w-[80%]">
          {isSlashCommand && (
            <div className="flex justify-end mb-1">
              <span className="text-[10px] font-mono px-2 py-0.5 rounded-pill bg-btn-primary/20 text-btn-primary">
                /{skillName}
              </span>
            </div>
          )}
          <div className="bg-btn-primary text-text-on-pastel rounded-[20px_20px_6px_20px] px-4 py-2.5">
            <div className="text-[15px] leading-relaxed font-chat whitespace-pre-wrap break-words">
              {displayContent}
            </div>
          </div>
        </div>
        <Avatar userId={user?.id} username={user?.username || user?.display_name || ""} avatarUrl={user?.avatar || undefined} size={28} className="mt-1" />
      </div>
    );
  }

  return (
    <div className="flex justify-start gap-2">
      <div
        className="w-7 h-7 rounded-full bg-bg-surface border border-border-subtle flex items-center justify-center shrink-0 mt-1"
        dangerouslySetInnerHTML={{ __html: SNOOPY_SVG }}
      />
      <div className="flex-1 min-w-0">
        <div className="text-text-primary font-chat">
          {message.streaming && !message.content && <ThinkingDots />}
          {message.content && <MarkdownContent content={message.content} />}
          {message.streaming && message.content && (
            <span className="inline-flex gap-[3px] ml-1.5 align-middle">
              <span className="w-1 h-1 rounded-full bg-text-muted animate-[dotBounce_1.2s_ease-in-out_infinite]" />
              <span className="w-1 h-1 rounded-full bg-text-muted animate-[dotBounce_1.2s_ease-in-out_0.2s_infinite]" />
              <span className="w-1 h-1 rounded-full bg-text-muted animate-[dotBounce_1.2s_ease-in-out_0.4s_infinite]" />
            </span>
          )}
        </div>

        {message.content && !message.streaming && (
          <div className="flex items-center gap-0.5 mt-2">
            <ActionButton onClick={handleCopy} title="Copy">
              {copied ? <IconCheck size={14} /> : <IconCopy size={14} />}
            </ActionButton>
            <ActionButton onClick={onRetry} title="Retry">
              <IconRefresh size={14} />
            </ActionButton>
            <ActionButton
              onClick={() => handleRate("like")}
              title="Like"
              active={rating === "like"}
              activeClass="text-status-success-text bg-status-success-fill/20"
            >
              <IconThumbUp size={14} />
            </ActionButton>
            <ActionButton
              onClick={() => handleRate("dislike")}
              title="Dislike"
              active={rating === "dislike"}
              activeClass="text-status-danger-text bg-status-danger-fill/20"
            >
              <IconThumbDown size={14} />
            </ActionButton>

            {message.model && (
              <span className="ml-auto text-[11px] text-text-muted font-mono">{message.model}</span>
            )}
            {message.usage && (
              <span className="text-[11px] text-text-muted ml-1">
                {(message.usage as Record<string, number>).tokens_per_second
                  ? `${(message.usage as Record<string, number>).tokens_per_second} tok/s`
                  : ""}
              </span>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function ActionButton({ onClick, title, children, active, activeClass }: {
  onClick?: () => void;
  title: string;
  children: React.ReactNode;
  active?: boolean;
  activeClass?: string;
}) {
  return (
    <button
      onClick={onClick}
      className={`p-1.5 rounded-pill transition-colors ${
        active && activeClass ? activeClass : "text-text-muted hover:text-text-primary hover:bg-bg-surface"
      }`}
      title={title}
    >
      {children}
    </button>
  );
}

const THINKING_LINES = [
  "Hmm, let me think about that...",
  "Brewing some thoughts locally...",
  "Running on pure local power...",
  "No cloud, no problem...",
  "Crunching numbers on your hardware...",
  "One sec, neurons firing...",
  "Let me cook this up...",
  "Thinking at the speed of local...",
  "Your GPU goes brr...",
  "Processing... no data left behind...",
  "On it, give me a moment...",
  "Consulting my local brain cells...",
  "Zero latency to the cloud, literally...",
  "Working on it, offline and proud...",
  "Snoopy is on the case...",
  "Hold tight, magic incoming...",
  "Assembling the perfect answer...",
  "Almost there, patience is a virtue...",
  "Thinking harder than a CPU fan...",
  "Fetching from... oh wait, it's all local...",
];

function ThinkingDots() {
  const [lineIndex, setLineIndex] = useState(() => Math.floor(Math.random() * THINKING_LINES.length));
  const [fade, setFade] = useState(true);

  useEffect(() => {
    const interval = setInterval(() => {
      setFade(false);
      setTimeout(() => {
        setLineIndex((i) => (i + 1) % THINKING_LINES.length);
        setFade(true);
      }, 200);
    }, 2000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="flex items-center gap-3 py-2">
      <div className="flex items-center gap-1">
        <span className="thinking-dot thinking-dot-1" />
        <span className="thinking-dot thinking-dot-2" />
        <span className="thinking-dot thinking-dot-3" />
      </div>
      <span
        className="text-sm text-text-muted italic transition-opacity duration-200"
        style={{ opacity: fade ? 1 : 0 }}
      >
        {THINKING_LINES[lineIndex]}
      </span>
    </div>
  );
}
