import { useState, useEffect } from "react";
interface ModelStatus {
  total: number;
  chat: { total: number; available: string[]; busy: { name: string; user: string; pc: string }[] };
  coding: { total: number; available: string[]; busy: { name: string; user: string; pc: string }[] };
}

export function StatusPill() {
  const [status, setStatus] = useState<ModelStatus | null>(null);
  const [onlineCount, setOnlineCount] = useState(0);
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    let eventSource: EventSource | null = null;

    async function fetchStatus() {
      try {
        const res = await fetch("/api/models/status", { credentials: "same-origin" });
        if (res.ok) {
          const data = await res.json();
          setStatus(data.models);
          setOnlineCount(data.online_users);
        }
      } catch {}
    }

    fetchStatus();
    const interval = setInterval(fetchStatus, 10000);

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

  const chatFree = status?.chat.available.length ?? 0;
  const codingFree = status?.coding.available.length ?? 0;
  const totalBusy = (status?.chat.busy.length ?? 0) + (status?.coding.busy.length ?? 0);

  return (
    <div className="fixed right-4 top-1/2 -translate-y-1/2 z-40">
      <div
        className={`bg-bg-surface border border-border-subtle shadow-lg transition-all duration-300 ease-bell ${
          expanded ? "rounded-[20px] w-56 p-4" : "rounded-pill px-4 py-2.5 cursor-pointer"
        }`}
        onClick={() => !expanded && setExpanded(true)}
      >
        {!expanded ? (
          <div className="flex items-center gap-2.5 text-xs whitespace-nowrap">
            <span className="w-2 h-2 rounded-pill bg-status-success-fill animate-pulse" />
            <span className="text-text-muted">
              {(chatFree + codingFree) > 0 ? `${chatFree + codingFree} free` : "No models"}
            </span>
            <span className="text-border-subtle">|</span>
            <span className="text-text-muted">{onlineCount} online</span>
          </div>
        ) : (
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-text-primary uppercase tracking-wider">Status</span>
              <button
                onClick={(e) => { e.stopPropagation(); setExpanded(false); }}
                className="px-2.5 py-0.5 text-text-muted hover:text-text-primary text-xs rounded-pill hover:bg-bg transition-colors"
              >
                Collapse
              </button>
            </div>

            <div>
              <span className="text-[11px] font-medium text-text-muted uppercase tracking-wider">Chat</span>
              <div className="mt-1.5 space-y-1">
                {status?.chat.available.map((m) => (
                  <div key={m} className="flex items-center gap-2 text-xs px-2.5 py-1 rounded-pill bg-bg">
                    <span className="w-1.5 h-1.5 rounded-pill bg-status-success-fill" />
                    <span className="text-text-primary truncate">{m}</span>
                    <span className="ml-auto text-text-muted text-[10px]">free</span>
                  </div>
                ))}
                {status?.chat.busy.map((m) => (
                  <div key={m.name} className="flex items-center gap-2 text-xs px-2.5 py-1 rounded-pill bg-bg">
                    <span className="w-1.5 h-1.5 rounded-pill bg-status-warning-fill" />
                    <span className="text-text-primary truncate">{m.name}</span>
                    <span className="ml-auto text-text-muted text-[10px]">busy</span>
                  </div>
                ))}
                {(status?.chat.total ?? 0) === 0 && (
                  <span className="text-xs text-text-muted px-2.5">No chat models</span>
                )}
              </div>
            </div>

            <div>
              <span className="text-[11px] font-medium text-text-muted uppercase tracking-wider">Coding</span>
              <div className="mt-1.5 space-y-1">
                {status?.coding.available.map((m) => (
                  <div key={m} className="flex items-center gap-2 text-xs px-2.5 py-1 rounded-pill bg-bg">
                    <span className="w-1.5 h-1.5 rounded-pill bg-status-success-fill" />
                    <span className="text-text-primary truncate">{m}</span>
                    <span className="ml-auto text-text-muted text-[10px]">free</span>
                  </div>
                ))}
                {status?.coding.busy.map((m) => (
                  <div key={m.name} className="flex items-center gap-2 text-xs px-2.5 py-1 rounded-pill bg-bg">
                    <span className="w-1.5 h-1.5 rounded-pill bg-status-warning-fill" />
                    <span className="text-text-primary truncate">{m.name}</span>
                    <span className="ml-auto text-text-muted text-[10px]">busy</span>
                  </div>
                ))}
                {(status?.coding.total ?? 0) === 0 && (
                  <span className="text-xs text-text-muted px-2.5">No coding models</span>
                )}
              </div>
            </div>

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
        )}
      </div>
    </div>
  );
}
