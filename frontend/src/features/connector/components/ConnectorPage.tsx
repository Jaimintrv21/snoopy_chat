import { useState, useEffect, useCallback } from "react";
import { api } from "../../../lib/api";
import { IconClose, IconRefresh, IconPlus } from "../../../components/icons";

interface ConnectorModel {
  name: string;
  category: string;
  max_instances: number;
  enabled: boolean;
  current_load: number;
}

interface ConnectorPC {
  id: string;
  name: string;
  ip: string;
  port: number;
  status: string;
  enabled: boolean;
  parallel: number;
  max_loaded: number;
  models: ConnectorModel[];
  loaded_models: string[];
  allowed_users: string[];
  draining: boolean;
  is_online: boolean;
  last_heartbeat: string | null;
  latency_ms: number;
  created_at: string | null;
  events: { level: string; message: string; ts: string }[];
  active_slots?: { slot_id: string; pc_name: string; model: string; user_id: string; elapsed: number }[];
}

interface PairingInfo {
  hostname: string;
  ip: string;
  port: number;
  code: string;
  code_expired: boolean;
}

interface TestResult {
  reachable: boolean;
  version: string;
  models: string[];
  latency_ms: number;
  tps: number;
  error: string;
}

export function ConnectorPage({ onClose }: { onClose: () => void }) {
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
      setPcs(pcData.connectors);
      setPairing(pairingData);
      setError("");
    } catch {
      setError("Failed to load connectors — is the backend running?");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { fetchData(); }, [fetchData]);

  useEffect(() => {
    const interval = setInterval(fetchData, 10000);
    return () => clearInterval(interval);
  }, [fetchData]);

  async function handleAdd() {
    if (!addName.trim() || !addIp.trim()) return;
    try {
      await api("/api/connectors", {
        method: "POST",
        body: JSON.stringify({ name: addName, ip: addIp, port: parseInt(addPort) }),
      });
      setShowAdd(false);
      setAddName("");
      setAddIp("");
      setAddPort("11436");
      fetchData();
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "Failed to add";
      setError(msg);
    }
  }

  async function handleAction(pcId: string, action: string) {
    try {
      await api(`/api/connectors/${pcId}/${action}`, { method: "POST" });
      fetchData();
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "Action failed";
      setError(msg);
    }
  }

  async function handleRemove(pcId: string) {
    try {
      await api(`/api/connectors/${pcId}`, { method: "DELETE" });
      if (selectedPc === pcId) setSelectedPc(null);
      fetchData();
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "Remove failed";
      setError(msg);
    }
  }

  async function handleTest(pcId: string) {
    setTestingId(pcId);
    setTestResult(null);
    try {
      const result = await api<TestResult>(`/api/connectors/${pcId}/test`, { method: "POST" });
      setTestResult(result);
      fetchData();
    } catch {
      setTestResult({ reachable: false, version: "", models: [], latency_ms: 0, tps: 0, error: "Test failed" });
    } finally {
      setTestingId("");
    }
  }

  async function handleRegenerateCode() {
    try {
      const data = await api<{ code: string }>("/api/connectors/pairing/regenerate", { method: "POST" });
      setPairing((p) => p ? { ...p, code: data.code, code_expired: false } : p);
    } catch {
      setError("Failed to regenerate code");
    }
  }

  async function handleUpdate(pcId: string, fields: Record<string, unknown>) {
    try {
      await api(`/api/connectors/${pcId}`, {
        method: "PUT",
        body: JSON.stringify(fields),
      });
      fetchData();
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "Update failed";
      setError(msg);
    }
  }

  const selected = pcs.find((p) => p.id === selectedPc);

  return (
    <div className="flex-1 flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-border">
        <h1 className="text-lg font-heading font-semibold text-foreground">PC Connector</h1>
        <button onClick={onClose} className="p-1 rounded-full hover:bg-surface-hover text-muted">
          <IconClose />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {error && (
          <div className="px-4 py-3 rounded-pill bg-status-danger-fill/10 text-status-danger-text text-sm">
            {error}
          </div>
        )}

        {/* Pairing info */}
        {pairing && (
          <div className="bg-bg-surface rounded-[20px] p-5 space-y-3">
            <h2 className="text-sm font-heading font-semibold text-text-primary">Main PC</h2>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-sm">
              <div>
                <span className="text-text-muted text-xs">Hostname</span>
                <p className="text-text-primary font-mono">{pairing.hostname}</p>
              </div>
              <div>
                <span className="text-text-muted text-xs">IP Address</span>
                <p className="text-text-primary font-mono">{pairing.ip}</p>
              </div>
              <div>
                <span className="text-text-muted text-xs">Check-in Port</span>
                <p className="text-text-primary font-mono">{pairing.port}</p>
              </div>
              <div>
                <span className="text-text-muted text-xs">Pairing Code</span>
                <div className="flex items-center gap-2">
                  <p className={`font-mono font-bold ${pairing.code_expired ? "text-status-danger-text" : "text-btn-primary"}`}>
                    {pairing.code}
                  </p>
                  {pairing.code_expired && <span className="text-[10px] text-status-danger-text">(expired)</span>}
                  <button
                    onClick={handleRegenerateCode}
                    className="p-1 rounded-pill hover:bg-bg text-text-muted"
                    title="Regenerate code"
                  >
                    <IconRefresh size={14} />
                  </button>
                </div>
              </div>
            </div>
            <p className="text-[11px] text-text-muted">
              Helper PCs use this code to pair. Traffic between PCs is unencrypted on the home network.
            </p>
          </div>
        )}

        {/* Actions bar */}
        <div className="flex items-center gap-3">
          <button
            onClick={() => setShowAdd(!showAdd)}
            className="flex items-center gap-1.5 px-4 py-2 text-sm font-medium rounded-pill bg-btn-primary text-btn-primary-text hover:bg-btn-primary-hover transition-colors"
          >
            <IconPlus size={14} /> Add PC
          </button>
          <button
            onClick={fetchData}
            className="flex items-center gap-1.5 px-4 py-2 text-sm rounded-pill bg-bg-surface text-text-muted hover:text-text-primary transition-colors"
          >
            <IconRefresh size={14} /> Refresh
          </button>
        </div>

        {/* Add PC form */}
        {showAdd && (
          <div className="bg-bg-surface rounded-[20px] p-5 space-y-3">
            <h3 className="text-sm font-heading font-semibold text-text-primary">Add Helper PC</h3>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <input
                value={addName}
                onChange={(e) => setAddName(e.target.value)}
                placeholder="Name (e.g. Office PC)"
                className="px-4 py-2.5 rounded-pill bg-bg border border-border-subtle text-sm text-text-primary placeholder:text-text-muted focus:border-btn-primary focus:outline-none"
              />
              <input
                value={addIp}
                onChange={(e) => setAddIp(e.target.value)}
                placeholder="Private IP (e.g. 192.168.1.100)"
                className="px-4 py-2.5 rounded-pill bg-bg border border-border-subtle text-sm text-text-primary placeholder:text-text-muted focus:border-btn-primary focus:outline-none"
              />
              <input
                value={addPort}
                onChange={(e) => setAddPort(e.target.value)}
                placeholder="Port (default 11436)"
                className="px-4 py-2.5 rounded-pill bg-bg border border-border-subtle text-sm text-text-primary placeholder:text-text-muted focus:border-btn-primary focus:outline-none"
              />
            </div>
            <div className="flex gap-2">
              <button
                onClick={handleAdd}
                className="px-4 py-2 text-sm rounded-pill bg-btn-primary text-btn-primary-text hover:bg-btn-primary-hover transition-colors"
              >
                Add
              </button>
              <button
                onClick={() => setShowAdd(false)}
                className="px-4 py-2 text-sm rounded-pill bg-bg text-text-muted hover:text-text-primary transition-colors"
              >
                Cancel
              </button>
            </div>
          </div>
        )}

        {loading && <p className="text-sm text-text-muted text-center py-8">Loading connectors...</p>}

        {/* PC List */}
        {!loading && (
          <div className="space-y-3">
            {pcs.length === 0 ? (
              <p className="text-sm text-text-muted text-center py-8">No helper PCs connected. Use the pairing code above or add one manually.</p>
            ) : (
              pcs.map((pc) => (
                <PCCard
                  key={pc.id}
                  pc={pc}
                  selected={selectedPc === pc.id}
                  onSelect={() => setSelectedPc(selectedPc === pc.id ? null : pc.id)}
                  onAction={(action) => handleAction(pc.id, action)}
                  onRemove={() => handleRemove(pc.id)}
                  onTest={() => handleTest(pc.id)}
                  testing={testingId === pc.id}
                  testResult={testingId === "" && testResult && selectedPc === pc.id ? testResult : null}
                  onUpdate={(fields) => handleUpdate(pc.id, fields)}
                />
              ))
            )}
          </div>
        )}

        {/* Selected PC detail */}
        {selected && (
          <PCDetail pc={selected} />
        )}
      </div>
    </div>
  );
}

function StatusBadge({ status, online, draining }: { status: string; online: boolean; draining: boolean }) {
  if (draining) {
    return <span className="px-2.5 py-0.5 text-[11px] font-medium rounded-pill bg-amber-500/15 text-amber-400">Draining</span>;
  }
  if (status === "approved" && online) {
    return <span className="px-2.5 py-0.5 text-[11px] font-medium rounded-pill bg-emerald-500/15 text-emerald-400">Online</span>;
  }
  if (status === "approved" && !online) {
    return <span className="px-2.5 py-0.5 text-[11px] font-medium rounded-pill bg-status-danger-fill/15 text-status-danger-text">Offline</span>;
  }
  if (status === "pending") {
    return <span className="px-2.5 py-0.5 text-[11px] font-medium rounded-pill bg-blue-500/15 text-blue-400">Pending</span>;
  }
  if (status === "rejected") {
    return <span className="px-2.5 py-0.5 text-[11px] font-medium rounded-pill bg-status-danger-fill/15 text-status-danger-text">Rejected</span>;
  }
  if (status === "disabled") {
    return <span className="px-2.5 py-0.5 text-[11px] font-medium rounded-pill bg-zinc-500/15 text-zinc-400">Disabled</span>;
  }
  return <span className="px-2.5 py-0.5 text-[11px] font-medium rounded-pill bg-zinc-500/15 text-zinc-400">{status}</span>;
}

function PCCard({
  pc, selected, onSelect, onAction, onRemove, onTest, testing, testResult, onUpdate,
}: {
  pc: ConnectorPC;
  selected: boolean;
  onSelect: () => void;
  onAction: (action: string) => void;
  onRemove: () => void;
  onTest: () => void;
  testing: boolean;
  testResult: TestResult | null;
  onUpdate: (fields: Record<string, unknown>) => void;
}) {
  const [editingParallel, setEditingParallel] = useState(false);
  const [parallelVal, setParallelVal] = useState(String(pc.parallel));

  return (
    <div className={`bg-bg-surface rounded-[20px] p-5 space-y-3 cursor-pointer transition-colors ${selected ? "ring-1 ring-btn-primary" : ""}`}>
      {/* Top row */}
      <div className="flex items-center justify-between" onClick={onSelect}>
        <div className="flex items-center gap-3">
          <div className={`w-2.5 h-2.5 rounded-pill ${pc.is_online ? "bg-emerald-400" : "bg-zinc-500"}`} />
          <h3 className="text-sm font-heading font-semibold text-text-primary">{pc.name}</h3>
          <span className="text-xs font-mono text-text-muted">{pc.ip}:{pc.port}</span>
          <StatusBadge status={pc.status} online={pc.is_online} draining={pc.draining} />
        </div>
        {pc.latency_ms > 0 && (
          <span className="text-xs text-text-muted">{pc.latency_ms}ms</span>
        )}
      </div>

      {/* Models */}
      {pc.models.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {pc.models.map((m) => (
            <span
              key={m.name}
              className={`px-2.5 py-0.5 text-[11px] rounded-pill ${
                m.enabled
                  ? m.category === "coding" ? "bg-blue-500/15 text-blue-400" : "bg-btn-primary/15 text-btn-primary"
                  : "bg-zinc-500/15 text-zinc-500 line-through"
              }`}
            >
              {m.name} {m.category === "coding" ? "(code)" : ""}{pc.loaded_models.includes(m.name) ? " •" : ""}
            </span>
          ))}
        </div>
      )}

      {/* Active slots */}
      {pc.active_slots && pc.active_slots.length > 0 && (
        <div className="text-xs text-text-muted">
          {pc.active_slots.length} active: {pc.active_slots.map((s) => `${s.model} (${s.elapsed}s)`).join(", ")}
        </div>
      )}

      {/* Actions */}
      <div className="flex flex-wrap items-center gap-2 pt-1">
        {pc.status === "pending" && (
          <>
            <ActionBtn label="Approve" onClick={() => onAction("approve")} primary />
            <ActionBtn label="Reject" onClick={() => onAction("reject")} danger />
          </>
        )}
        {pc.status === "approved" && !pc.draining && (
          <>
            <ActionBtn label="Test" onClick={onTest} loading={testing} />
            <ActionBtn label="Drain" onClick={() => onAction("drain")} />
            <ActionBtn label="Disable" onClick={() => onAction("disable")} />
          </>
        )}
        {pc.draining && (
          <ActionBtn label="Resume" onClick={() => onAction("undrain")} primary />
        )}
        {pc.status === "disabled" && (
          <ActionBtn label="Enable" onClick={() => onAction("enable")} primary />
        )}
        {pc.status === "rejected" && (
          <ActionBtn label="Approve" onClick={() => onAction("approve")} primary />
        )}
        <ActionBtn label="Revoke Token" onClick={() => onAction("revoke")} />
        <ActionBtn label="Remove" onClick={onRemove} danger />

        {/* Parallel setting */}
        <div className="flex items-center gap-1.5 ml-auto">
          <span className="text-[11px] text-text-muted">Parallel:</span>
          {editingParallel ? (
            <input
              value={parallelVal}
              onChange={(e) => setParallelVal(e.target.value)}
              onBlur={() => {
                const v = Math.max(1, Math.min(8, parseInt(parallelVal) || 1));
                onUpdate({ parallel: v });
                setEditingParallel(false);
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  const v = Math.max(1, Math.min(8, parseInt(parallelVal) || 1));
                  onUpdate({ parallel: v });
                  setEditingParallel(false);
                }
              }}
              className="w-12 px-2 py-0.5 text-xs rounded-pill bg-bg border border-border-subtle text-text-primary focus:outline-none focus:border-btn-primary text-center"
              autoFocus
            />
          ) : (
            <button
              onClick={() => { setParallelVal(String(pc.parallel)); setEditingParallel(true); }}
              className="px-2 py-0.5 text-xs rounded-pill bg-bg text-text-primary hover:bg-bg-surface transition-colors"
            >
              {pc.parallel}
            </button>
          )}
        </div>
      </div>

      {/* Test result */}
      {testResult && (
        <div className="bg-bg rounded-[16px] p-4 text-xs space-y-1">
          <div className="flex items-center gap-2">
            <span className={testResult.reachable ? "text-emerald-400" : "text-status-danger-text"}>
              {testResult.reachable ? "Reachable" : "Unreachable"}
            </span>
            {testResult.version && <span className="text-text-muted">v{testResult.version}</span>}
            {testResult.latency_ms > 0 && <span className="text-text-muted">{testResult.latency_ms}ms</span>}
            {testResult.tps > 0 && <span className="text-btn-primary">{testResult.tps} tok/s</span>}
          </div>
          {testResult.models.length > 0 && (
            <p className="text-text-muted">Models: {testResult.models.join(", ")}</p>
          )}
          {testResult.error && (
            <p className="text-status-danger-text">{testResult.error}</p>
          )}
        </div>
      )}
    </div>
  );
}

function PCDetail({ pc }: { pc: ConnectorPC }) {
  return (
    <div className="bg-bg-surface rounded-[20px] p-5 space-y-4">
      <h3 className="text-sm font-heading font-semibold text-text-primary">{pc.name} — Details</h3>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
        <div>
          <span className="text-text-muted">Status</span>
          <p className="text-text-primary">{pc.status}</p>
        </div>
        <div>
          <span className="text-text-muted">Max Loaded</span>
          <p className="text-text-primary">{pc.max_loaded}</p>
        </div>
        <div>
          <span className="text-text-muted">Parallel</span>
          <p className="text-text-primary">{pc.parallel}</p>
        </div>
        <div>
          <span className="text-text-muted">Last Heartbeat</span>
          <p className="text-text-primary">{pc.last_heartbeat ? new Date(pc.last_heartbeat).toLocaleTimeString() : "Never"}</p>
        </div>
      </div>

      {/* Allowed users */}
      {pc.allowed_users.length > 0 && (
        <div>
          <span className="text-xs text-text-muted">Allowed Users</span>
          <div className="flex flex-wrap gap-1 mt-1">
            {pc.allowed_users.map((u) => (
              <span key={u} className="px-2 py-0.5 text-[11px] rounded-pill bg-btn-primary/10 text-btn-primary">{u}</span>
            ))}
          </div>
        </div>
      )}

      {/* Events */}
      {pc.events.length > 0 && (
        <div>
          <h4 className="text-xs font-medium text-text-muted mb-2">Recent Events</h4>
          <div className="max-h-40 overflow-y-auto space-y-1 scrollbar-thin">
            {pc.events.slice(-20).reverse().map((ev, i) => (
              <div key={i} className="flex items-start gap-2 text-[11px]">
                <span className={`shrink-0 px-1.5 py-0.5 rounded-pill ${
                  ev.level === "error" ? "bg-status-danger-fill/15 text-status-danger-text"
                  : ev.level === "warning" ? "bg-amber-500/15 text-amber-400"
                  : "bg-zinc-500/15 text-zinc-400"
                }`}>
                  {ev.level}
                </span>
                <span className="text-text-muted">{ev.ts ? new Date(ev.ts).toLocaleTimeString() : ""}</span>
                <span className="text-text-primary break-all">{ev.message}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function ActionBtn({
  label, onClick, primary, danger, loading,
}: {
  label: string;
  onClick: () => void;
  primary?: boolean;
  danger?: boolean;
  loading?: boolean;
}) {
  return (
    <button
      onClick={(e) => { e.stopPropagation(); onClick(); }}
      disabled={loading}
      className={`px-3 py-1.5 text-[11px] font-medium rounded-pill transition-colors ${
        primary
          ? "bg-btn-primary text-btn-primary-text hover:bg-btn-primary-hover"
          : danger
            ? "bg-status-danger-fill/10 text-status-danger-text hover:bg-status-danger-fill/20"
            : "bg-bg text-text-muted hover:text-text-primary hover:bg-bg-surface"
      } ${loading ? "opacity-50 cursor-wait" : ""}`}
    >
      {loading ? "Testing..." : label}
    </button>
  );
}
