import { useState, useEffect, useRef } from "react";

interface ModelStatus {
  total: number;
  chat: { total: number; available: string[]; busy: { name: string; user: string; pc: string }[] };
  coding: { total: number; available: string[]; busy: { name: string; user: string; pc: string }[] };
}

export function StatusPill() {
  const [status, setStatus] = useState<ModelStatus | null>(null);
  const [onlineCount, setOnlineCount] = useState(0);
  const [expanded, setExpanded] = useState(false);
  const panelRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let eventSource: EventSource | null = null;
    let inFlight = false;

    async function pulse() {
      if (inFlight) return;
      inFlight = true;
      try {
        const res = await fetch("/api/models/pulse", { credentials: "same-origin" });
        if (res.ok) {
          const data = await res.json();
          setStatus(data.models);
          setOnlineCount(data.online_users);
        }
      } catch {} finally {
        inFlight = false;
      }
    }

    pulse();
    const interval = setInterval(pulse, 1000);

    try {
      eventSource = new EventSource("/api/sse/status");
      eventSource.onmessage = (e) => {
        try {
          const data = JSON.parse(e.data);
          if (data.models) setStatus(data.models);
          if (data.online_users !== undefined) setOnlineCount(data.online_users);
        } catch {}
      };
    } catch {}

    return () => {
      clearInterval(interval);
      eventSource?.close();
    };
  }, []);

  useEffect(() => {
    if (!expanded) return;
    function handleClickOutside(e: MouseEvent) {
      if (panelRef.current && !panelRef.current.contains(e.target as Node)) {
        setExpanded(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [expanded]);

  const chatFree = status?.chat.available.length ?? 0;
  const codingFree = status?.coding.available.length ?? 0;
  const totalBusy = (status?.chat.busy.length ?? 0) + (status?.coding.busy.length ?? 0);

  return (
    <div className="fixed right-3 top-14 z-40 max-sm:right-2 max-sm:top-12" ref={panelRef}>
      <button
        onClick={() => setExpanded(true)}
        className="flex items-center gap-2.5 px-4 py-2.5 max-sm:px-3 max-sm:py-2 rounded-pill bg-bg-surface border border-border-subtle shadow-lg text-xs whitespace-nowrap status-pill-gpu"
        style={{
          opacity: expanded ? 0 : 1,
          pointerEvents: expanded ? "none" : "auto",
          transform: expanded ? "scale(0.95)" : "scale(1)",
        }}
      >
        <span className="w-2 h-2 rounded-pill bg-status-success-fill animate-pulse" />
        <span className="text-text-muted">
          {(chatFree + codingFree) > 0 ? `${chatFree + codingFree} free` : "No models"}
        </span>
        <span className="text-border-subtle">|</span>
        <span className="text-text-muted">{onlineCount} online</span>
      </button>

      <div
        className="absolute right-0 top-0 w-56 max-sm:w-48 rounded-[20px] bg-bg-surface border border-border-subtle shadow-lg p-4 max-sm:p-3 status-pill-gpu"
        style={{
          opacity: expanded ? 1 : 0,
          transform: expanded ? "scale(1) translateY(0)" : "scale(0.9) translateY(-8px)",
          pointerEvents: expanded ? "auto" : "none",
        }}
      >
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-text-primary uppercase tracking-wider">Status</span>
            <button
              onClick={() => setExpanded(false)}
              className="px-2.5 py-0.5 text-text-muted hover:text-text-primary text-xs rounded-pill hover:bg-bg transition-colors"
            >
              Collapse
            </button>
          </div>

          <ModelSection title="Chat" models={status?.chat} />
          <ModelSection title="Coding" models={status?.coding} />

          <div className="pt-2 border-t border-border-subtle">
            <div className="flex items-center justify-between text-xs">
              <span className="text-text-muted">Online users</span>
              <span className="text-text-primary font-medium">{onlineCount}</span>
            </div>
            {totalBusy > 0 && (
              <div className="flex items-center justify-between text-xs mt-0.5">
                <span className="text-text-muted">Active generations</span>
                <span className="text-status-warning-text font-medium">{totalBusy}</span>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function ModelSection({ title, models }: {
  title: string;
  models?: { total: number; available: string[]; busy: { name: string; user: string; pc: string; active?: number; instinct?: number }[] };
}) {
  return (
    <div>
      <span className="text-[11px] font-medium text-text-muted uppercase tracking-wider">{title}</span>
      <div className="mt-1.5 space-y-1">
        {models?.available.map((m) => (
          <ModelRow key={m} name={m} status="free" />
        ))}
        {models?.busy.map((m) => (
          <ModelRow key={m.name} name={m.name} status="busy" detail={m.active && m.instinct ? `${m.active}/${m.instinct}` : undefined} />
        ))}
        {(models?.total ?? 0) === 0 && (
          <span className="text-xs text-text-muted px-2.5">No {title.toLowerCase()} models</span>
        )}
      </div>
    </div>
  );
}

function ModelRow({ name, status, detail }: { name: string; status: "free" | "busy"; detail?: string }) {
  return (
    <div className="flex items-center gap-2 text-xs px-2.5 py-1 rounded-pill bg-bg">
      <span className={`w-1.5 h-1.5 rounded-pill ${status === "free" ? "bg-status-success-fill" : "bg-status-warning-fill"}`} />
      <span className="text-text-primary truncate">{name}</span>
      <span className="ml-auto text-text-muted text-[10px]">{detail ? `${detail} busy` : status}</span>
    </div>
  );
}
