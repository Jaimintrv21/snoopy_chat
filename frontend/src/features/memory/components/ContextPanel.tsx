import { useState } from "react";
import { Button } from "../../../components/ui/Button";
import { IconClose } from "../../../components/icons";

interface MemoryResult {
  id: string;
  content: string;
  score: number;
  source_chat_id: string;
  related_entities: { id: string; name: string; type: string }[];
}

interface ChatSummaryResult {
  chat_id: string;
  summary: string;
  message_count: number;
}

interface ContextData {
  memories: MemoryResult[];
  chat_summaries: ChatSummaryResult[];
  token_count: number;
}

interface ContextPanelProps {
  context: ContextData | null;
  onClose: () => void;
  onDeleteMemory?: (id: string) => void;
  onEditMemory?: (id: string, content: string) => void;
}

export function ContextPanel({ context, onClose, onDeleteMemory, onEditMemory }: ContextPanelProps) {
  const [editingId, setEditingId] = useState("");
  const [editContent, setEditContent] = useState("");

  if (!context) return null;

  const startEdit = (id: string, content: string) => {
    setEditingId(id);
    setEditContent(content);
  };

  const saveEdit = () => {
    if (editingId && editContent.trim()) {
      onEditMemory?.(editingId, editContent.trim());
      setEditingId("");
      setEditContent("");
    }
  };

  return (
    <div className="bg-bg-surface rounded-[16px] p-3 mt-2">
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs font-medium text-text-muted">
          Context used ({context.token_count} tokens)
        </span>
        <button
          onClick={onClose}
          className="p-1 rounded-pill hover:bg-bg text-text-muted transition-colors"
        >
          <IconClose size={12} />
        </button>
      </div>

      {context.memories.length > 0 && (
        <div className="mb-3">
          <p className="text-[11px] text-text-muted/70 uppercase tracking-wider mb-1">
            Memories
          </p>
          <div className="flex flex-col gap-1">
            {context.memories.map((mem) => (
              <div key={mem.id} className="bg-bg rounded-[12px] p-2 group">
                {editingId === mem.id ? (
                  <div className="flex flex-col gap-1">
                    <textarea
                      value={editContent}
                      onChange={(e) => setEditContent(e.target.value)}
                      className="text-xs bg-bg-surface rounded-[8px] p-2 text-text-primary resize-none"
                      rows={3}
                    />
                    <div className="flex gap-1">
                      <Button size="sm" onClick={saveEdit}>Save</Button>
                      <Button size="sm" variant="ghost" onClick={() => setEditingId("")}>Cancel</Button>
                    </div>
                  </div>
                ) : (
                  <>
                    <p className="text-xs text-text-primary">{mem.content}</p>
                    {mem.related_entities.length > 0 && (
                      <div className="flex flex-wrap gap-1 mt-1">
                        {mem.related_entities.map((e) => (
                          <span key={e.id} className="text-[10px] bg-bg-surface rounded-pill px-1.5 py-0.5 text-text-muted">
                            {e.name} <span className="text-text-muted/50">{e.type}</span>
                          </span>
                        ))}
                      </div>
                    )}
                    <div className="flex items-center justify-between mt-1">
                      <span className="text-[10px] text-text-muted/50">
                        score: {mem.score.toFixed(2)}
                      </span>
                      <div className="flex gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                        <button
                          onClick={() => startEdit(mem.id, mem.content)}
                          className="text-[10px] text-btn-primary hover:underline"
                        >
                          Edit
                        </button>
                        <button
                          onClick={() => onDeleteMemory?.(mem.id)}
                          className="text-[10px] text-red-400 hover:underline"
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
      )}

      {context.chat_summaries.length > 0 && (
        <div>
          <p className="text-[11px] text-text-muted/70 uppercase tracking-wider mb-1">
            Recent chats
          </p>
          <div className="flex flex-col gap-1">
            {context.chat_summaries.map((s) => (
              <div key={s.chat_id} className="bg-bg rounded-[12px] p-2">
                <p className="text-xs text-text-primary">{s.summary}</p>
                <span className="text-[10px] text-text-muted/50">
                  {s.message_count} messages
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {context.memories.length === 0 && context.chat_summaries.length === 0 && (
        <p className="text-xs text-text-muted text-center py-2">
          No context used for this response
        </p>
      )}
    </div>
  );
}
