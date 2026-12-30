import { useState } from "react";
import { IconCopy, IconThumbUp, IconThumbDown, IconRefresh, IconCheck } from "@/components/icons";
import { MarkdownContent } from "./MarkdownContent";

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

  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[85%] ${
          isUser
            ? "bg-btn-primary text-text-on-pastel rounded-[20px_20px_6px_20px] px-4 py-2.5"
            : "bg-bg-surface border border-border-subtle rounded-[20px_20px_20px_6px] px-4 py-3"
        }`}
      >
        {isUser ? (
          <div className="text-[15px] leading-relaxed font-chat whitespace-pre-wrap break-words">
            {message.content}
          </div>
        ) : (
          <div className="font-chat">
            <MarkdownContent content={message.content} />
            {message.streaming && (
              <span className="inline-block w-1.5 h-4 bg-btn-primary ml-0.5 animate-pulse rounded-pill" />
            )}
          </div>
        )}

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
            <button
              onClick={() => handleRate("like")}
              className={`p-1.5 rounded-pill transition-colors ${
                rating === "like" ? "text-status-success-text bg-status-success-fill/20" : "text-text-muted hover:text-status-success-text hover:bg-bg"
              }`}
              title="Like"
            >
              <IconThumbUp size={14} />
            </button>
            <button
              onClick={() => handleRate("dislike")}
              className={`p-1.5 rounded-pill transition-colors ${
                rating === "dislike" ? "text-status-danger-text bg-status-danger-fill/20" : "text-text-muted hover:text-status-danger-text hover:bg-bg"
              }`}
              title="Dislike"
            >
              <IconThumbDown size={14} />
            </button>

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
