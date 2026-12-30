import { useState, useEffect, useRef } from "react";

interface Suggestion {
  name: string;
  description: string;
}

interface Props {
  text: string;
  onSelect: (name: string) => void;
  visible: boolean;
}

export function SlashAutocomplete({ text, onSelect, visible }: Props) {
  const [suggestions, setSuggestions] = useState<Suggestion[]>([]);
  const [selected, setSelected] = useState(0);
  const listRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!visible || !text.startsWith("/")) {
      setSuggestions([]);
      return;
    }

    const prefix = text.slice(1).split(" ")[0] || "";
    const controller = new AbortController();

    fetch(`/api/skills/autocomplete?prefix=${encodeURIComponent(prefix)}`, {
      credentials: "include",
      signal: controller.signal,
    })
      .then((r) => r.json())
      .then((data) => {
        setSuggestions(data.suggestions || []);
        setSelected(0);
      })
      .catch(() => {});

    return () => controller.abort();
  }, [text, visible]);

  useEffect(() => {
    setSelected(0);
  }, [suggestions]);

  if (!visible || suggestions.length === 0) return null;

  return (
    <div
      ref={listRef}
      className="absolute bottom-full left-0 right-0 mb-1 bg-bg-surface border border-border-subtle rounded-2xl shadow-lg overflow-hidden z-50"
    >
      {suggestions.map((s, i) => (
        <button
          key={s.name}
          className={`w-full text-left px-4 py-2 flex items-center gap-3 text-sm transition-colors ${
            i === selected
              ? "bg-btn-primary/10 text-btn-primary"
              : "text-text-primary hover:bg-bg"
          }`}
          onMouseEnter={() => setSelected(i)}
          onClick={() => onSelect(s.name)}
        >
          <span className="font-mono font-medium">/{s.name}</span>
          <span className="text-text-muted text-xs truncate">{s.description}</span>
        </button>
      ))}
    </div>
  );
}

export function useSlashAutocomplete() {
  const [showAutocomplete, setShowAutocomplete] = useState(false);

  function handleInputChange(text: string) {
    const isSlash = text.startsWith("/") && !text.includes(" ");
    setShowAutocomplete(isSlash);
  }

  function handleKeyDown(
    e: React.KeyboardEvent,
    text: string,
    onSelect: (name: string) => void
  ) {
    if (!showAutocomplete) return false;

    if (e.key === "Tab" || e.key === "Enter") {
      e.preventDefault();
      const prefix = text.slice(1);
      if (prefix) onSelect(prefix);
      return true;
    }

    if (e.key === "Escape") {
      setShowAutocomplete(false);
      return true;
    }

    return false;
  }

  return { showAutocomplete, handleInputChange, handleKeyDown, setShowAutocomplete };
}
