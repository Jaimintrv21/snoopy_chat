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

function renderTextBlock(text: string): string {
  const lines = text.split("\n");
  const out: string[] = [];
  let inList: "ul" | "ol" | "" = "";

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i] as string;

    // Headings
    const h3 = line.match(/^###\s+(.+)/);
    if (h3?.[1]) {
      if (inList) { out.push(inList === "ul" ? "</ul>" : "</ol>"); inList = ""; }
      out.push(`<h3 class="text-[15px] font-heading font-semibold text-text-primary mt-3 mb-1">${escapeAndInline(h3[1])}</h3>`);
      continue;
    }
    const h2 = line.match(/^##\s+(.+)/);
    if (h2?.[1]) {
      if (inList) { out.push(inList === "ul" ? "</ul>" : "</ol>"); inList = ""; }
      out.push(`<h2 class="text-base font-heading font-semibold text-text-primary mt-4 mb-1.5">${escapeAndInline(h2[1])}</h2>`);
      continue;
    }
    const h1 = line.match(/^#\s+(.+)/);
    if (h1?.[1]) {
      if (inList) { out.push(inList === "ul" ? "</ul>" : "</ol>"); inList = ""; }
      out.push(`<h1 class="text-lg font-heading font-bold text-text-primary mt-4 mb-2">${escapeAndInline(h1[1])}</h1>`);
      continue;
    }

    // Unordered list
    const ulMatch = line.match(/^(\s*)[-*]\s+(.+)/);
    if (ulMatch?.[2]) {
      if (inList !== "ul") {
        if (inList) out.push("</ol>");
        out.push('<ul class="space-y-0.5 my-1">');
        inList = "ul";
      }
      out.push(`<li class="flex gap-2 text-[15px] leading-relaxed text-text-primary"><span class="text-text-muted mt-[2px] shrink-0">\u2022</span><span>${escapeAndInline(ulMatch[2])}</span></li>`);
      continue;
    }

    // Ordered list
    const olMatch = line.match(/^(\s*)(\d+)[.)]\s+(.+)/);
    if (olMatch?.[2] && olMatch[3]) {
      if (inList !== "ol") {
        if (inList) out.push("</ul>");
        out.push('<ol class="space-y-0.5 my-1">');
        inList = "ol";
      }
      out.push(`<li class="flex gap-2 text-[15px] leading-relaxed text-text-primary"><span class="text-text-muted shrink-0 w-5 text-right tabular-nums">${olMatch[2]}.</span><span>${escapeAndInline(olMatch[3])}</span></li>`);
      continue;
    }

    // Close list if we hit a non-list line
    if (inList && line.trim() === "") {
      out.push(inList === "ul" ? "</ul>" : "</ol>");
      inList = "";
      continue;
    }
    if (inList && line.trim() !== "") {
      out.push(inList === "ul" ? "</ul>" : "</ol>");
      inList = "";
    }

    // Horizontal rule
    if (/^---+$/.test(line.trim())) {
      out.push('<hr class="border-border-subtle my-3" />');
      continue;
    }

    // Empty line
    if (line.trim() === "") {
      out.push('<div class="h-2"></div>');
      continue;
    }

    // Regular paragraph
    out.push(`<p class="text-[15px] leading-relaxed text-text-primary">${escapeAndInline(line)}</p>`);
  }

  if (inList) out.push(inList === "ul" ? "</ul>" : "</ol>");
  return out.join("");
}

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function escapeAndInline(text: string): string {
  return escapeHtml(text)
    .replace(/\*\*(.+?)\*\*/g, '<strong class="font-semibold text-text-primary">$1</strong>')
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/`(.+?)`/g, '<code class="px-1.5 py-0.5 rounded-[6px] bg-bg-surface border border-border-subtle text-[13px] font-mono text-status-info-text">$1</code>')
    .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" class="text-btn-primary hover:underline" rel="noopener">$1</a>');
}

export function MarkdownContent({ content }: MarkdownContentProps) {
  const blocks = useMemo(() => parseBlocks(content), [content]);

  return (
    <div className="space-y-2">
      {blocks.map((block, i) =>
        block.type === "code" ? (
          <CodeBlock key={i} code={block.content} language={block.language || "text"} />
        ) : (
          <div
            key={i}
            className="break-words"
            dangerouslySetInnerHTML={{ __html: renderTextBlock(block.content) }}
          />
        )
      )}
    </div>
  );
}
