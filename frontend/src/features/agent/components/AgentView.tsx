import { useState, useRef, useEffect } from "react";
import { api, ApiError } from "../../../lib/api";
import { Button } from "../../../components/ui/Button";
import { Input } from "../../../components/ui/Input";
import { WorkspacePanel } from "./WorkspacePanel";
import {
  IconSend,
  IconCheck,
  IconClose,
  IconUndo,
  IconCode,
  IconFile,
  IconTerminal,
} from "../../../components/icons";

interface AgentStep {
  step_type: string;
  content: string;
  tool_name: string;
  tool_args: Record<string, unknown>;
  tool_result: string;
  status: string;
  requires_approval: boolean;
}

interface AgentTask {
  task_id: string;
  status: string;
  prompt: string;
  plan: string;
  steps: AgentStep[];
  files_modified: string[];
}

export function AgentView() {
  const [showWorkspace, setShowWorkspace] = useState(true);
  const [task, setTask] = useState<AgentTask | null>(null);
  const [prompt, setPrompt] = useState("");
  const [loading, setLoading] = useState(false);
  const stepsEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    stepsEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [task?.steps.length]);

  const startTask = async () => {
    if (!prompt.trim()) return;
    setLoading(true);
    try {
      const data = await api<AgentTask>("/api/agent/task", {
        method: "POST",
        body: JSON.stringify({ prompt: prompt.trim() }),
      });
      setTask(data);
      setPrompt("");
      setShowWorkspace(false);
      streamTask(data.task_id);
    } catch (e) {
      alert(e instanceof ApiError ? e.message : "Failed to connect to backend");
      setLoading(false);
    }
  };

  const streamTask = async (taskId: string) => {
    try {
      const eventSource = new EventSource(`/api/agent/task/${taskId}/stream`);

      eventSource.addEventListener("step", (e) => {
        const step: AgentStep = JSON.parse(e.data);
        setTask((prev) => {
          if (!prev) return prev;
          return { ...prev, steps: [...prev.steps, step] };
        });

        if (step.requires_approval) {
          setTask((prev) => {
            if (!prev) return prev;
            return { ...prev, status: "awaiting_approval" };
          });
        }
      });

      eventSource.addEventListener("done", (e) => {
        const data = JSON.parse(e.data);
        setTask((prev) => {
          if (!prev) return prev;
          return { ...prev, status: data.status };
        });
        setLoading(false);
        eventSource.close();
      });

      eventSource.onerror = () => {
        setLoading(false);
        eventSource.close();
      };
    } catch {
      setLoading(false);
    }
  };

  const approveStep = async (stepIndex: number) => {
    if (!task) return;
    try {
      const result = await api<AgentStep>(`/api/agent/task/${task.task_id}/approve`, {
        method: "POST",
        body: JSON.stringify({ step_index: stepIndex }),
      });
      setTask((prev) => {
        if (!prev) return prev;
        const steps = [...prev.steps];
        const original = steps[stepIndex]!;
        steps[stepIndex] = { ...original, status: "approved" };
        return { ...prev, steps: [...steps, result], status: "running" };
      });
      streamTask(task.task_id);
    } catch {
      // silent
    }
  };

  const rejectStep = async (stepIndex: number) => {
    if (!task) return;
    try {
      const result = await api<AgentStep>(`/api/agent/task/${task.task_id}/reject`, {
        method: "POST",
        body: JSON.stringify({ step_index: stepIndex }),
      });
      setTask((prev) => {
        if (!prev) return prev;
        const steps = [...prev.steps];
        const original = steps[stepIndex]!;
        steps[stepIndex] = { ...original, status: "rejected" };
        return { ...prev, steps: [...steps, result], status: "running" };
      });
      streamTask(task.task_id);
    } catch {
      // silent
    }
  };

  const cancelTask = async () => {
    if (!task) return;
    try {
      await api(`/api/agent/task/${task.task_id}/cancel`, { method: "POST" });
      setTask((prev) => prev ? { ...prev, status: "cancelled" } : prev);
      setLoading(false);
    } catch {
      // silent
    }
  };

  const undoTask = async () => {
    if (!task) return;
    try {
      const data = await api<{ ok: boolean; files_restored: string[] }>(`/api/agent/task/${task.task_id}/undo`, {
        method: "POST",
      });
      alert(`Restored ${data.files_restored.length} files`);
    } catch (e) {
      alert(e instanceof ApiError ? e.message : "Failed to undo");
    }
  };

  const getStepIcon = (step: AgentStep) => {
    if (step.tool_name === "run_command") return <IconTerminal size={14} />;
    if (step.tool_name.includes("file")) return <IconFile size={14} />;
    if (step.tool_name) return <IconCode size={14} />;
    return null;
  };

  const getStepColor = (step: AgentStep) => {
    if (step.status === "approved" || step.status === "completed") return "text-green-400";
    if (step.status === "rejected" || step.status === "failed") return "text-red-400";
    if (step.status === "pending" && step.requires_approval) return "text-amber-400";
    return "text-text-muted";
  };

  return (
    <div className="flex flex-col h-full">
      {showWorkspace ? (
        <div className="flex-1 overflow-y-auto">
          <div className="max-w-2xl mx-auto py-8">
            <h2 className="text-lg font-semibold text-text-primary mb-2 px-4 font-heading">
              Code Agent
            </h2>
            <p className="text-sm text-text-muted mb-6 px-4">
              Select a workspace directory, then describe a coding task. The agent will
              explore, plan, edit, and test — with your approval before any changes.
            </p>
            <WorkspacePanel onDirectorySet={() => {}} />
          </div>
        </div>
      ) : (
        <div className="flex-1 overflow-y-auto">
          <div className="max-w-2xl mx-auto py-4 px-4">
            {task && (
              <div className="flex flex-col gap-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className={`text-xs px-2 py-0.5 rounded-pill font-medium ${
                      task.status === "completed" ? "bg-green-500/20 text-green-400" :
                      task.status === "failed" || task.status === "cancelled" ? "bg-red-500/20 text-red-400" :
                      task.status === "awaiting_approval" ? "bg-amber-500/20 text-amber-400" :
                      "bg-btn-primary/20 text-btn-primary"
                    }`}>
                      {task.status.replace("_", " ")}
                    </span>
                    <span className="text-xs text-text-muted">
                      {task.steps.length} steps
                    </span>
                  </div>
                  <div className="flex items-center gap-1">
                    {task.status === "running" && (
                      <Button variant="danger" size="sm" onClick={cancelTask}>
                        Cancel
                      </Button>
                    )}
                    {(task.status === "completed" || task.status === "failed") && task.files_modified.length > 0 && (
                      <Button variant="secondary" size="sm" onClick={undoTask}>
                        <IconUndo size={12} className="mr-1" />
                        Undo All
                      </Button>
                    )}
                    <Button variant="ghost" size="sm" onClick={() => setShowWorkspace(true)}>
                      Workspace
                    </Button>
                  </div>
                </div>

                <div className="bg-bg-surface rounded-[16px] p-3 text-sm text-text-primary">
                  {task.prompt}
                </div>

                {task.files_modified.length > 0 && (
                  <div className="flex flex-wrap gap-1">
                    {task.files_modified.map((f) => (
                      <span key={f} className="text-[11px] bg-bg-surface rounded-pill px-2 py-0.5 text-text-muted">
                        {f}
                      </span>
                    ))}
                  </div>
                )}

                <div className="flex flex-col gap-2">
                  {task.steps.map((step, i) => (
                    <div key={i} className="flex flex-col gap-1">
                      <div className="flex items-start gap-2">
                        <div className={`mt-0.5 ${getStepColor(step)}`}>
                          {getStepIcon(step) || (
                            <div className="w-3.5 h-3.5 rounded-full border border-current" />
                          )}
                        </div>
                        <div className="flex-1 min-w-0">
                          {step.tool_name && (
                            <span className="text-xs font-mono text-btn-primary">
                              {step.tool_name}
                            </span>
                          )}
                          <pre className="text-xs text-text-primary whitespace-pre-wrap break-words mt-0.5 font-mono bg-bg rounded-[12px] p-2 max-h-[200px] overflow-y-auto">
                            {step.content.length > 500 ? step.content.slice(0, 500) + "..." : step.content}
                          </pre>
                          {step.tool_result && (
                            <pre className="text-xs text-text-muted whitespace-pre-wrap break-words mt-1 font-mono bg-bg rounded-[12px] p-2 max-h-[150px] overflow-y-auto">
                              {step.tool_result.length > 400 ? step.tool_result.slice(0, 400) + "..." : step.tool_result}
                            </pre>
                          )}
                        </div>
                      </div>

                      {step.requires_approval && step.status === "pending" && (
                        <div className="flex gap-2 ml-6 mt-1">
                          <Button size="sm" onClick={() => approveStep(i)}>
                            <IconCheck size={12} className="mr-1" />
                            Approve
                          </Button>
                          <Button variant="danger" size="sm" onClick={() => rejectStep(i)}>
                            <IconClose size={12} className="mr-1" />
                            Reject
                          </Button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>

                <div ref={stepsEndRef} />
              </div>
            )}
          </div>
        </div>
      )}

      <div className="border-t border-border p-4">
        <div className="max-w-2xl mx-auto flex gap-2">
          <Input
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder={showWorkspace ? "Set a workspace directory first..." : "Describe a coding task... (use @file(path) to reference files)"}
            disabled={loading || showWorkspace}
            onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && startTask()}
          />
          <Button onClick={startTask} disabled={loading || !prompt.trim() || showWorkspace}>
            <IconSend size={14} />
          </Button>
        </div>
      </div>
    </div>
  );
}
