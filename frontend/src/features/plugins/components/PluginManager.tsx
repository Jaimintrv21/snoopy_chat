import { useState, useEffect, useRef } from "react";
import { api, ApiError } from "../../../lib/api";
import { IconClose, IconPlug, IconSearch, IconUpload, IconTrash } from "../../../components/icons";

interface Skill {
  id: string;
  name: string;
  description: string;
  version: string;
  author: string;
  status: string;
  needs_internet: boolean;
  tools_required: string[];
  created_at: string;
}

export function PluginManager({ onClose }: { onClose: () => void }) {
  const [skills, setSkills] = useState<Skill[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);
  const [uploadMsg, setUploadMsg] = useState("");
  const [filter, setFilter] = useState("");
  const [seeding, setSeeding] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    loadSkills();
  }, []);

  async function loadSkills() {
    setLoading(true);
    setError("");
    try {
      const data = await api<{ skills: Skill[] }>("/api/skills");
      setSkills(data.skills);
    } catch (e) {
      if (e instanceof ApiError) {
        setError(e.status === 500 ? "Plugin store unavailable — is the backend running?" : e.message);
      } else {
        setError("Failed to load plugins");
      }
    } finally {
      setLoading(false);
    }
  }

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploading(true);
    setUploadMsg("");

    try {
      const formData = new FormData();
      formData.append("file", file);
      const res = await fetch("/api/skills/upload", {
        method: "POST",
        body: formData,
        credentials: "include",
      });
      const data = await res.json();
      if (!res.ok) {
        setUploadMsg(data.error || "Upload failed");
        if (data.errors) setUploadMsg(data.errors.join(", "));
      } else {
        setUploadMsg(`Uploaded "${data.name}" successfully`);
        if (data.warnings?.length) {
          setUploadMsg((m) => m + ` (Warnings: ${data.warnings.join(", ")})`);
        }
        loadSkills();
      }
    } catch {
      setUploadMsg("Upload failed");
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  async function seedDefaults() {
    setSeeding(true);
    setUploadMsg("");
    try {
      const res = await fetch("/api/skills/seed", {
        method: "POST",
        credentials: "include",
      });
      const data = await res.json();
      if (!res.ok) {
        setUploadMsg(data.error || "Seed failed");
      } else {
        const count = data.imported?.length || 0;
        setUploadMsg(count > 0 ? `Imported ${count} default skills` : "All default skills already installed");
        loadSkills();
      }
    } catch {
      setUploadMsg("Seed failed — is the backend running?");
    } finally {
      setSeeding(false);
    }
  }

  async function toggleSkill(skill: Skill) {
    const action = skill.status === "enabled" ? "disable" : "enable";
    try {
      await api(`/api/skills/${skill.id}/${action}`, { method: "POST" });
      loadSkills();
    } catch (e) {
      if (e instanceof ApiError) setError(e.message);
    }
  }

  async function deleteSkill(skill: Skill) {
    try {
      await api(`/api/skills/${skill.id}`, { method: "DELETE" });
      loadSkills();
    } catch (e) {
      if (e instanceof ApiError) setError(e.message);
    }
  }

  const filtered = filter
    ? skills.filter(
        (s) =>
          s.name.toLowerCase().includes(filter.toLowerCase()) ||
          s.description.toLowerCase().includes(filter.toLowerCase())
      )
    : skills;

  return (
    <div className="flex-1 flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-border-subtle">
        <div className="flex items-center gap-2">
          <IconPlug size={20} className="text-btn-primary" />
          <h1 className="text-lg font-heading font-semibold text-text-primary">Plugins</h1>
          <span className="text-xs text-text-muted bg-bg-surface px-2 py-0.5 rounded-pill">{skills.length} installed</span>
        </div>
        <button
          onClick={onClose}
          className="p-1.5 rounded-pill hover:bg-bg-surface text-text-muted transition-colors"
        >
          <IconClose size={18} />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto px-6 py-4 space-y-4">
        {/* Upload + Search row */}
        <div className="flex items-center gap-3">
          <input
            ref={fileRef}
            type="file"
            accept=".skill,.zip"
            onChange={handleUpload}
            className="hidden"
          />
          <button
            onClick={() => fileRef.current?.click()}
            disabled={uploading}
            className="flex items-center gap-2 h-9 px-4 rounded-pill bg-btn-primary text-text-on-pastel text-sm font-medium hover:bg-btn-primary-hover transition-all active:scale-95 disabled:opacity-50"
          >
            <IconUpload size={14} />
            {uploading ? "Uploading..." : "Upload Skill"}
          </button>

          {skills.length === 0 && (
            <button
              onClick={seedDefaults}
              disabled={seeding}
              className="flex items-center gap-2 h-9 px-4 rounded-pill bg-bg-surface border border-border-subtle text-text-secondary text-sm font-medium hover:border-btn-primary hover:text-btn-primary transition-all active:scale-95 disabled:opacity-50"
            >
              {seeding ? "Importing..." : "Load Defaults"}
            </button>
          )}

          <div className="relative flex-1">
            <IconSearch size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-text-muted" />
            <input
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              placeholder="Search plugins..."
              className="w-full pl-9 pr-4 py-2 h-9 rounded-pill bg-bg-surface border border-border-subtle text-text-primary text-sm placeholder:text-text-muted focus:outline-none focus:border-btn-primary transition-colors"
            />
          </div>
        </div>

        {uploadMsg && (
          <div className={`text-sm rounded-pill px-4 py-2 ${uploadMsg.includes("success") ? "bg-status-success-fill/20 text-status-success-text" : "bg-status-danger-fill/20 text-status-danger-text"}`}>
            {uploadMsg}
          </div>
        )}

        {error && (
          <div className="text-status-danger-text text-sm bg-status-danger-fill/20 rounded-pill px-4 py-2">
            {error}
          </div>
        )}

        <p className="text-xs text-text-muted">
          Upload <code className="text-text-secondary">.skill</code> files to add new plugins. Type <code className="text-text-secondary">/</code> in chat to invoke them.
        </p>

        {loading ? (
          <div className="text-text-muted text-sm text-center py-12">Loading plugins...</div>
        ) : filtered.length === 0 ? (
          <div className="text-center py-12">
            <IconPlug size={32} className="mx-auto text-text-muted mb-3" />
            <p className="text-text-muted text-sm">
              {skills.length === 0
                ? "No plugins installed. Upload a .skill file to get started."
                : "No plugins match your search."}
            </p>
          </div>
        ) : (
          <div className="space-y-2">
            {filtered.map((skill) => (
              <div
                key={skill.id}
                className="bg-bg-surface rounded-2xl border border-border-subtle px-4 py-3 hover:border-border-hover transition-colors"
              >
                <div className="flex items-center justify-between gap-3">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-mono font-semibold text-sm text-text-primary">
                        /{skill.name}
                      </span>
                      <span className="text-[10px] text-text-muted px-1.5 py-px rounded-pill bg-bg border border-border-subtle">
                        v{skill.version}
                      </span>
                      {skill.needs_internet && (
                        <span className="text-[10px] px-1.5 py-px rounded-pill bg-status-warning-fill/20 text-status-warning-text">
                          needs internet
                        </span>
                      )}
                    </div>
                    <p className="text-text-muted text-xs mt-1 leading-snug line-clamp-2">
                      {skill.description}
                    </p>
                    {skill.tools_required.length > 0 && (
                      <div className="flex flex-wrap gap-1 mt-1.5">
                        {skill.tools_required.map((t) => (
                          <span
                            key={t}
                            className="text-[10px] px-1.5 py-px rounded-pill bg-bg border border-border-subtle text-text-muted"
                          >
                            {t}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Always visible toggle + delete */}
                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      onClick={() => toggleSkill(skill)}
                      className={`relative w-10 h-5 rounded-pill transition-colors ${
                        skill.status === "enabled"
                          ? "bg-status-success-fill"
                          : "bg-bg border border-border-subtle"
                      }`}
                      title={skill.status === "enabled" ? "Disable" : "Enable"}
                    >
                      <span
                        className={`absolute top-0.5 w-4 h-4 rounded-full bg-white shadow transition-transform ${
                          skill.status === "enabled" ? "left-[22px]" : "left-0.5"
                        }`}
                      />
                    </button>
                    <button
                      onClick={() => deleteSkill(skill)}
                      className="p-1.5 rounded-pill text-text-muted hover:text-status-danger-text hover:bg-status-danger-fill/10 transition-colors"
                      title="Delete plugin"
                    >
                      <IconTrash size={14} />
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
