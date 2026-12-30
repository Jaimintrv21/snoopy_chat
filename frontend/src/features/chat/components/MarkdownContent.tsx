import { useMemo } from "react";
import { CodeBlock } from "./CodeBlock";

interface MarkdownContentProps {
  content: string;
}

interface Block {
  type: "text" | "code";
  content: string;
  language?: string;
}

function parseBlocks(text: string): Block[] {
  const blocks: Block[] = [];
  const codeBlockRegex = /```(\w*)\n([\s\S]*?)```/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = codeBlockRegex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      blocks.push({ type: "text", content: text.slice(lastIndex, match.index) });
    }
    blocks.push({ type: "code", content: (match[2] ?? "").trimEnd(), language: match[1] || "text" });
    lastIndex = match.index + match[0].length;
  }

  if (lastIndex < text.length) {
    blocks.push({ type: "text", content: text.slice(lastIndex) });
  }

  return blocks;
}

function renderInlineMarkdown(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .replace(/`(.+?)`/g, '<code class="px-1.5 py-0.5 rounded-[8px] bg-bg text-status-info-text text-[13px] font-mono">$1</code>')
    .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" class="text-btn-primary hover:underline">$1</a>')
    .replace(/\n/g, "<br/>");
}

export function MarkdownContent({ content }: MarkdownContentProps) {
  const blocks = useMemo(() => parseBlocks(content), [content]);

  return (
    <div className="space-y-1">
      {blocks.map((block, i) =>
        block.type === "code" ? (
          <CodeBlock key={i} code={block.content} language={block.language || "text"} />
        ) : (
          <div
            key={i}
            className="text-[15px] leading-relaxed whitespace-pre-wrap break-words"
            dangerouslySetInnerHTML={{ __html: renderInlineMarkdown(block.content) }}
          />
        )
      )}
    </div>
  );
}
