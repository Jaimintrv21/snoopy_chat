import { useState, useEffect, useRef } from "react";
import { api, ApiError } from "../../../lib/api";
import { IconClose, IconPlug, IconSearch, IconUpload, IconTrash, IconChevronDown } from "../../../components/icons";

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

interface SkillDetail {
  system_prompt?: string;
  files?: Record<string, string>;
}

export function PluginManager({ onClose }: { onClose: () => void }) {
  const [skills, setSkills] = useState<Skill[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);
  const [uploadMsg, setUploadMsg] = useState("");
  const [filter, setFilter] = useState("");
  const [seeding, setSeeding] = useState(false);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [skillDetails, setSkillDetails] = useState<Record<string, SkillDetail>>({});
  const [loadingDetail, setLoadingDetail] = useState<string | null>(null);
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

  async function loadSkillDetail(id: string) {
    if (skillDetails[id]) return;
    setLoadingDetail(id);
    try {
      const data = await api<SkillDetail>(`/api/skills/${id}`);
      setSkillDetails((prev) => ({ ...prev, [id]: data }));
    } catch {
      setSkillDetails((prev) => ({ ...prev, [id]: { system_prompt: "Failed to load details" } }));
    } finally {
      setLoadingDetail(null);
    }
  }

  function toggleExpand(id: string) {
    if (expandedId === id) {
      setExpandedId(null);
    } else {
      setExpandedId(id);
      loadSkillDetail(id);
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
        const msg = data.errors?.length ? data.errors.join(", ") : data.error || "Upload failed";
        setUploadMsg(msg);
      } else {
        setUploadMsg(`Uploaded "${data.name}" successfully`);
        if (data.warnings?.length) {
          setUploadMsg((m) => m + ` (Warnings: ${data.warnings.join(", ")})`);
        }
        loadSkills();
      }
    } catch {
      setUploadMsg("Upload failed — check that the backend is running");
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
      if (expandedId === skill.id) setExpandedId(null);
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
            accept=".skill,.zip,.json"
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
          <div className={`text-sm rounded-xl px-4 py-2.5 ${uploadMsg.includes("success") || uploadMsg.includes("Imported") ? "bg-status-success-fill/15 text-status-success-text border border-status-success-fill/20" : "bg-status-danger-fill/15 text-status-danger-text border border-status-danger-fill/20"}`}>
            {uploadMsg}
          </div>
        )}

        {error && (
          <div className="text-status-danger-text text-sm bg-status-danger-fill/15 rounded-xl px-4 py-2.5 border border-status-danger-fill/20">
            {error}
          </div>
        )}

        <p className="text-xs text-text-muted">
          Upload <code className="text-text-secondary bg-bg-surface px-1 py-0.5 rounded">.skill</code> or <code className="text-text-secondary bg-bg-surface px-1 py-0.5 rounded">.zip</code> files to add new plugins. Type <code className="text-text-secondary bg-bg-surface px-1 py-0.5 rounded">/skillname</code> in chat to invoke them.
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
            {filtered.map((skill) => {
              const isExpanded = expandedId === skill.id;
              const detail = skillDetails[skill.id];
              const isLoadingDetail = loadingDetail === skill.id;

              return (
                <div
                  key={skill.id}
                  className={`bg-bg-surface rounded-2xl border transition-colors ${isExpanded ? "border-btn-primary/30" : "border-border-subtle hover:border-border-hover"}`}
                >
                  {/* Skill header row */}
                  <div className="px-4 py-3">
                    <div className="flex items-start justify-between gap-3">
                      <button
                        type="button"
                        onClick={() => toggleExpand(skill.id)}
                        className="flex-1 min-w-0 text-left"
                      >
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-mono font-semibold text-sm text-text-primary">
                            /{skill.name}
                          </span>
                          <span className="text-[10px] text-text-muted px-1.5 py-px rounded-pill bg-bg border border-border-subtle">
                            v{skill.version}
                          </span>
                          {skill.author && (
                            <span className="text-[10px] text-text-muted">
                              by {skill.author}
                            </span>
                          )}
                          {skill.needs_internet && (
                            <span className="text-[10px] px-1.5 py-px rounded-pill bg-status-warning-fill/20 text-status-warning-text">
                              needs internet
                            </span>
                          )}
                        </div>
                        <p className="text-text-muted text-xs mt-1.5 leading-relaxed">
                          {skill.description || "No description available"}
                        </p>
                        {skill.tools_required.length > 0 && (
                          <div className="flex flex-wrap gap-1 mt-2">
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
                      </button>

                      <div className="flex items-center gap-2 shrink-0 mt-0.5">
                        <button
                          onClick={() => toggleExpand(skill.id)}
                          className={`p-1 rounded-lg text-text-muted hover:text-text-primary transition-all ${isExpanded ? "rotate-180" : ""}`}
                          title={isExpanded ? "Collapse" : "View details"}
                        >
                          <IconChevronDown size={14} />
                        </button>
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

                  {/* Expanded detail view */}
                  {isExpanded && (
                    <div className="border-t border-border-subtle/50 px-4 py-3 animate-fadeIn">
                      {isLoadingDetail ? (
                        <p className="text-text-muted text-xs">Loading skill details...</p>
                      ) : detail ? (
                        <div className="space-y-3">
                          {detail.system_prompt && (
                            <div>
                              <h4 className="text-[11px] font-semibold text-text-secondary uppercase tracking-wider mb-1.5">System Prompt</h4>
                              <pre className="text-xs text-text-primary bg-bg rounded-xl border border-border-subtle p-3 overflow-x-auto whitespace-pre-wrap font-mono leading-relaxed max-h-64 overflow-y-auto scrollbar-thin">
                                {detail.system_prompt}
                              </pre>
                            </div>
                          )}
                          {detail.files && Object.keys(detail.files).length > 0 && (
                            <div>
                              <h4 className="text-[11px] font-semibold text-text-secondary uppercase tracking-wider mb-1.5">
                                Files ({Object.keys(detail.files).length})
                              </h4>
                              <div className="space-y-2">
                                {Object.entries(detail.files).map(([filename, content]) => (
                                  <details key={filename} className="group">
                                    <summary className="cursor-pointer text-xs font-mono text-btn-primary hover:text-btn-primary-hover transition-colors py-1 select-none">
                                      {filename}
                                    </summary>
                                    <pre className="text-xs text-text-primary bg-bg rounded-xl border border-border-subtle p-3 mt-1 overflow-x-auto whitespace-pre-wrap font-mono leading-relaxed max-h-48 overflow-y-auto scrollbar-thin">
                                      {content}
                                    </pre>
                                  </details>
                                ))}
                              </div>
                            </div>
                          )}
                          <div className="flex items-center gap-4 text-[11px] text-text-muted pt-1">
                            <span>Status: <span className={skill.status === "enabled" ? "text-status-success-text" : "text-text-muted"}>{skill.status}</span></span>
                            {skill.created_at && <span>Added: {new Date(skill.created_at).toLocaleDateString()}</span>}
                          </div>
                        </div>
                      ) : (
                        <p className="text-text-muted text-xs">No details available</p>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
