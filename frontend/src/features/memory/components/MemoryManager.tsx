import { useState, useCallback } from "react";
import { api, ApiError } from "../../../lib/api";
import { Button } from "../../../components/ui/Button";
import { Input } from "../../../components/ui/Input";
import { IconSearch, IconClose } from "../../../components/icons";

interface Memory {
  id: string;
  content: string;
  source_chat_id: string;
  created_at: string;
  score?: number;
}

interface MemoryManagerProps {
  onClose: () => void;
}

export function MemoryManager({ onClose }: MemoryManagerProps) {
  const [query, setQuery] = useState("");
  const [memories, setMemories] = useState<Memory[]>([]);
  const [loading, setLoading] = useState(false);
  const [available, setAvailable] = useState<boolean | null>(null);
  const [editingId, setEditingId] = useState("");
  const [editContent, setEditContent] = useState("");
  const [importMode, setImportMode] = useState<"merge" | "replace">("merge");

  const checkStatus = useCallback(async () => {
    try {
      const data = await api<{ available: boolean }>("/api/memory/status");
      setAvailable(data.available);
    } catch {
      setAvailable(false);
    }
  }, []);

  useState(() => { checkStatus(); });

  const search = async () => {
    if (!query.trim()) return;
    setLoading(true);
    try {
      const data = await api<{ memories: Memory[] }>(`/api/memory/search?q=${encodeURIComponent(query)}`);
      setMemories(data.memories || []);
    } catch {
      setMemories([]);
    } finally {
      setLoading(false);
    }
  };

  const deleteMemory = async (id: string) => {
    try {
      await api(`/api/memory/${id}`, { method: "DELETE" });
      setMemories((prev) => prev.filter((m) => m.id !== id));
    } catch {
      // silent
    }
  };

  const saveEdit = async () => {
    if (!editingId || !editContent.trim()) return;
    try {
      await api(`/api/memory/${editingId}`, {
        method: "PUT",
        body: JSON.stringify({ content: editContent.trim() }),
      });
      setMemories((prev) =>
        prev.map((m) => m.id === editingId ? { ...m, content: editContent.trim() } : m)
      );
      setEditingId("");
      setEditContent("");
    } catch {
      // silent
    }
  };

  const exportMemories = async () => {
    try {
      const data = await api<Record<string, unknown>>("/api/memory/export");
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `snoopy-memory-export-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      alert(e instanceof ApiError ? e.message : "Export failed");
    }
  };

  const importMemories = async () => {
    const input = document.createElement("input");
    input.type = "file";
    input.accept = ".json";
    input.onchange = async (e) => {
      const file = (e.target as HTMLInputElement).files?.[0];
      if (!file) return;
      try {
        const text = await file.text();
        const data = JSON.parse(text);

        const previewRes = await api<{ preview: Record<string, number>; confirm_required: boolean }>(
          "/api/memory/import",
          {
            method: "POST",
            body: JSON.stringify({ data, mode: importMode }),
          },
        );

        if (previewRes.confirm_required) {
          const preview = previewRes.preview;
          const msg = `Import preview:\n- ${preview.memories} memories\n- ${preview.entities} entities\n- ${preview.relationships} relationships\n- ${preview.chat_summaries} chat summaries\nMode: ${importMode}\n\nProceed?`;
          if (!confirm(msg)) return;
        }

        const result = await api<{ ok: boolean; stats: Record<string, number> }>(
          "/api/memory/import",
          {
            method: "POST",
            body: JSON.stringify({ data, mode: importMode, confirm: true }),
          },
        );

        if (result.ok) {
          alert(`Import complete: ${result.stats.memories_imported} memories, ${result.stats.entities_imported} entities`);
        }
      } catch (e) {
        alert(e instanceof ApiError ? e.message : "Import failed");
      }
    };
    input.click();
  };

  if (available === false) {
    return (
      <div className="flex flex-col h-full">
        <div className="flex items-center justify-between p-4 border-b border-border">
          <h2 className="text-lg font-semibold font-heading text-text-primary">Memory</h2>
          <button onClick={onClose} className="p-2 rounded-pill hover:bg-bg-surface text-text-muted">
            <IconClose size={16} />
          </button>
        </div>
        <div className="flex-1 flex items-center justify-center p-8">
          <div className="text-center">
            <p className="text-text-muted text-sm mb-2">Memory is offline</p>
            <p className="text-text-muted/60 text-xs">Neo4j is not connected. Chat works normally, but memories and context recall are unavailable.</p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full">
      <div className="flex items-center justify-between p-4 border-b border-border">
        <h2 className="text-lg font-semibold font-heading text-text-primary">Memory</h2>
        <button onClick={onClose} className="p-2 rounded-pill hover:bg-bg-surface text-text-muted">
          <IconClose size={16} />
        </button>
      </div>

      <div className="p-4 border-b border-border">
        <div className="flex gap-2 mb-3">
          <Input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search memories..."
            onKeyDown={(e) => e.key === "Enter" && search()}
          />
          <Button onClick={search} disabled={loading || !query.trim()}>
            <IconSearch size={14} />
          </Button>
        </div>
        <div className="flex gap-2">
          <Button variant="secondary" size="sm" onClick={exportMemories}>Export</Button>
          <Button variant="secondary" size="sm" onClick={importMemories}>Import</Button>
          <select
            value={importMode}
            onChange={(e) => setImportMode(e.target.value as "merge" | "replace")}
            className="text-xs bg-bg-surface text-text-primary rounded-pill px-2 py-1 border border-border"
          >
            <option value="merge">Merge</option>
            <option value="replace">Replace</option>
          </select>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-4">
        {memories.length === 0 && !loading && (
          <p className="text-sm text-text-muted text-center py-8">
            {query ? "No memories found" : "Search for memories above"}
          </p>
        )}
        {loading && (
          <p className="text-sm text-text-muted text-center py-8">Searching...</p>
        )}
        <div className="flex flex-col gap-2">
          {memories.map((mem) => (
            <div key={mem.id} className="bg-bg-surface rounded-[12px] p-3 group">
              {editingId === mem.id ? (
                <div className="flex flex-col gap-2">
                  <textarea
                    value={editContent}
                    onChange={(e) => setEditContent(e.target.value)}
                    className="text-sm bg-bg rounded-[8px] p-2 text-text-primary resize-none border border-border"
                    rows={4}
                  />
                  <div className="flex gap-1">
                    <Button size="sm" onClick={saveEdit}>Save</Button>
                    <Button size="sm" variant="ghost" onClick={() => setEditingId("")}>Cancel</Button>
                  </div>
                </div>
              ) : (
                <>
                  <p className="text-sm text-text-primary">{mem.content}</p>
                  <div className="flex items-center justify-between mt-2">
                    <span className="text-[11px] text-text-muted/50">
                      {mem.created_at ? new Date(mem.created_at).toLocaleDateString() : ""}
                      {mem.score != null && ` · score: ${mem.score.toFixed(2)}`}
                    </span>
                    <div className="flex gap-2 opacity-0 group-hover:opacity-100 transition-opacity">
                      <button
                        onClick={() => { setEditingId(mem.id); setEditContent(mem.content); }}
                        className="text-xs text-btn-primary hover:underline"
                      >
                        Edit
                      </button>
                      <button
                        onClick={() => deleteMemory(mem.id)}
                        className="text-xs text-red-400 hover:underline"
                      >
                        Delete
                      </button>
                    </div>
                  </div>
                </>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
