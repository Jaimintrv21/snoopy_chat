import { useState } from "react";
import { api, ApiError } from "../../../lib/api";
import { Button } from "../../../components/ui/Button";
import { Input } from "../../../components/ui/Input";
import {
  IconFolder,
  IconFile,
  IconRefresh,
} from "../../../components/icons";

interface FileEntry {
  relative_path: string;
  is_dir: boolean;
  size: number;
  language: string;
}

interface WorkspacePanelProps {
  onDirectorySet?: () => void;
}

export function WorkspacePanel({ onDirectorySet }: WorkspacePanelProps) {
  const [path, setPath] = useState("");
  const [currentDir, setCurrentDir] = useState("");
  const [files, setFiles] = useState<FileEntry[]>([]);
  const [indexedCount, setIndexedCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [browsePath, setBrowsePath] = useState("");

  const setDirectory = async () => {
    if (!path.trim()) return;
    setLoading(true);
    setError("");
    try {
      const data = await api<{ ok: boolean; indexed_files: number }>("/api/workspace/directory", {
        method: "POST",
        body: JSON.stringify({ path: path.trim() }),
      });
      setCurrentDir(path.trim());
      setIndexedCount(data.indexed_files);
      setBrowsePath("");
      await loadFiles("");
      onDirectorySet?.();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Failed to connect to backend");
    } finally {
      setLoading(false);
    }
  };

  const loadFiles = async (relPath: string) => {
    try {
      const data = await api<{ entries: FileEntry[] }>(`/api/workspace/files?path=${encodeURIComponent(relPath)}`);
      setFiles(data.entries || []);
      setBrowsePath(relPath);
    } catch {
      setFiles([]);
    }
  };

  const reindex = async () => {
    setLoading(true);
    try {
      const data = await api<{ indexed_files: number }>("/api/workspace/index?incremental=true", { method: "POST" });
      setIndexedCount(data.indexed_files);
      await loadFiles(browsePath);
    } catch {
      // silent
    } finally {
      setLoading(false);
    }
  };

  const navigateUp = () => {
    const parts = browsePath.split("/").filter(Boolean);
    parts.pop();
    loadFiles(parts.join("/"));
  };

  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="flex flex-col gap-4 p-4">
      <div className="flex flex-col gap-2">
        <label className="text-sm font-medium text-text-primary">
          Workspace Directory
        </label>
        <div className="flex gap-2">
          <Input
            value={path}
            onChange={(e) => setPath(e.target.value)}
            placeholder="e.g. C:\Projects\my-app"
            onKeyDown={(e) => e.key === "Enter" && setDirectory()}
          />
          <Button onClick={setDirectory} disabled={loading || !path.trim()}>
            {loading ? "..." : "Open"}
          </Button>
        </div>
        {error && <p className="text-xs text-red-400">{error}</p>}
      </div>

      {currentDir && (
        <>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm text-text-muted">
              <IconFolder size={14} />
              <span className="truncate max-w-[200px]">{currentDir}</span>
              <span className="text-text-muted/60">({indexedCount} files indexed)</span>
            </div>
            <button
              onClick={reindex}
              className="p-1.5 rounded-pill hover:bg-bg-surface transition-colors text-text-muted"
              title="Re-index"
            >
              <IconRefresh size={14} />
            </button>
          </div>

          {browsePath && (
            <button
              onClick={navigateUp}
              className="text-xs text-btn-primary hover:underline text-left"
            >
              .. (up)
            </button>
          )}

          <div className="flex flex-col gap-0.5 max-h-[300px] overflow-y-auto rounded-[16px] bg-bg-surface p-2">
            {files.map((f) => (
              <button
                key={f.relative_path}
                className="flex items-center gap-2 px-3 py-1.5 rounded-pill hover:bg-bg text-sm text-text-primary transition-colors text-left"
                onClick={() => f.is_dir && loadFiles(f.relative_path)}
              >
                {f.is_dir ? (
                  <IconFolder size={14} className="text-btn-primary shrink-0" />
                ) : (
                  <IconFile size={14} className="text-text-muted shrink-0" />
                )}
                <span className="truncate flex-1">
                  {f.relative_path.split("/").pop()}
                </span>
                {!f.is_dir && (
                  <span className="text-[11px] text-text-muted shrink-0">
                    {formatSize(f.size)}
                  </span>
                )}
                {f.language && (
                  <span className="text-[10px] text-text-muted/60 bg-bg rounded-pill px-1.5 py-0.5 shrink-0">
                    {f.language}
                  </span>
                )}
              </button>
            ))}
            {files.length === 0 && (
              <p className="text-xs text-text-muted text-center py-4">
                No files
              </p>
            )}
          </div>
        </>
      )}
    </div>
  );
}
