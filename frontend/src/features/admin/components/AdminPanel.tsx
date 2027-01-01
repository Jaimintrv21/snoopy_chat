import { useState, useEffect, useCallback, Fragment } from "react";
import { api } from "../../../lib/api";
import { IconClose, IconRefresh, IconPlus } from "../../../components/icons";

type Tab = "overview" | "users" | "models" | "audit" | "logs" | "analytics" | "memory" | "connector";

interface OverviewData {
  total_users: number;
  online_now: number;
  active_today: number;
  active_7d: number;
  active_30d: number;
  model_usage: { model: string; requests: number; percent: number; prompt_tokens: number; completion_tokens: number }[];
}

interface Warning {
  type: string;
  message: string;
  severity: "critical" | "warning";
}

export function AdminPanel({ onClose }: { onClose: () => void }) {
  const [tab, setTab] = useState<Tab>("overview");
  const [timeRange, setTimeRange] = useState("");

  const tabs: { key: Tab; label: string }[] = [
    { key: "overview", label: "Overview" },
    { key: "users", label: "Users" },
    { key: "models", label: "AI Models" },
    { key: "memory", label: "Memory" },
    { key: "connector", label: "Connector" },
    { key: "audit", label: "Audit" },
    { key: "logs", label: "Logs" },
    { key: "analytics", label: "Analytics" },
  ];

  return (
    <div className="flex-1 flex flex-col h-full">
      <div className="flex items-center justify-between px-6 py-4 border-b border-border-subtle">
        <h1 className="text-lg font-heading font-semibold text-text-primary">Admin Panel</h1>
        <button onClick={onClose} className="p-1.5 rounded-pill hover:bg-bg text-text-muted transition-colors">
          <IconClose size={18} />
        </button>
      </div>

      <div className="flex items-center gap-1 px-6 py-2 border-b border-border-subtle overflow-x-auto scrollbar-thin">
        {tabs.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`px-4 py-1.5 rounded-pill text-sm font-medium transition-all duration-200 shrink-0 ${
              tab === t.key
                ? "bg-btn-primary/15 text-btn-primary"
                : "text-text-muted hover:text-text-primary hover:bg-bg"
            }`}
          >
            {t.label}
          </button>
        ))}
        <div className="ml-auto flex items-center gap-2 shrink-0">
          <select
            value={timeRange}
            onChange={(e) => setTimeRange(e.target.value)}
            className="bg-bg border border-border-subtle rounded-pill px-3 py-1 text-xs text-text-primary focus:outline-none"
          >
            <option value="">All time</option>
            <option value="today">Today</option>
            <option value="7d">Last 7 days</option>
            <option value="30d">Last 30 days</option>
          </select>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto px-6 py-4">
        {tab === "overview" && <OverviewTab timeRange={timeRange} />}
        {tab === "users" && <UsersTab timeRange={timeRange} />}
        {tab === "models" && <AdminModelsTab />}
        {tab === "audit" && <AuditTab timeRange={timeRange} />}
        {tab === "logs" && <LogsTab timeRange={timeRange} />}
        {tab === "analytics" && <AnalyticsTab timeRange={timeRange} />}
        {tab === "memory" && <AdminMemoryTab />}
        {tab === "connector" && <AdminConnectorTab />}
      </div>
    </div>
  );
}

function StatCard({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div className="bg-bg rounded-[16px] border border-border-subtle px-4 py-3">
      <div className="text-xs text-text-muted mb-1">{label}</div>
      <div className="text-2xl font-heading font-bold text-text-primary">{value}</div>
      {sub && <div className="text-xs text-text-muted mt-1">{sub}</div>}
    </div>
  );
}

interface AdminModel {
  name: string;
  category: string;
  provider: string;
  pc_name: string;
  busy: boolean;
  current_user: string;
  size_bytes: number;
  parameter_count: string;
  context_length: number;
  quantization: string;
  instinct: number;
}

interface PCModelGroup {
  pc_name: string;
  models: AdminModel[];
}

function AdminModelsTab() {
  const [models, setModels] = useState<AdminModel[]>([]);
  const [connectors, setConnectors] = useState<{ id: string; name: string; ip: string; port: number; status: string; is_online: boolean; parallel: number; models: { name: string; enabled: boolean }[] }[]>([]);
  const [loading, setLoading] = useState(true);
  const [actionMsg, setActionMsg] = useState("");

  const fetchData = useCallback(async () => {
    try {
      const [modelsData, connectorsData] = await Promise.all([
        api<{ models: AdminModel[] }>("/api/admin/models").catch(() => ({ models: [] })),
        api<{ connectors: typeof connectors }>("/api/connectors").catch(() => ({ connectors: [] })),
      ]);
      setModels(modelsData.models || []);
      setConnectors(connectorsData.connectors || []);
    } catch {}
    setLoading(false);
  }, []);

  useEffect(() => { fetchData(); }, [fetchData]);
  useEffect(() => { const i = setInterval(fetchData, 8000); return () => clearInterval(i); }, [fetchData]);

  function flash(msg: string) { setActionMsg(msg); setTimeout(() => setActionMsg(""), 2500); }

  async function handleCategoryChange(modelName: string, category: string) {
    try {
      await api("/api/models/category", { method: "PUT", body: JSON.stringify({ model: modelName, category }) });
      flash(`${modelName} → ${category}`);
      fetchData();
    } catch { flash("Failed to change category"); }
  }

  async function handleToggleModel(pcId: string, modelName: string, enable: boolean) {
    try {
      const pc = connectors.find((c) => c.id === pcId);
      if (!pc) return;
      const updatedModels = pc.models.map((m) => m.name === modelName ? { ...m, enabled: enable } : m);
      await api(`/api/connectors/${pcId}`, { method: "PUT", body: JSON.stringify({ models: updatedModels }) });
      flash(`${modelName} ${enable ? "enabled" : "disabled"}`);
      fetchData();
    } catch { flash("Failed"); }
  }

  async function handleInstinctChange(modelName: string, pcName: string, instinct: number) {
    try {
      await api("/api/admin/models/instinct", { method: "PUT", body: JSON.stringify({ model: modelName, pc_name: pcName, instinct }) });
      flash(`${modelName} instinct → ${instinct}`);
      fetchData();
    } catch { flash("Failed to set instinct"); }
  }

  async function handleParallelChange(pcId: string, parallel: number) {
    try {
      await api(`/api/connectors/${pcId}`, { method: "PUT", body: JSON.stringify({ parallel }) });
      flash(`Parallel slots updated`);
      fetchData();
    } catch { flash("Failed"); }
  }

  const pcGroups: PCModelGroup[] = [];
  const pcMap = new Map<string, AdminModel[]>();
  for (const m of models) {
    const arr = pcMap.get(m.pc_name) || [];
    arr.push(m);
    pcMap.set(m.pc_name, arr);
  }
  for (const [pc_name, pcModels] of pcMap) {
    pcGroups.push({ pc_name, models: pcModels });
  }

  if (loading) return <div className="text-text-muted text-sm text-center py-12">Loading...</div>;

  return (
    <div className="space-y-6">
      {actionMsg && <div className="px-4 py-2 rounded-pill bg-btn-primary/15 text-btn-primary text-sm text-center animate-fadeIn">{actionMsg}</div>}

      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-heading font-semibold text-text-primary">AI Models</h3>
          <p className="text-xs text-text-muted mt-0.5">{models.length} models across {pcGroups.length} PC{pcGroups.length !== 1 ? "s" : ""}</p>
        </div>
        <button onClick={fetchData} className="flex items-center gap-1.5 px-3 py-1.5 text-xs rounded-pill bg-bg border border-border-subtle text-text-muted hover:text-text-primary transition-colors">
          <IconRefresh size={12} /> Refresh
        </button>
      </div>

      {pcGroups.length === 0 && (
        <div className="text-center py-12">
          <p className="text-text-muted text-sm">No models discovered</p>
          <p className="text-text-muted/60 text-xs mt-1">Start Ollama or connect a helper PC</p>
        </div>
      )}

      {pcGroups.map((group) => {
        const connector = connectors.find((c) => c.name.toLowerCase() === group.pc_name.toLowerCase() || (group.pc_name === "main" && c.name === "main"));
        return (
          <div key={group.pc_name} className="bg-bg rounded-[16px] border border-border-subtle overflow-hidden">
            <div className="flex items-center justify-between px-4 py-3 bg-bg-surface/50 border-b border-border-subtle">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-[10px] bg-btn-primary/15 flex items-center justify-center">
                  <span className="text-btn-primary text-xs font-bold">{group.pc_name === "main" ? "M" : group.pc_name.charAt(0).toUpperCase()}</span>
                </div>
                <div>
                  <span className="text-sm font-medium text-text-primary">{group.pc_name === "main" ? "Main PC (Local)" : group.pc_name}</span>
                  <span className="text-[11px] text-text-muted ml-2">{group.models.length} model{group.models.length !== 1 ? "s" : ""}</span>
                </div>
              </div>
              {connector && (
                <div className="flex items-center gap-2">
                  <label className="text-[11px] text-text-muted">Parallel slots</label>
                  <select
                    value={connector.parallel}
                    onChange={(e) => handleParallelChange(connector.id, parseInt(e.target.value))}
                    className="bg-bg border border-border-subtle rounded-pill px-2 py-0.5 text-xs text-text-primary focus:outline-none"
                  >
                    {[1, 2, 3, 4, 5, 6, 8].map((n) => <option key={n} value={n}>{n}</option>)}
                  </select>
                </div>
              )}
            </div>

            <div className="divide-y divide-border-subtle/50">
              {group.models.map((model) => {
                const connectorModel = connector?.models.find((cm) => cm.name === model.name);
                const isEnabled = connectorModel ? connectorModel.enabled : true;
                return (
                  <div key={model.name} className={`flex items-center gap-3 px-4 py-2.5 ${!isEnabled ? "opacity-50" : ""}`}>
                    <span className={`w-2 h-2 rounded-pill shrink-0 ${model.busy ? "bg-status-warning-fill" : "bg-status-success-fill"}`} />
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-medium text-text-primary truncate">{model.name}</span>
                        {model.busy && <span className="text-[10px] text-status-warning-text px-1.5 py-0.5 rounded-pill bg-status-warning-fill/15">Busy</span>}
                        {!isEnabled && <span className="text-[10px] text-text-muted px-1.5 py-0.5 rounded-pill bg-bg-surface">Stopped</span>}
                      </div>
                      <div className="flex items-center gap-3 mt-0.5 text-[11px] text-text-muted">
                        {model.parameter_count && <span>{model.parameter_count}</span>}
                        {model.quantization && <span>{model.quantization}</span>}
                        {model.size_bytes > 0 && <span>{(model.size_bytes / 1073741824).toFixed(1)} GB</span>}
                        <span>ctx {model.context_length}</span>
                      </div>
                    </div>

                    <select
                      value={model.category}
                      onChange={(e) => handleCategoryChange(model.name, e.target.value)}
                      className={`text-[11px] px-2.5 py-1 rounded-pill border-0 font-medium focus:outline-none cursor-pointer ${
                        model.category === "coding" ? "bg-blue-500/15 text-blue-400" : "bg-btn-primary/15 text-btn-primary"
                      }`}
                    >
                      <option value="chat">Chat</option>
                      <option value="coding">Coding</option>
                    </select>

                    <div className="flex items-center gap-1.5">
                      <label className="text-[10px] text-text-muted whitespace-nowrap">Instinct</label>
                      <select
                        value={model.instinct || 1}
                        onChange={(e) => handleInstinctChange(model.name, model.pc_name, parseInt(e.target.value))}
                        className="bg-bg border border-border-subtle rounded-pill px-2 py-0.5 text-xs text-text-primary focus:outline-none cursor-pointer"
                      >
                        {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((n) => <option key={n} value={n}>{n}</option>)}
                      </select>
                    </div>

                    {connector && (
                      <button
                        onClick={() => handleToggleModel(connector.id, model.name, !isEnabled)}
                        className={`text-[11px] px-3 py-1 rounded-pill font-medium transition-colors ${
                          isEnabled
                            ? "bg-status-danger-fill/10 text-status-danger-text hover:bg-status-danger-fill/20"
                            : "bg-status-success-fill/10 text-status-success-text hover:bg-status-success-fill/20"
                        }`}
                      >
                        {isEnabled ? "Stop" : "Start"}
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        );
      })}
    </div>
  );
}

function AdminMemoryTab() {
  const [view, setView] = useState<"list" | "graph">("list");
  const [memories, setMemories] = useState<{ id: string; user_id: string; content: string; source_chat_id?: string; created_at: string }[]>([]);
  const [stats, setStats] = useState<{ available: boolean; memories: number; entities: number; relationships: number; summaries: number; users: string[] } | null>(null);
  const [graphData, setGraphData] = useState<{ nodes: { id: string; label: string; type: string; entity_type: string; user_id: string }[]; edges: { source: string; target: string; type: string }[] }>({ nodes: [], edges: [] });
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [syncResult, setSyncResult] = useState("");
  const [userFilter, setUserFilter] = useState("");
  const [skip, setSkip] = useState(0);
  const [total, setTotal] = useState(0);
  const limit = 30;

  useEffect(() => {
    api<typeof stats>("/api/admin/memory/stats").then(setStats).catch(() => setStats({ available: false, memories: 0, entities: 0, relationships: 0, summaries: 0, users: [] }));
  }, []);

  useEffect(() => {
    if (view === "list") loadMemories();
    else loadGraph();
  }, [view, skip, userFilter]);

  async function loadMemories() {
    setLoading(true);
    try {
      const params = new URLSearchParams({ skip: String(skip), limit: String(limit) });
      if (userFilter) params.set("user_id", userFilter);
      const data = await api<{ memories: typeof memories; total: number }>(`/api/admin/memory?${params}`);
      setMemories(data.memories || []); setTotal(data.total || 0);
    } catch { setMemories([]); setTotal(0); }
    setLoading(false);
  }

  async function loadGraph() {
    setLoading(true);
    try {
      const params = new URLSearchParams({ limit: "150" });
      if (userFilter) params.set("user_id", userFilter);
      const data = await api<typeof graphData>(`/api/admin/memory/graph?${params}`);
      setGraphData(data);
    } catch { setGraphData({ nodes: [], edges: [] }); }
    setLoading(false);
  }

  if (stats && !stats.available) {
    return (
      <div className="text-center py-12">
        <p className="text-text-muted text-sm mb-1">Memory is offline</p>
        <p className="text-text-muted/60 text-xs">Neo4j is not connected.</p>
      </div>
    );
  }

  const nodeColors: Record<string, string> = { memory: "#6366f1", entity: "#f59e0b", summary: "#10b981" };

  return (
    <div className="space-y-4">
      {stats && (
        <div className="grid grid-cols-4 gap-3">
          {[
            { label: "Memories", value: stats.memories },
            { label: "Entities", value: stats.entities },
            { label: "Relationships", value: stats.relationships },
            { label: "Summaries", value: stats.summaries },
          ].map((s) => (
            <div key={s.label} className="bg-bg rounded-[14px] border border-border-subtle p-3 text-center">
              <div className="text-lg font-heading font-bold text-text-primary">{s.value}</div>
              <div className="text-[11px] text-text-muted">{s.label}</div>
            </div>
          ))}
        </div>
      )}

      <div className="flex items-center gap-2">
        <button onClick={() => { setView("list"); setSkip(0); }} className={`px-3 py-1 rounded-pill text-xs font-medium transition-colors ${view === "list" ? "bg-btn-primary/15 text-btn-primary" : "text-text-muted"}`}>Memories</button>
        <button onClick={() => setView("graph")} className={`px-3 py-1 rounded-pill text-xs font-medium transition-colors ${view === "graph" ? "bg-btn-primary/15 text-btn-primary" : "text-text-muted"}`}>Graph</button>
        <button
          disabled={syncing}
          onClick={async () => {
            setSyncing(true); setSyncResult("");
            try {
              const res = await api<{ ok: boolean; chats_queued: number }>("/api/memory/sync", { method: "POST" });
              setSyncResult(`Queued ${res.chats_queued} chats for extraction`);
              setTimeout(() => { loadMemories(); loadGraph(); api<typeof stats>("/api/admin/memory/stats").then(setStats); }, 15000);
            } catch { setSyncResult("Sync failed"); }
            setSyncing(false);
          }}
          className="px-3 py-1 rounded-pill text-xs font-medium bg-status-success-fill/20 text-status-success-text hover:bg-status-success-fill/30 transition-colors disabled:opacity-50"
        >{syncing ? "Syncing..." : "Sync Memories"}</button>
        {syncResult && <span className="text-[11px] text-status-success-text">{syncResult}</span>}
        {stats && stats.users.length > 0 && (
          <select value={userFilter} onChange={(e) => { setUserFilter(e.target.value); setSkip(0); }} className="ml-auto bg-bg border border-border-subtle rounded-pill px-3 py-1 text-xs text-text-primary">
            <option value="">All users</option>
            {stats.users.map((u) => <option key={u} value={u}>{u}</option>)}
          </select>
        )}
      </div>

      {loading ? (
        <p className="text-sm text-text-muted text-center py-8">Loading...</p>
      ) : view === "list" ? (
        <>
          {memories.length === 0 ? (
            <p className="text-sm text-text-muted text-center py-8">No memories stored yet</p>
          ) : (
            <div className="space-y-2">
              {memories.map((mem) => (
                <div key={mem.id} className="bg-bg rounded-[14px] border border-border-subtle p-3">
                  <p className="text-sm text-text-primary leading-relaxed">{mem.content}</p>
                  <div className="flex items-center gap-3 mt-2 text-[11px] text-text-muted">
                    <span className="px-2 py-0.5 rounded-pill bg-indigo-500/15 text-indigo-400">{mem.user_id}</span>
                    {mem.source_chat_id && <span>Chat: {mem.source_chat_id.slice(0, 8)}</span>}
                    {mem.created_at && <span>{new Date(mem.created_at).toLocaleDateString()}</span>}
                  </div>
                </div>
              ))}
            </div>
          )}
          {total > limit && (
            <div className="flex items-center justify-between text-sm text-text-muted">
              <span>{total} memories</span>
              <div className="flex gap-2">
                <button onClick={() => setSkip(Math.max(0, skip - limit))} disabled={skip === 0} className="px-3 py-1 rounded-pill bg-bg border border-border-subtle disabled:opacity-40">Prev</button>
                <button onClick={() => setSkip(skip + limit)} disabled={skip + limit >= total} className="px-3 py-1 rounded-pill bg-bg border border-border-subtle disabled:opacity-40">Next</button>
              </div>
            </div>
          )}
        </>
      ) : (
        <div className="bg-bg rounded-[20px] border border-border-subtle p-4" style={{ minHeight: 400 }}>
          {graphData.nodes.length === 0 ? (
            <p className="text-sm text-text-muted text-center py-8">No graph data</p>
          ) : (
            <svg viewBox="0 0 800 500" className="w-full" style={{ height: 450 }}>
              <defs>
                <marker id="arrowhead" markerWidth="8" markerHeight="6" refX="8" refY="3" orient="auto">
                  <polygon points="0 0, 8 3, 0 6" fill="var(--text-muted)" opacity="0.4" />
                </marker>
              </defs>
              {(() => {
                const nodeMap = new Map(graphData.nodes.map((n, i) => {
                  const angle = (2 * Math.PI * i) / graphData.nodes.length;
                  const rx = 320, ry = 180;
                  return [n.id, { ...n, x: 400 + rx * Math.cos(angle), y: 250 + ry * Math.sin(angle) }];
                }));
                return (
                  <>
                    {graphData.edges.map((e, i) => {
                      const src = nodeMap.get(e.source);
                      const tgt = nodeMap.get(e.target);
                      if (!src || !tgt) return null;
                      return <line key={i} x1={src.x} y1={src.y} x2={tgt.x} y2={tgt.y} stroke="var(--text-muted)" strokeOpacity="0.25" strokeWidth="1" markerEnd="url(#arrowhead)" />;
                    })}
                    {[...nodeMap.values()].map((n) => (
                      <g key={n.id}>
                        <circle cx={n.x} cy={n.y} r={n.type === "entity" ? 10 : 7} fill={nodeColors[n.type] || "#6366f1"} opacity="0.85" />
                        <title>{n.type}: {n.label}</title>
                        <text x={n.x} y={n.y + 18} textAnchor="middle" fill="var(--text-muted)" fontSize="8" opacity="0.7">
                          {n.label.length > 20 ? n.label.slice(0, 20) + "…" : n.label}
                        </text>
                      </g>
                    ))}
                  </>
                );
              })()}
            </svg>
          )}
          <div className="flex items-center justify-center gap-6 mt-2 text-[11px] text-text-muted">
            <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full" style={{ background: "#6366f1" }} /> Memory</span>
            <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full" style={{ background: "#f59e0b" }} /> Entity</span>
            <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full" style={{ background: "#10b981" }} /> Summary</span>
          </div>
        </div>
      )}
    </div>
  );
}

interface ConnectorModel { name: string; category: string; enabled: boolean; }
interface ConnectorPC {
  id: string; name: string; ip: string; port: number; status: string; enabled: boolean; parallel: number;
  models: ConnectorModel[]; loaded_models: string[]; draining: boolean; is_online: boolean;
  last_heartbeat: string | null; latency_ms: number;
  events: { level: string; message: string; ts: string }[];
  active_slots?: { slot_id: string; model: string; user_id: string; elapsed: number }[];
}
interface PairingInfo { hostname: string; ip: string; port: number; code: string; code_expired: boolean; }
interface TestResult { reachable: boolean; version: string; models: string[]; latency_ms: number; tps: number; error: string; }

function AdminConnectorTab() {
  const [pcs, setPcs] = useState<ConnectorPC[]>([]);
  const [pairing, setPairing] = useState<PairingInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showAdd, setShowAdd] = useState(false);
  const [addName, setAddName] = useState("");
  const [addIp, setAddIp] = useState("");
  const [addPort, setAddPort] = useState("11436");
  const [testingId, setTestingId] = useState("");
  const [testResult, setTestResult] = useState<TestResult | null>(null);
  const [selectedPc, setSelectedPc] = useState<string | null>(null);

  const fetchData = useCallback(async () => {
    try {
      const [pcData, pairingData] = await Promise.all([
        api<{ connectors: ConnectorPC[] }>("/api/connectors"),
        api<PairingInfo>("/api/connectors/pairing"),
      ]);
      setPcs(pcData.connectors); setPairing(pairingData); setError("");
    } catch { setError("Failed to load connectors"); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { fetchData(); }, [fetchData]);
  useEffect(() => { const i = setInterval(fetchData, 10000); return () => clearInterval(i); }, [fetchData]);

  async function handleAdd() {
    if (!addName.trim() || !addIp.trim()) return;
    try { await api("/api/connectors", { method: "POST", body: JSON.stringify({ name: addName, ip: addIp, port: parseInt(addPort) }) }); setShowAdd(false); setAddName(""); setAddIp(""); setAddPort("11436"); fetchData(); }
    catch (e: unknown) { setError(e instanceof Error ? e.message : "Failed"); }
  }

  async function handleAction(pcId: string, action: string) {
    try { await api(`/api/connectors/${pcId}/${action}`, { method: "POST" }); fetchData(); }
    catch (e: unknown) { setError(e instanceof Error ? e.message : "Failed"); }
  }

  async function handleRemove(pcId: string) {
    try { await api(`/api/connectors/${pcId}`, { method: "DELETE" }); if (selectedPc === pcId) setSelectedPc(null); fetchData(); }
    catch (e: unknown) { setError(e instanceof Error ? e.message : "Failed"); }
  }

  async function handleTest(pcId: string) {
    setTestingId(pcId); setTestResult(null);
    try { const r = await api<TestResult>(`/api/connectors/${pcId}/test`, { method: "POST" }); setTestResult(r); fetchData(); }
    catch { setTestResult({ reachable: false, version: "", models: [], latency_ms: 0, tps: 0, error: "Test failed" }); }
    finally { setTestingId(""); }
  }

  async function handleRegenerateCode() {
    try { const d = await api<{ code: string }>("/api/connectors/pairing/regenerate", { method: "POST" }); setPairing((p) => p ? { ...p, code: d.code, code_expired: false } : p); }
    catch { setError("Failed to regenerate"); }
  }

  return (
    <div className="space-y-4">
      {error && <div className="px-4 py-2.5 rounded-pill bg-status-danger-fill/10 text-status-danger-text text-sm">{error}</div>}

      {pairing && (
        <div className="bg-bg rounded-[16px] border border-border-subtle p-4 space-y-3">
          <h3 className="text-sm font-heading font-semibold text-text-primary">Main PC</h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
            <div><span className="text-text-muted">Hostname</span><p className="text-text-primary font-mono">{pairing.hostname}</p></div>
            <div><span className="text-text-muted">IP</span><p className="text-text-primary font-mono">{pairing.ip}</p></div>
            <div><span className="text-text-muted">Port</span><p className="text-text-primary font-mono">{pairing.port}</p></div>
            <div>
              <span className="text-text-muted">Pairing Code</span>
              <div className="flex items-center gap-2">
                <p className={`font-mono font-bold ${pairing.code_expired ? "text-status-danger-text" : "text-btn-primary"}`}>{pairing.code}</p>
                <button onClick={handleRegenerateCode} className="p-1 rounded-pill hover:bg-bg-surface text-text-muted"><IconRefresh size={12} /></button>
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="flex items-center gap-2">
        <button onClick={() => setShowAdd(!showAdd)} className="flex items-center gap-1.5 px-4 py-2 text-sm font-medium rounded-pill bg-btn-primary text-btn-primary-text hover:bg-btn-primary-hover transition-colors"><IconPlus size={14} /> Add PC</button>
        <button onClick={fetchData} className="flex items-center gap-1.5 px-4 py-2 text-sm rounded-pill bg-bg border border-border-subtle text-text-muted hover:text-text-primary transition-colors"><IconRefresh size={14} /> Refresh</button>
      </div>

      {showAdd && (
        <div className="bg-bg rounded-[16px] border border-border-subtle p-4 space-y-3">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <input value={addName} onChange={(e) => setAddName(e.target.value)} placeholder="Name" className="px-4 py-2 rounded-pill bg-bg-surface border border-border-subtle text-sm text-text-primary placeholder:text-text-muted focus:border-btn-primary focus:outline-none" />
            <input value={addIp} onChange={(e) => setAddIp(e.target.value)} placeholder="IP address" className="px-4 py-2 rounded-pill bg-bg-surface border border-border-subtle text-sm text-text-primary placeholder:text-text-muted focus:border-btn-primary focus:outline-none" />
            <input value={addPort} onChange={(e) => setAddPort(e.target.value)} placeholder="Port" className="px-4 py-2 rounded-pill bg-bg-surface border border-border-subtle text-sm text-text-primary placeholder:text-text-muted focus:border-btn-primary focus:outline-none" />
          </div>
          <div className="flex gap-2">
            <button onClick={handleAdd} className="px-4 py-2 text-sm rounded-pill bg-btn-primary text-btn-primary-text hover:bg-btn-primary-hover transition-colors">Add</button>
            <button onClick={() => setShowAdd(false)} className="px-4 py-2 text-sm rounded-pill text-text-muted hover:text-text-primary transition-colors">Cancel</button>
          </div>
        </div>
      )}

      {loading && <p className="text-sm text-text-muted text-center py-8">Loading...</p>}
      {!loading && pcs.length === 0 && <p className="text-sm text-text-muted text-center py-8">No helper PCs connected</p>}

      {!loading && pcs.map((pc) => (
        <div key={pc.id} className={`bg-bg rounded-[16px] border border-border-subtle p-4 space-y-3 cursor-pointer transition-all duration-200 ${selectedPc === pc.id ? "ring-1 ring-btn-primary" : ""}`}>
          <div className="flex items-center justify-between" onClick={() => setSelectedPc(selectedPc === pc.id ? null : pc.id)}>
            <div className="flex items-center gap-3 flex-wrap">
              <div className={`w-2 h-2 rounded-pill ${pc.is_online ? "bg-emerald-400" : "bg-zinc-500"}`} />
              <span className="text-sm font-medium text-text-primary">{pc.name}</span>
              <span className="text-xs font-mono text-text-muted">{pc.ip}:{pc.port}</span>
              <StatusBadge status={pc.status} online={pc.is_online} draining={pc.draining} />
            </div>
            {pc.latency_ms > 0 && <span className="text-xs text-text-muted">{pc.latency_ms}ms</span>}
          </div>

          {pc.models.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {pc.models.map((m) => (
                <span key={m.name} className={`px-2.5 py-0.5 text-[11px] rounded-pill ${m.enabled ? m.category === "coding" ? "bg-blue-500/15 text-blue-400" : "bg-btn-primary/15 text-btn-primary" : "bg-zinc-500/15 text-zinc-500 line-through"}`}>
                  {m.name}{pc.loaded_models.includes(m.name) ? " ●" : ""}
                </span>
              ))}
            </div>
          )}

          <div className="flex flex-wrap items-center gap-2">
            {pc.status === "pending" && (<><ActionBtn label="Approve" onClick={() => handleAction(pc.id, "approve")} primary /><ActionBtn label="Reject" onClick={() => handleAction(pc.id, "reject")} danger /></>)}
            {pc.status === "approved" && !pc.draining && (<><ActionBtn label="Test" onClick={() => handleTest(pc.id)} loading={testingId === pc.id} /><ActionBtn label="Drain" onClick={() => handleAction(pc.id, "drain")} /><ActionBtn label="Disable" onClick={() => handleAction(pc.id, "disable")} /></>)}
            {pc.draining && <ActionBtn label="Resume" onClick={() => handleAction(pc.id, "undrain")} primary />}
            {pc.status === "disabled" && <ActionBtn label="Enable" onClick={() => handleAction(pc.id, "enable")} primary />}
            <ActionBtn label="Remove" onClick={() => handleRemove(pc.id)} danger />
          </div>

          {testingId === "" && testResult && selectedPc === pc.id && (
            <div className="bg-bg-surface rounded-[12px] p-3 text-xs">
              <span className={testResult.reachable ? "text-emerald-400" : "text-status-danger-text"}>{testResult.reachable ? "Reachable" : "Unreachable"}</span>
              {testResult.error && <span className="ml-2 text-status-danger-text">{testResult.error}</span>}
            </div>
          )}

          {selectedPc === pc.id && pc.events.length > 0 && (
            <div className="pt-2 border-t border-border-subtle">
              <h4 className="text-xs font-medium text-text-muted mb-1.5">Recent Events</h4>
              <div className="max-h-32 overflow-y-auto space-y-1 scrollbar-thin">
                {pc.events.slice(-10).reverse().map((ev, i) => (
                  <div key={i} className="flex gap-2 text-[11px]">
                    <span className={ev.level === "error" ? "text-status-danger-text" : ev.level === "warning" ? "text-amber-400" : "text-text-muted"}>{ev.level}</span>
                    <span className="text-text-muted">{ev.ts ? new Date(ev.ts).toLocaleTimeString() : ""}</span>
                    <span className="text-text-primary">{ev.message}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

function StatusBadge({ status, online, draining }: { status: string; online: boolean; draining: boolean }) {
  if (draining) return <span className="px-2 py-0.5 text-[10px] font-medium rounded-pill bg-amber-500/15 text-amber-400">Draining</span>;
  if (status === "approved" && online) return <span className="px-2 py-0.5 text-[10px] font-medium rounded-pill bg-emerald-500/15 text-emerald-400">Online</span>;
  if (status === "approved" && !online) return <span className="px-2 py-0.5 text-[10px] font-medium rounded-pill bg-status-danger-fill/15 text-status-danger-text">Offline</span>;
  if (status === "pending") return <span className="px-2 py-0.5 text-[10px] font-medium rounded-pill bg-blue-500/15 text-blue-400">Pending</span>;
  return <span className="px-2 py-0.5 text-[10px] font-medium rounded-pill bg-zinc-500/15 text-zinc-400">{status}</span>;
}

function ActionBtn({ label, onClick, primary, danger, loading }: { label: string; onClick: () => void; primary?: boolean; danger?: boolean; loading?: boolean }) {
  return (
    <button
      onClick={(e) => { e.stopPropagation(); onClick(); }}
      disabled={loading}
      className={`px-3 py-1 text-[11px] font-medium rounded-pill transition-colors ${
        primary ? "bg-btn-primary text-btn-primary-text hover:bg-btn-primary-hover"
        : danger ? "bg-status-danger-fill/10 text-status-danger-text hover:bg-status-danger-fill/20"
        : "bg-bg-surface text-text-muted hover:text-text-primary"
      } ${loading ? "opacity-50" : ""}`}
    >
      {loading ? "Testing..." : label}
    </button>
  );
}

function OverviewTab({ timeRange }: { timeRange: string }) {
  const [data, setData] = useState<OverviewData | null>(null);
  const [warnings, setWarnings] = useState<{ criticals: Warning[]; warnings: Warning[] }>({ criticals: [], warnings: [] });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    const params = timeRange ? `?preset=${timeRange}` : "";
    Promise.all([
      api<OverviewData>(`/api/admin/overview${params}`).catch(() => null),
      api<{ criticals: Warning[]; warnings: Warning[] }>("/api/admin/warnings").catch(() => ({ criticals: [], warnings: [] })),
    ]).then(([overview, warns]) => { if (overview) setData(overview); setWarnings(warns); setLoading(false); });
  }, [timeRange]);

  if (loading) return <div className="text-text-muted text-sm text-center py-12">Loading...</div>;
  if (!data) return <div className="text-status-danger-text text-sm text-center py-12">Failed to load overview</div>;

  return (
    <div className="space-y-6">
      {warnings.criticals.map((w) => (
        <div key={w.type} className="bg-red-500/10 border border-red-500/30 rounded-[16px] px-4 py-3 text-red-400 text-sm"><span className="font-medium">Critical:</span> {w.message}</div>
      ))}
      {warnings.warnings.map((w) => (
        <div key={w.type} className="bg-amber-500/10 border border-amber-500/30 rounded-[16px] px-4 py-3 text-amber-400 text-sm"><span className="font-medium">Warning:</span> {w.message}</div>
      ))}

      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        <StatCard label="Total Users" value={data.total_users} />
        <StatCard label="Online Now" value={data.online_now} />
        <StatCard label="Active Today" value={data.active_today} />
        <StatCard label="Active 7 Days" value={data.active_7d} />
        <StatCard label="Active 30 Days" value={data.active_30d} />
      </div>

      <div>
        <h3 className="text-sm font-heading font-semibold text-text-primary mb-3">Model Usage</h3>
        {data.model_usage.length === 0 ? <div className="text-text-muted text-sm">No model usage data</div> : (
          <div className="space-y-2">
            {data.model_usage.map((m) => (
              <div key={m.model} className="bg-bg rounded-[14px] border border-border-subtle px-4 py-2 flex items-center justify-between">
                <div><span className="text-sm font-medium text-text-primary">{m.model}</span><span className="text-xs text-text-muted ml-2">{m.percent}%</span></div>
                <div className="text-xs text-text-muted">{m.requests} req · {((m.prompt_tokens + m.completion_tokens) / 1000).toFixed(1)}k tok</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function UsersTab({ timeRange: _timeRange }: { timeRange: string }) {
  const [users, setUsers] = useState<Record<string, unknown>[]>([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState("created_at");
  const [sortDir, setSortDir] = useState(-1);
  const [skip, setSkip] = useState(0);
  const [expandedUser, setExpandedUser] = useState<string | null>(null);
  const [newPassword, setNewPassword] = useState("");
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState("");
  const limit = 20;

  useEffect(() => { loadUsers(); }, [search, sortBy, sortDir, skip]);

  async function loadUsers() {
    try {
      const params = new URLSearchParams({ skip: String(skip), limit: String(limit), sort_by: sortBy, sort_dir: String(sortDir), ...(search ? { search } : {}) });
      const data = await api<{ users: Record<string, unknown>[]; total: number }>(`/api/admin/users?${params}`);
      setUsers(data.users); setTotal(data.total);
    } catch {}
  }

  function handleSort(col: string) { if (sortBy === col) setSortDir((d) => d * -1); else { setSortBy(col); setSortDir(-1); } }

  function flash(msg: string) { setActionMsg(msg); setTimeout(() => setActionMsg(""), 2500); }

  async function handleRoleChange(userId: string, role: string) {
    try {
      await api(`/api/admin/users/${userId}`, { method: "PUT", body: JSON.stringify({ role }) });
      flash("Role updated"); loadUsers();
    } catch { flash("Failed to update role"); }
  }

  async function handleStatusChange(userId: string, status: string) {
    try {
      await api(`/api/admin/users/${userId}`, { method: "PUT", body: JSON.stringify({ status }) });
      flash("Status updated"); loadUsers();
    } catch { flash("Failed to update status"); }
  }

  async function handleResetPassword(userId: string) {
    if (newPassword.length < 6) { flash("Password must be 6+ characters"); return; }
    try {
      await api(`/api/admin/users/${userId}/reset-password`, { method: "POST", body: JSON.stringify({ password: newPassword }) });
      setNewPassword(""); flash("Password reset");
    } catch { flash("Failed to reset password"); }
  }

  async function handleDelete(userId: string) {
    try {
      await api(`/api/admin/users/${userId}`, { method: "DELETE", body: JSON.stringify({ confirm: userId }) });
      setConfirmDelete(null); setExpandedUser(null); flash("User deleted"); loadUsers();
    } catch { flash("Failed to delete user"); }
  }

  const statusColors: Record<string, string> = {
    active: "bg-green-500/20 text-green-400",
    paused: "bg-amber-500/20 text-amber-400",
    suspended: "bg-amber-500/20 text-amber-400",
    blocked: "bg-red-500/20 text-red-400",
  };

  return (
    <div className="space-y-4">
      {actionMsg && <div className="px-4 py-2 rounded-pill bg-btn-primary/15 text-btn-primary text-sm text-center animate-fadeIn">{actionMsg}</div>}

      <input value={search} onChange={(e) => { setSearch(e.target.value); setSkip(0); }} placeholder="Search users..."
        className="w-full max-w-sm px-4 py-2 rounded-pill bg-bg border border-border-subtle text-text-primary text-sm placeholder:text-text-muted focus:outline-none focus:border-btn-primary" />

      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead><tr className="border-b border-border-subtle">
            {[{ key: "username", label: "Username" },{ key: "role", label: "Role" },{ key: "status", label: "Status" },{ key: "created_at", label: "Created" },{ key: "last_login", label: "Last Login" },{ key: "actions", label: "" }].map((col) => (
              <th key={col.key} onClick={() => col.key !== "actions" && handleSort(col.key)} className={`text-left px-3 py-2 text-text-muted font-medium ${col.key !== "actions" ? "cursor-pointer hover:text-text-primary" : ""}`}>
                {col.label}{sortBy === col.key && (sortDir === 1 ? " \u2191" : " \u2193")}
              </th>
            ))}
          </tr></thead>
          <tbody>
            {users.map((u) => {
              const uid = String(u.id);
              const isExpanded = expandedUser === uid;
              const userStatus = String(u.status || "active");
              const userRole = String(u.role || "user");
              return (
                <Fragment key={uid}>
                  <tr className={`border-b border-border-subtle/50 transition-colors ${isExpanded ? "bg-bg-surface/50" : "hover:bg-bg-surface/30"}`}>
                    <td className="px-3 py-2.5 text-text-primary font-medium">{String(u.username)}</td>
                    <td className="px-3 py-2.5">
                      <select
                        value={userRole}
                        onChange={(e) => handleRoleChange(uid, e.target.value)}
                        className="text-xs px-2 py-1 rounded-pill bg-transparent border border-border-subtle text-text-primary focus:outline-none focus:border-btn-primary cursor-pointer"
                      >
                        <option value="user">User</option>
                        <option value="admin">Admin</option>
                      </select>
                    </td>
                    <td className="px-3 py-2.5">
                      <select
                        value={userStatus}
                        onChange={(e) => handleStatusChange(uid, e.target.value)}
                        className={`text-xs px-2 py-1 rounded-pill border-0 font-medium focus:outline-none cursor-pointer ${statusColors[userStatus] || "bg-bg-surface text-text-muted"}`}
                      >
                        <option value="active">Active</option>
                        <option value="suspended">Paused</option>
                        <option value="blocked">Blocked</option>
                      </select>
                    </td>
                    <td className="px-3 py-2.5 text-text-muted text-xs">{formatDate(u.created_at)}</td>
                    <td className="px-3 py-2.5 text-text-muted text-xs">{formatDate(u.last_login)}</td>
                    <td className="px-3 py-2.5">
                      <button
                        onClick={() => { setExpandedUser(isExpanded ? null : uid); setNewPassword(""); setConfirmDelete(null); }}
                        className="text-xs px-3 py-1 rounded-pill bg-bg-surface text-text-muted hover:text-text-primary transition-colors"
                      >
                        {isExpanded ? "Close" : "Manage"}
                      </button>
                    </td>
                  </tr>
                  {isExpanded && (
                    <tr className="border-b border-border-subtle/50 bg-bg-surface/30">
                      <td colSpan={6} className="px-4 py-3">
                        <div className="flex flex-wrap items-end gap-4">
                          {/* Password reset */}
                          <div className="flex items-end gap-2">
                            <div>
                              <label className="text-[11px] text-text-muted block mb-1">New Password</label>
                              <input
                                type="password"
                                value={newPassword}
                                onChange={(e) => setNewPassword(e.target.value)}
                                placeholder="Min 6 characters"
                                className="px-3 py-1.5 rounded-pill bg-bg border border-border-subtle text-xs text-text-primary placeholder:text-text-muted w-44 focus:outline-none focus:border-btn-primary"
                              />
                            </div>
                            <button
                              onClick={() => handleResetPassword(uid)}
                              disabled={newPassword.length < 6}
                              className="px-3 py-1.5 text-xs rounded-pill bg-btn-primary text-btn-primary-text hover:bg-btn-primary-hover disabled:opacity-40 transition-colors"
                            >
                              Reset Password
                            </button>
                          </div>

                          {/* Token usage */}
                          <div className="text-xs text-text-muted">
                            <span className="block text-[11px] mb-1">Messages</span>
                            <span className="text-text-primary font-mono">{u.message_count != null ? String(u.message_count) : "\u2014"}</span>
                          </div>

                          {/* Delete */}
                          <div className="ml-auto">
                            {confirmDelete === uid ? (
                              <div className="flex items-center gap-2">
                                <span className="text-xs text-status-danger-text">Delete permanently?</span>
                                <button onClick={() => handleDelete(uid)} className="px-3 py-1.5 text-xs rounded-pill bg-status-danger-fill text-white hover:opacity-90 transition-colors">Yes, Delete</button>
                                <button onClick={() => setConfirmDelete(null)} className="px-3 py-1.5 text-xs rounded-pill text-text-muted hover:text-text-primary transition-colors">Cancel</button>
                              </div>
                            ) : (
                              <button
                                onClick={() => setConfirmDelete(uid)}
                                className="px-3 py-1.5 text-xs rounded-pill bg-status-danger-fill/10 text-status-danger-text hover:bg-status-danger-fill/20 transition-colors"
                              >
                                Delete User
                              </button>
                            )}
                          </div>
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="flex items-center justify-between text-sm text-text-muted">
        <span>{total} users</span>
        <div className="flex gap-2">
          <button onClick={() => setSkip(Math.max(0, skip - limit))} disabled={skip === 0} className="px-3 py-1 rounded-pill bg-bg border border-border-subtle disabled:opacity-40">Prev</button>
          <button onClick={() => setSkip(skip + limit)} disabled={skip + limit >= total} className="px-3 py-1 rounded-pill bg-bg border border-border-subtle disabled:opacity-40">Next</button>
        </div>
      </div>
    </div>
  );
}

function AuditTab({ timeRange }: { timeRange: string }) {
  const [entries, setEntries] = useState<Record<string, unknown>[]>([]);
  const [total, setTotal] = useState(0);
  const [skip, setSkip] = useState(0);
  const limit = 50;

  useEffect(() => { loadAudit(); }, [skip, timeRange]);

  async function loadAudit() {
    try {
      const data = await api<{ entries: Record<string, unknown>[]; total: number }>(`/api/admin/audit?skip=${skip}&limit=${limit}`);
      setEntries(data.entries); setTotal(data.total);
    } catch {}
  }

  async function exportCsv() {
    try {
      const res = await fetch("/api/admin/audit/export", { credentials: "include" });
      const blob = await res.blob();
      const url = URL.createObjectURL(blob); const a = document.createElement("a"); a.href = url; a.download = "audit_log.csv"; a.click(); URL.revokeObjectURL(url);
    } catch {}
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-heading font-semibold text-text-primary">Audit Log</h3>
        <button onClick={exportCsv} className="text-xs px-3 py-1 rounded-pill bg-bg border border-border-subtle text-text-muted hover:text-text-primary transition-colors">Export CSV</button>
      </div>
      {entries.length === 0 ? <div className="text-text-muted text-sm text-center py-12">No entries</div> : (
        <div className="space-y-2">
          {entries.map((e) => (
            <div key={String(e.id)} className="bg-bg rounded-[14px] border border-border-subtle px-4 py-2 flex items-center justify-between text-sm">
              <div><span className="font-medium text-text-primary">{String(e.action)}</span>{String(e.target_type || "") && <span className="text-text-muted ml-2">→ {String(e.target_type)}</span>}</div>
              <div className="text-xs text-text-muted">{formatDate(e.created_at)}</div>
            </div>
          ))}
        </div>
      )}
      <div className="flex items-center justify-between text-sm text-text-muted">
        <span>{total} entries</span>
        <div className="flex gap-2">
          <button onClick={() => setSkip(Math.max(0, skip - limit))} disabled={skip === 0} className="px-3 py-1 rounded-pill bg-bg border border-border-subtle disabled:opacity-40">Prev</button>
          <button onClick={() => setSkip(skip + limit)} disabled={skip + limit >= total} className="px-3 py-1 rounded-pill bg-bg border border-border-subtle disabled:opacity-40">Next</button>
        </div>
      </div>
    </div>
  );
}

function LogsTab({ timeRange }: { timeRange: string }) {
  const [entries, setEntries] = useState<Record<string, unknown>[]>([]);
  const [total, setTotal] = useState(0);
  const [level, setLevel] = useState("");
  const [component, setComponent] = useState("");
  const [search, setSearch] = useState("");
  const [skip, setSkip] = useState(0);
  const [selected, setSelected] = useState<Record<string, unknown> | null>(null);
  const [view, setView] = useState<"stream" | "errors">("stream");
  const [errorGroups, setErrorGroups] = useState<Record<string, unknown>[]>([]);
  const limit = 50;

  useEffect(() => { if (view === "stream") loadLogs(); else loadErrorGroups(); }, [skip, level, component, search, timeRange, view]);

  async function loadLogs() {
    try {
      const params = new URLSearchParams({ skip: String(skip), limit: String(limit) });
      if (level) params.set("level", level); if (component) params.set("component", component); if (search) params.set("search", search); if (timeRange) params.set("preset", timeRange);
      const data = await api<{ entries: Record<string, unknown>[]; total: number }>(`/api/admin/logs?${params}`);
      setEntries(data.entries); setTotal(data.total);
    } catch {}
  }

  async function loadErrorGroups() {
    try {
      const params = new URLSearchParams(); if (timeRange) params.set("preset", timeRange);
      const data = await api<{ groups: Record<string, unknown>[] }>(`/api/admin/logs/errors?${params}`);
      setErrorGroups(data.groups);
    } catch {}
  }

  async function loadDetail(id: string) { try { const d = await api<{ entry: Record<string, unknown> }>(`/api/admin/logs/${id}`); setSelected(d.entry); } catch {} }

  async function exportLogs(fmt: string) {
    try {
      const params = new URLSearchParams({ format: fmt }); if (timeRange) params.set("preset", timeRange);
      const res = await fetch(`/api/admin/logs/export?${params}`, { credentials: "include" });
      const blob = await res.blob(); const url = URL.createObjectURL(blob); const a = document.createElement("a"); a.href = url; a.download = `logs.${fmt}`; a.click(); URL.revokeObjectURL(url);
    } catch {}
  }

  const levelColors: Record<string, string> = { Critical: "bg-red-500/20 text-red-400", Error: "bg-red-500/15 text-red-400", Warning: "bg-amber-500/15 text-amber-400", Info: "bg-blue-500/15 text-blue-400", Debug: "bg-bg-surface text-text-muted" };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <button onClick={() => setView("stream")} className={`px-3 py-1 rounded-pill text-xs font-medium transition-colors ${view === "stream" ? "bg-btn-primary/15 text-btn-primary" : "text-text-muted"}`}>Stream</button>
        <button onClick={() => setView("errors")} className={`px-3 py-1 rounded-pill text-xs font-medium transition-colors ${view === "errors" ? "bg-btn-primary/15 text-btn-primary" : "text-text-muted"}`}>Errors</button>
        {view === "stream" && (
          <>
            <select value={level} onChange={(e) => { setLevel(e.target.value); setSkip(0); }} className="bg-bg border border-border-subtle rounded-pill px-3 py-1 text-xs text-text-primary"><option value="">All levels</option>{["Critical","Error","Warning","Info","Debug"].map((l) => <option key={l} value={l}>{l}</option>)}</select>
            <select value={component} onChange={(e) => { setComponent(e.target.value); setSkip(0); }} className="bg-bg border border-border-subtle rounded-pill px-3 py-1 text-xs text-text-primary"><option value="">All</option>{["frontend","api","auth","model","agent","memory","database","plugin","system"].map((c) => <option key={c} value={c}>{c}</option>)}</select>
            <input value={search} onChange={(e) => { setSearch(e.target.value); setSkip(0); }} placeholder="Search..." className="px-3 py-1 rounded-pill bg-bg border border-border-subtle text-xs text-text-primary placeholder:text-text-muted w-40" />
          </>
        )}
        <div className="ml-auto flex gap-1">
          <button onClick={() => exportLogs("csv")} className="text-xs px-3 py-1 rounded-pill bg-bg border border-border-subtle text-text-muted">CSV</button>
          <button onClick={() => exportLogs("json")} className="text-xs px-3 py-1 rounded-pill bg-bg border border-border-subtle text-text-muted">JSON</button>
        </div>
      </div>

      {view === "errors" ? (
        <div className="space-y-2">
          {errorGroups.length === 0 ? <div className="text-text-muted text-sm text-center py-8">No errors</div> : errorGroups.map((g, i) => (
            <div key={i} className="bg-bg rounded-[14px] border border-border-subtle px-4 py-3">
              <div className="flex items-center justify-between mb-1">
                <div className="flex items-center gap-2"><span className="text-xs px-2 py-0.5 rounded-pill bg-red-500/20 text-red-400">{String(g.component)}</span><span className="text-sm font-medium text-text-primary">{String(g.event)}</span></div>
                <span className="text-xs font-mono text-red-400">x{String(g.count)}</span>
              </div>
              <div className="text-xs text-text-muted truncate">{String(g.sample_message)}</div>
            </div>
          ))}
        </div>
      ) : (
        <>
          <div className="space-y-1">
            {entries.map((e) => (
              <div key={String(e.id)} onClick={() => loadDetail(String(e.id))} className="bg-bg rounded-[12px] border border-border-subtle px-3 py-2 flex items-center gap-3 text-xs cursor-pointer hover:border-btn-primary/30 transition-colors">
                <span className={`px-2 py-0.5 rounded-pill text-[10px] font-medium ${levelColors[String(e.level)] || "bg-bg-surface text-text-muted"}`}>{String(e.level)}</span>
                <span className="text-text-muted w-16 shrink-0">{String(e.component || "")}</span>
                <span className="text-text-primary truncate flex-1">{String(e.message || e.event || "")}</span>
                <span className="text-text-muted shrink-0">{formatTime(e.timestamp)}</span>
              </div>
            ))}
          </div>
          <div className="flex items-center justify-between text-sm text-text-muted">
            <span>{total} entries</span>
            <div className="flex gap-2">
              <button onClick={() => setSkip(Math.max(0, skip - limit))} disabled={skip === 0} className="px-3 py-1 rounded-pill bg-bg border border-border-subtle disabled:opacity-40">Prev</button>
              <button onClick={() => setSkip(skip + limit)} disabled={skip + limit >= total} className="px-3 py-1 rounded-pill bg-bg border border-border-subtle disabled:opacity-40">Next</button>
            </div>
          </div>
        </>
      )}

      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 animate-fadeIn" onClick={() => setSelected(null)}>
          <div className="bg-bg rounded-[20px] border border-border-subtle p-6 max-w-2xl w-full max-h-[80vh] overflow-y-auto" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-heading font-semibold text-text-primary">Log Detail</h3>
              <button onClick={() => setSelected(null)} className="text-text-muted hover:text-text-primary"><IconClose size={16} /></button>
            </div>
            <pre className="text-xs text-text-primary bg-bg-surface rounded-[14px] p-4 overflow-x-auto whitespace-pre-wrap font-code">{JSON.stringify(selected, null, 2)}</pre>
          </div>
        </div>
      )}
    </div>
  );
}

interface ActivityEvent {
  id: string;
  user_id: string;
  username: string;
  event_type: string;
  details: Record<string, unknown>;
  created_at: string;
}

const EVENT_LABELS: Record<string, { label: string; color: string }> = {
  chat_message: { label: "Chat", color: "bg-btn-primary/20 text-btn-primary" },
  login: { label: "Login", color: "bg-status-success-fill/20 text-status-success-text" },
  logout: { label: "Logout", color: "bg-status-warning-fill/20 text-status-warning-text" },
  signup: { label: "Signup", color: "bg-status-info-fill/20 text-status-info-text" },
  admin_user_update: { label: "Admin", color: "bg-status-danger-fill/20 text-status-danger-text" },
  admin_reset_password: { label: "Admin", color: "bg-status-danger-fill/20 text-status-danger-text" },
  admin_delete_user: { label: "Admin", color: "bg-status-danger-fill/20 text-status-danger-text" },
  admin_set_instinct: { label: "Admin", color: "bg-status-warning-fill/20 text-status-warning-text" },
};

function AnalyticsTab({ timeRange }: { timeRange: string }) {
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [userStats, setUserStats] = useState<{ user_id: string; username: string; messages: number; chats: number; last_active: string }[]>([]);
  const [activities, setActivities] = useState<ActivityEvent[]>([]);
  const [activitiesTotal, setActivitiesTotal] = useState(0);
  const [view, setView] = useState<"overview" | "users" | "activities">("overview");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    const params = timeRange ? `?preset=${timeRange}` : "";
    Promise.all([
      api<Record<string, unknown>>(`/api/admin/analytics${params}`).catch(() => null),
      api<{ users: typeof userStats }>(`/api/admin/analytics/users${params}`).catch(() => ({ users: [] })),
      api<{ events: ActivityEvent[]; total: number }>(`/api/admin/analytics/activities${params}`).catch(() => ({ events: [], total: 0 })),
    ]).then(([overview, users, acts]) => {
      if (overview) setData(overview);
      setUserStats(users?.users || []);
      setActivities(acts?.events || []);
      setActivitiesTotal(acts?.total || 0);
    }).finally(() => setLoading(false));
  }, [timeRange]);

  if (loading) return <div className="text-text-muted text-sm text-center py-12">Loading...</div>;
  if (!data) return <div className="text-text-muted text-sm text-center py-12">No analytics data</div>;

  const chartData = (data.activity_chart || []) as { date: string; events: number; active_users?: number }[];
  const modelUsage = (data.model_usage || []) as { model: string; requests: number; percent: number }[];
  const maxEvents = Math.max(...chartData.map((d) => d.events), 1);

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <StatCard label="Total Chats" value={Number(data.total_chats || 0)} />
        <StatCard label="Total Messages" value={Number(data.total_messages || 0)} />
        <StatCard label="Active Today" value={Number(data.active_today || 0)} />
        <StatCard label="Online Now" value={Number(data.online_now || 0)} />
      </div>

      <div className="flex items-center gap-2">
        <button onClick={() => setView("overview")} className={`px-3 py-1 rounded-pill text-xs font-medium transition-colors ${view === "overview" ? "bg-btn-primary/15 text-btn-primary" : "text-text-muted"}`}>Overview</button>
        <button onClick={() => setView("users")} className={`px-3 py-1 rounded-pill text-xs font-medium transition-colors ${view === "users" ? "bg-btn-primary/15 text-btn-primary" : "text-text-muted"}`}>Users</button>
        <button onClick={() => setView("activities")} className={`px-3 py-1 rounded-pill text-xs font-medium transition-colors ${view === "activities" ? "bg-btn-primary/15 text-btn-primary" : "text-text-muted"}`}>Activities ({activitiesTotal})</button>
      </div>

      {view === "activities" ? (
        <div>
          <h3 className="text-sm font-heading font-semibold text-text-primary mb-3">Recent Activities ({activitiesTotal} total)</h3>
          {activities.length === 0 ? (
            <p className="text-sm text-text-muted text-center py-8">No activity data yet. Activities are recorded when users chat, log in, or perform admin actions.</p>
          ) : (
            <div className="space-y-1.5 max-h-[60vh] overflow-y-auto">
              {activities.map(e => {
                const info = EVENT_LABELS[e.event_type] || { label: e.event_type, color: "bg-bg text-text-muted" };
                return (
                  <div key={e.id} className="bg-bg rounded-[12px] border border-border-subtle px-3 py-2.5 flex items-center gap-3">
                    <span className={`text-[9px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-pill shrink-0 ${info.color}`}>
                      {info.label}
                    </span>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-sm text-text-primary font-medium truncate">{e.username || e.user_id.slice(0, 8)}</span>
                        {e.event_type === "chat_message" && e.details?.model ? (
                          <span className="text-[10px] text-text-muted font-mono">{String(e.details.model)}</span>
                        ) : null}
                        {e.event_type === "chat_message" && e.details?.tokens_per_second ? (
                          <span className="text-[10px] text-text-muted">{Number(e.details.tokens_per_second).toFixed(1)} tok/s</span>
                        ) : null}
                        {e.event_type === "login" && e.details?.ip ? (
                          <span className="text-[10px] text-text-muted">{String(e.details.ip)}</span>
                        ) : null}
                      </div>
                    </div>
                    <span className="text-[10px] text-text-muted shrink-0">{e.created_at ? new Date(e.created_at).toLocaleString() : ""}</span>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      ) : view === "overview" ? (
        <>
          {chartData.length > 0 && (
            <div>
              <h3 className="text-sm font-heading font-semibold text-text-primary mb-3">Activity</h3>
              <div className="bg-bg rounded-[16px] border border-border-subtle p-4">
                <div className="flex items-end gap-1 h-32">
                  {chartData.slice(-30).map((d) => (
                    <div key={d.date} className="flex-1 h-full group relative flex items-end" title={`${d.date}: ${d.events} events${d.active_users ? `, ${d.active_users} users` : ""}`}>
                      <div className="w-full bg-btn-primary group-hover:bg-btn-primary-hover rounded-t-sm transition-all" style={{ height: `${Math.max((d.events / maxEvents) * 100, 6)}%` }} />
                    </div>
                  ))}
                </div>
                <div className="flex justify-between text-[10px] text-text-muted mt-1">
                  <span>{chartData[0]?.date}</span><span>{chartData[chartData.length - 1]?.date}</span>
                </div>
              </div>
            </div>
          )}
          {modelUsage.length > 0 && (
            <div>
              <h3 className="text-sm font-heading font-semibold text-text-primary mb-3">Model Usage</h3>
              <div className="space-y-2">
                {modelUsage.map((m) => (
                  <div key={m.model} className="flex items-center gap-3">
                    <span className="text-sm text-text-primary w-32 truncate">{m.model}</span>
                    <div className="flex-1 bg-bg-surface rounded-pill h-4 overflow-hidden"><div className="h-full bg-btn-primary/60 rounded-pill transition-all" style={{ width: `${m.percent}%` }} /></div>
                    <span className="text-xs text-text-muted w-20 text-right">{m.percent}% ({m.requests})</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      ) : (
        <div>
          <h3 className="text-sm font-heading font-semibold text-text-primary mb-3">User Activity</h3>
          {userStats.length === 0 ? (
            <p className="text-sm text-text-muted text-center py-8">No user activity data</p>
          ) : (
            <div className="space-y-2">
              {userStats.map((u, i) => {
                const maxMsg = userStats[0]?.messages || 1;
                return (
                  <div key={u.user_id} className="bg-bg rounded-[14px] border border-border-subtle px-4 py-3 flex items-center gap-4">
                    <span className="text-xs text-text-muted w-5 text-right font-mono">{i + 1}</span>
                    <div className="w-8 h-8 rounded-pill bg-btn-primary/15 flex items-center justify-center shrink-0">
                      <span className="text-btn-primary text-xs font-bold">{(u.username || "?").charAt(0).toUpperCase()}</span>
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-medium text-text-primary">{u.username || u.user_id.slice(0, 8)}</span>
                        {u.last_active && (
                          <span className="text-[10px] text-text-muted">Last: {new Date(u.last_active).toLocaleDateString()}</span>
                        )}
                      </div>
                      <div className="flex items-center gap-2 mt-1">
                        <div className="flex-1 bg-bg-surface rounded-pill h-2 overflow-hidden">
                          <div className="h-full bg-btn-primary/50 rounded-pill transition-all" style={{ width: `${(u.messages / maxMsg) * 100}%` }} />
                        </div>
                      </div>
                    </div>
                    <div className="text-right shrink-0">
                      <div className="text-sm font-heading font-bold text-text-primary">{u.messages}</div>
                      <div className="text-[10px] text-text-muted">{u.chats} chats</div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function formatDate(val: unknown): string { if (!val) return "\u2014"; try { return new Date(String(val)).toLocaleString(); } catch { return String(val); } }
function formatTime(val: unknown): string { if (!val) return ""; try { return new Date(String(val)).toLocaleTimeString(); } catch { return String(val); } }
