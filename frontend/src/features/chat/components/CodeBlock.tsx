import { useState, useEffect, useRef } from "react";
import { IconCopy, IconCheck } from "@/components/icons";

interface CodeBlockProps {
  code: string;
  language: string;
}

export function CodeBlock({ code, language }: CodeBlockProps) {
  const [copied, setCopied] = useState(false);
  const [html, setHtml] = useState("");
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;
    async function highlight() {
      try {
        const { codeToHtml } = await import("shiki");
        const result = await codeToHtml(code, {
          lang: language || "text",
          themes: { dark: "vitesse-dark", light: "vitesse-light" },
          defaultColor: false,
        });
        if (!cancelled) setHtml(result);
      } catch {
        if (!cancelled) setHtml("");
      }
    }
    highlight();
    return () => { cancelled = true; };
  }, [code, language]);

  async function handleCopy() {
    await navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  return (
    <div className="rounded-[16px] overflow-hidden bg-bg border border-border-subtle my-2">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-2 bg-bg-surface border-b border-border-subtle">
        <span className="text-[11px] font-mono text-text-muted uppercase tracking-wider">{language || "text"}</span>
        <button
          onClick={handleCopy}
          className="flex items-center gap-1 px-2 py-0.5 rounded-pill text-[11px] text-text-muted hover:text-text-primary hover:bg-bg transition-colors"
        >
          {copied ? <><IconCheck size={12} /> Copied</> : <><IconCopy size={12} /> Copy</>}
        </button>
      </div>

      {/* Code */}
      <div
        ref={containerRef}
        className="overflow-x-auto p-4 text-sm font-mono leading-relaxed [&_pre]:!bg-transparent [&_code]:!bg-transparent [&_.shiki]:!bg-transparent"
        dangerouslySetInnerHTML={html ? { __html: html } : undefined}
      >
        {!html && <pre className="text-text-primary whitespace-pre"><code>{code}</code></pre>}
      </div>
    </div>
  );
}
