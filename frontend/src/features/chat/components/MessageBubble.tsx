import { useState } from "react";
import { IconCopy, IconThumbUp, IconThumbDown, IconRefresh, IconCheck } from "@/components/icons";

interface Message {
  id: string;
  role: string;
  content: string;
  model?: string;
  usage?: Record<string, unknown>;
  streaming?: boolean;
}

export function MessageBubble({ message }: { message: Message }) {
  const isUser = message.role === "user";
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    await navigator.clipboard.writeText(message.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[85%] ${
          isUser
            ? "bg-btn-primary text-text-on-pastel rounded-[20px_20px_6px_20px] px-4 py-2.5"
            : "bg-bg-surface border border-border-subtle rounded-[20px_20px_20px_6px] px-4 py-3"
        }`}
      >
        <div className={`text-[15px] leading-relaxed font-chat whitespace-pre-wrap break-words ${isUser ? "" : "prose-sm"}`}>
          {message.content}
          {message.streaming && (
            <span className="inline-block w-1.5 h-4 bg-btn-primary ml-0.5 animate-pulse rounded-pill" />
          )}
        </div>

        {!isUser && message.content && !message.streaming && (
          <div className="flex items-center gap-0.5 mt-2 pt-1.5 border-t border-border-subtle/50">
            <button
              onClick={handleCopy}
              className="p-1.5 rounded-pill text-text-muted hover:text-text-primary hover:bg-bg transition-colors"
              title="Copy"
            >
              {copied ? <IconCheck size={14} /> : <IconCopy size={14} />}
            </button>
            <button className="p-1.5 rounded-pill text-text-muted hover:text-text-primary hover:bg-bg transition-colors" title="Retry">
              <IconRefresh size={14} />
            </button>
            <button className="p-1.5 rounded-pill text-text-muted hover:text-status-success-text hover:bg-bg transition-colors" title="Like">
              <IconThumbUp size={14} />
            </button>
            <button className="p-1.5 rounded-pill text-text-muted hover:text-status-danger-text hover:bg-bg transition-colors" title="Dislike">
              <IconThumbDown size={14} />
            </button>

            {message.usage && (
              <span className="ml-auto text-[11px] text-text-muted">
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
