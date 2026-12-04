import React, { useState, useEffect } from "react";
import { api } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import {
  PlayIcon,
  CheckCircleIcon,
  AlertCircleIcon,
  CpuIcon,
  ShieldIcon,
  RefreshCwIcon,
  CopyIcon,
  CheckIcon,
  WorkflowIcon,
} from "../components/Icons";

export function RunTaskView({ systemStatus, liveEvents = [], onNavigateToWorkflow, onRefresh }) {
  const [prompt, setPrompt] = useState("");
  const [priority, setPriority] = useState("MEDIUM");
  const [maxRetries, setMaxRetries] = useState(2);
  const [enableConsensus, setEnableConsensus] = useState(true);

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState(null);
  const [activeWorkflow, setActiveWorkflow] = useState(null);
  const [selectedStepId, setSelectedStepId] = useState(null);
  const [copied, setCopied] = useState(false);
  const [executionLogs, setExecutionLogs] = useState([]);

  const isGroqReady = systemStatus?.provider_configured ?? false;
  const groqModel = systemStatus?.llm_model || "qwen/qwen3.8-27b";

  // Ingest live SSE telemetry matching active workflow
  useEffect(() => {
    if (!activeWorkflow || liveEvents.length === 0) return;
    const latest = liveEvents[0];
    if (latest && (!latest.workflow_id || latest.workflow_id === activeWorkflow.id)) {
      setExecutionLogs((prev) => {
        if (prev.some((e) => e.event_id === latest.event_id)) return prev;
        return [latest, ...prev.slice(0, 49)];
      });
    }
  }, [liveEvents, activeWorkflow]);

  const handleStartWorkflow = async (e) => {
    if (e) e.preventDefault();
    if (!prompt.trim()) return;

    if (!isGroqReady) {
      setSubmitError(
        "Groq API key is not configured in backend/.env. Real LLM agent execution requires a valid Groq API key."
      );
      return;
    }

    setIsSubmitting(true);
    setSubmitError(null);
    setExecutionLogs([]);
    setSelectedStepId(null);

    const initialLog = {
      event_id: "init-" + Date.now(),
      timestamp: new Date().toISOString(),
      event_type: "task.submitted",
      payload: { message: "Task submitted to TrustDyn Orchestration Engine" },
    };
    setExecutionLogs([initialLog]);

    try {
      const response = await api.launchWorkflow({
        description: prompt.trim(),
        priority: priority,
        run_mode: "live",
        max_retries: Number(maxRetries),
        enable_consensus_on_critical: enableConsensus,
      });

      setActiveWorkflow(response);
      if (response.steps && response.steps.length > 0) {
        // Select the last completed step or the first step
        const completed = response.steps.filter((s) => s.status === "COMPLETED");
        setSelectedStepId(completed.length > 0 ? completed[completed.length - 1].id : response.steps[0].id);
      }
      if (onRefresh) onRefresh();
    } catch (err) {
      setSubmitError(err.message || "Failed to execute workflow. Check backend connectivity.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleCopyOutput = (text) => {
    if (!text) return;
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const finalResultData = activeWorkflow?.context?.final_result;
  const steps = activeWorkflow?.steps || [];
  const selectedStep = steps.find((s) => s.id === selectedStepId) || steps[steps.length - 1] || null;

  // Group steps by topological batch number
  const batches = {};
  steps.forEach((step) => {
    const b = step.batch_number || 1;
    if (!batches[b]) batches[b] = [];
    batches[b].push(step);
  });
  const sortedBatchNumbers = Object.keys(batches).map(Number).sort((a, b) => a - b);

  // Lifecycle stage derivation
  const getLifecycleState = (stageIndex) => {
    if (!activeWorkflow && !isSubmitting) return "pending";
    if (isSubmitting) {
      if (stageIndex <= 6) return "running";
      return "pending";
    }
    if (activeWorkflow?.status === "COMPLETED") return "completed";
    if (activeWorkflow?.status === "FAILED") {
      return stageIndex >= 7 ? "failed" : "completed";
    }
    return "running";
  };

  const lifecycleStages = [
    "Task Analysis",
    "DAG Decomposition",
    "Agent Selection",
    "Security Validation",
    "Groq LLM Execution",
    "Output Verification",
    "Deliverable Synthesis",
  ];

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      {/* 1. Task Submission Form Card */}
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title" style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <PlayIcon size={20} color="var(--accent-cyan)" />
              <span>Run an Autonomous Multi-Agent Workflow</span>
            </h2>
            <p className="card-subtitle">
              Enter any natural language task. TrustDyn analyzes requirements, generates an acyclic subtask graph, selects verified agents, and executes real Groq LLM inferences.
            </p>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <span
              style={{
                fontSize: "0.75rem",
                padding: "0.3rem 0.65rem",
                borderRadius: "0.375rem",
                background: isGroqReady ? "rgba(16, 185, 129, 0.15)" : "rgba(245, 158, 11, 0.15)",
                color: isGroqReady ? "var(--accent-emerald)" : "var(--accent-amber)",
                border: isGroqReady ? "1px solid rgba(16, 185, 129, 0.3)" : "1px solid rgba(245, 158, 11, 0.3)",
                display: "flex",
                alignItems: "center",
                gap: "0.4rem",
                fontWeight: 600,
              }}
            >
              <CpuIcon size={13} />
              <span>Engine: Groq ({groqModel.split("/").pop()})</span>
            </span>
          </div>
        </div>

        {/* Task Input Textarea */}
        <form onSubmit={handleStartWorkflow}>
          <div style={{ marginBottom: "1rem" }}>
            <label style={{ display: "block", fontSize: "0.8125rem", fontWeight: 600, marginBottom: "0.4rem" }}>
              Task Specification & Prompt:
            </label>
            <textarea
              className="form-input"
              rows={4}
              placeholder="e.g. Research the impact of artificial intelligence on healthcare, identify five major applications, compare their benefits and risks, and prepare a structured report..."
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              disabled={isSubmitting}
              style={{
                width: "100%",
                resize: "vertical",
                minHeight: "95px",
                lineHeight: "1.5",
                fontSize: "0.875rem",
              }}
              required
            />
          </div>

          {/* Workflow Configuration Row */}
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
              gap: "1rem",
              alignItems: "center",
              marginBottom: "1.25rem",
              background: "rgba(15, 23, 42, 0.4)",
              padding: "0.75rem 1rem",
              borderRadius: "0.5rem",
              border: "1px solid var(--border)",
            }}
          >
            <div>
              <label style={{ display: "block", fontSize: "0.72rem", color: "var(--text-muted)", marginBottom: "0.25rem" }}>
                EXECUTION MODE
              </label>
              <div style={{ fontSize: "0.8125rem", fontWeight: 600, color: "var(--accent-cyan)", display: "flex", alignItems: "center", gap: "0.35rem" }}>
                <CpuIcon size={14} />
                <span>Live Groq Cloud</span>
              </div>
            </div>

            <div>
              <label style={{ display: "block", fontSize: "0.72rem", color: "var(--text-muted)", marginBottom: "0.25rem" }}>
                TASK PRIORITY
              </label>
              <select
                className="form-select"
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                disabled={isSubmitting}
                style={{ width: "100%", padding: "0.3rem 0.5rem", fontSize: "0.8125rem" }}
              >
                <option value="LOW">LOW</option>
                <option value="MEDIUM">MEDIUM</option>
                <option value="HIGH">HIGH</option>
                <option value="URGENT">URGENT</option>
              </select>
            </div>

            <div>
              <label style={{ display: "block", fontSize: "0.72rem", color: "var(--text-muted)", marginBottom: "0.25rem" }}>
                MAX AGENT RETRIES
              </label>
              <select
                className="form-select"
                value={maxRetries}
                onChange={(e) => setMaxRetries(Number(e.target.value))}
                disabled={isSubmitting}
                style={{ width: "100%", padding: "0.3rem 0.5rem", fontSize: "0.8125rem" }}
              >
                <option value="1">1 Attempt (Strict)</option>
                <option value="2">2 Retries (Balanced)</option>
                <option value="3">3 Retries (Resilient)</option>
              </select>
            </div>

            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", paddingTop: "0.9rem" }}>
              <label style={{ display: "flex", alignItems: "center", gap: "0.4rem", fontSize: "0.8125rem", cursor: "pointer" }}>
                <input
                  type="checkbox"
                  checked={enableConsensus}
                  onChange={(e) => setEnableConsensus(e.target.checked)}
                  disabled={isSubmitting}
                />
                <span>Multi-Agent Consensus</span>
              </label>
            </div>
          </div>

          {/* Warning if Groq is unconfigured */}
          {!isGroqReady && (
            <div className="alert alert-warning" style={{ marginBottom: "1rem" }}>
              <AlertCircleIcon size={18} color="var(--accent-amber)" />
              <div>
                <strong>Groq Provider Unconfigured:</strong> Please configure <code>GROQ_API_KEY</code> in <code>backend/.env</code> to run live LLM agents.
              </div>
            </div>
          )}

          {/* Error Banner */}
          {submitError && (
            <div className="alert alert-error" style={{ marginBottom: "1rem" }}>
              <AlertCircleIcon size={18} color="var(--accent-rose)" />
              <div>
                <strong>Execution Error:</strong> {submitError}
              </div>
            </div>
          )}

          {/* Action Row */}
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <div style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
              Agents are selected dynamically based on matching capabilities and Bayesian trust scores.
            </div>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={isSubmitting || !prompt.trim() || !isGroqReady}
              style={{ minWidth: "160px", padding: "0.6rem 1.25rem", fontSize: "0.875rem" }}
            >
              {isSubmitting ? (
                <>
                  <RefreshCwIcon size={14} className="spin-icon" />
                  <span>Orchestrating Agents...</span>
                </>
              ) : (
                <>
                  <PlayIcon size={14} />
                  <span>Start Workflow</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>

      {/* 2. Real-Time Workflow Lifecycle Stepper */}
      {(isSubmitting || activeWorkflow) && (
        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title" style={{ fontSize: "0.95rem" }}>
                Workflow Execution Pipeline
              </h3>
              <p className="card-subtitle">
                {activeWorkflow ? `Workflow ID: ${activeWorkflow.id} | Status: ${activeWorkflow.status}` : "Executing pipeline steps..."}
              </p>
            </div>
            {activeWorkflow && (
              <div>
                <StatusBadge status={activeWorkflow.status} />
              </div>
            )}
          </div>

          {/* Visual Step Ribbon */}
          <div style={{ display: "flex", gap: "0.5rem", overflowX: "auto", paddingBottom: "0.5rem" }}>
            {lifecycleStages.map((stage, idx) => {
              const state = getLifecycleState(idx);
              let bg = "rgba(15, 23, 42, 0.4)";
              let borderColor = "var(--border)";
              let textColor = "var(--text-muted)";

              if (state === "completed") {
                bg = "rgba(16, 185, 129, 0.1)";
                borderColor = "rgba(16, 185, 129, 0.4)";
                textColor = "var(--accent-emerald)";
              } else if (state === "running") {
                bg = "rgba(6, 182, 212, 0.15)";
                borderColor = "var(--accent-cyan)";
                textColor = "var(--accent-cyan)";
              } else if (state === "failed") {
                bg = "rgba(244, 63, 94, 0.15)";
                borderColor = "var(--accent-rose)";
                textColor = "var(--accent-rose)";
              }

              return (
                <div
                  key={stage}
                  style={{
                    flex: "1 1 0",
                    minWidth: "125px",
                    background: bg,
                    border: `1px solid ${borderColor}`,
                    borderRadius: "0.375rem",
                    padding: "0.5rem 0.65rem",
                    textAlign: "center",
                  }}
                >
                  <div style={{ fontSize: "0.6875rem", color: "var(--text-muted)", fontWeight: 600 }}>
                    STEP {idx + 1}
                  </div>
                  <div style={{ fontSize: "0.75rem", fontWeight: 600, color: textColor, marginTop: "0.2rem", whiteSpace: "nowrap" }}>
                    {stage}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* 3. Dedicated Final Output Section (Highest Priority Deliverable) */}
      {activeWorkflow && (
        <div
          className="card"
          style={{
            border: activeWorkflow.status === "COMPLETED" ? "1px solid var(--accent-emerald)" : "1px solid var(--border)",
            background: activeWorkflow.status === "COMPLETED" ? "rgba(16, 185, 129, 0.03)" : "var(--bg-card)",
          }}
        >
          <div className="card-header">
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.25rem" }}>
                <span className={`badge ${activeWorkflow.status === "COMPLETED" ? "badge-success" : "badge-neutral"}`}>
                  {activeWorkflow.status === "COMPLETED" ? "Verified Output" : activeWorkflow.status}
                </span>
                {finalResultData?.is_verified && (
                  <span className="badge badge-info" style={{ display: "flex", alignItems: "center", gap: "0.3rem" }}>
                    <ShieldIcon size={11} />
                    <span>Verified by Critic Agent</span>
                  </span>
                )}
              </div>
              <h2 className="card-title">
                {finalResultData?.task_title || "Workflow Final Result"}
              </h2>
            </div>

            <div style={{ display: "flex", gap: "0.5rem" }}>
              {finalResultData?.final_output && (
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => handleCopyOutput(finalResultData.final_output)}
                >
                  {copied ? <CheckIcon size={13} color="var(--accent-emerald)" /> : <CopyIcon size={13} />}
                  <span>{copied ? "Copied!" : "Copy Output"}</span>
                </button>
              )}
              {onNavigateToWorkflow && (
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => onNavigateToWorkflow(activeWorkflow.id)}
                >
                  <WorkflowIcon size={13} />
                  <span>Inspect in Monitor</span>
                </button>
              )}
            </div>
          </div>

          {/* Final Output Content */}
          <div style={{ marginTop: "0.5rem" }}>
            {finalResultData?.final_output ? (
              <div
                style={{
                  background: "rgba(10, 15, 29, 0.75)",
                  border: "1px solid rgba(255, 255, 255, 0.08)",
                  borderRadius: "0.5rem",
                  padding: "1.25rem",
                  fontSize: "0.875rem",
                  lineHeight: "1.65",
                  whiteSpace: "pre-wrap",
                  fontFamily: "var(--font-sans)",
                  color: "var(--text-primary)",
                  maxHeight: "500px",
                  overflowY: "auto",
                }}
              >
                {finalResultData.final_output}
              </div>
            ) : (
              <div className="empty-state">
                {activeWorkflow.status === "FAILED" ? (
                  <p style={{ color: "var(--accent-rose)" }}>
                    {activeWorkflow.failure_reason || "Workflow failed before producing deliverables."}
                  </p>
                ) : (
                  <p>Awaiting final deliverable synthesis...</p>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* 4. Topological DAG Execution Graph & Subtask Inspector */}
      {steps.length > 0 && (
        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">Topological Execution Graph & Subtasks</h3>
              <p className="card-subtitle">
                Select any subtask node below to inspect agent assignments, execution latency, and individual agent deliverables.
              </p>
            </div>
            <div style={{ fontSize: "0.75rem", color: "var(--text-secondary)" }}>
              {steps.filter((s) => s.status === "COMPLETED").length} / {steps.length} Steps Completed
            </div>
          </div>

          {/* Batch Rows (DAG Layers) */}
          <div style={{ display: "grid", gap: "1rem" }}>
            {sortedBatchNumbers.map((batchNum) => {
              const batchSteps = batches[batchNum] || [];
              return (
                <div
                  key={batchNum}
                  style={{
                    background: "rgba(15, 23, 42, 0.35)",
                    border: "1px solid var(--border)",
                    borderRadius: "0.5rem",
                    padding: "0.75rem 1rem",
                  }}
                >
                  <div
                    style={{
                      fontSize: "0.7rem",
                      fontWeight: 700,
                      color: "var(--accent-cyan)",
                      textTransform: "uppercase",
                      letterSpacing: "0.05em",
                      marginBottom: "0.5rem",
                    }}
                  >
                    Batch Level {batchNum} ({batchSteps.length} {batchSteps.length === 1 ? "Step" : "Parallel Steps"})
                  </div>

                  <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: "0.75rem" }}>
                    {batchSteps.map((step) => {
                      const isSelected = selectedStepId === step.id;
                      return (
                        <div
                          key={step.id}
                          onClick={() => setSelectedStepId(step.id)}
                          style={{
                            background: isSelected ? "rgba(6, 182, 212, 0.1)" : "rgba(30, 41, 59, 0.6)",
                            border: isSelected ? "1px solid var(--accent-cyan)" : "1px solid rgba(255, 255, 255, 0.08)",
                            borderRadius: "0.375rem",
                            padding: "0.75rem",
                            cursor: "pointer",
                            transition: "all 0.15s ease",
                          }}
                        >
                          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.35rem" }}>
                            <span style={{ fontWeight: 700, fontSize: "0.8125rem", color: isSelected ? "var(--accent-cyan)" : "var(--text-primary)" }}>
                              {step.subtask_alias || "Step"}
                            </span>
                            <StatusBadge status={step.status} />
                          </div>

                          <div style={{ fontSize: "0.75rem", color: "var(--text-secondary)", marginBottom: "0.4rem", lineHeight: 1.3 }}>
                            {step.input_context?.title || step.subtask_id?.slice(0, 8) || "Subtask"}
                          </div>

                          <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.7rem", color: "var(--text-muted)" }}>
                            <span>Agent: {step.selected_agent_id ? `${step.selected_agent_id.slice(0, 8)}...` : "Dynamic"}</span>
                            {step.completed_at && step.started_at && (
                              <span className="font-mono">
                                {Math.round((new Date(step.completed_at) - new Date(step.started_at)) / 1000)}s
                              </span>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </div>

          {/* Subtask Inspector Drawer */}
          {selectedStep && (
            <div
              style={{
                marginTop: "1.25rem",
                background: "rgba(10, 15, 29, 0.6)",
                border: "1px solid var(--border)",
                borderRadius: "0.5rem",
                padding: "1rem",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.5rem" }}>
                <h4 style={{ fontSize: "0.875rem", fontWeight: 600 }}>
                  Subtask Details: {selectedStep.subtask_alias || selectedStep.id.slice(0, 8)}
                </h4>
                <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
                  <span className="font-mono" style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>
                    ID: {selectedStep.subtask_id}
                  </span>
                  <StatusBadge status={selectedStep.status} />
                </div>
              </div>

              {selectedStep.error && (
                <div className="alert alert-error" style={{ marginBottom: "0.75rem", fontSize: "0.8125rem" }}>
                  <strong>Error:</strong> {selectedStep.error}
                </div>
              )}

              <div style={{ marginTop: "0.5rem" }}>
                <div style={{ fontSize: "0.72rem", color: "var(--text-muted)", textTransform: "uppercase", marginBottom: "0.25rem" }}>
                  Agent Output Context:
                </div>
                <div
                  style={{
                    background: "rgba(15, 23, 42, 0.8)",
                    border: "1px solid var(--border)",
                    borderRadius: "0.375rem",
                    padding: "0.75rem",
                    fontFamily: "var(--font-mono)",
                    fontSize: "0.75rem",
                    maxHeight: "220px",
                    overflowY: "auto",
                    whiteSpace: "pre-wrap",
                  }}
                >
                  {typeof selectedStep.output_context === "object"
                    ? JSON.stringify(selectedStep.output_context, null, 2)
                    : selectedStep.output_context || "No output context recorded."}
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* 5. Chronological Execution Timeline Logs */}
      {executionLogs.length > 0 && (
        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title" style={{ fontSize: "0.95rem" }}>
                Chronological Execution Log
              </h3>
              <p className="card-subtitle">
                Live stream of real orchestration events, agent selection, security checks, and subtask transitions.
              </p>
            </div>
            <span className="badge badge-neutral font-mono">{executionLogs.length} events</span>
          </div>

          <div
            style={{
              maxHeight: "240px",
              overflowY: "auto",
              fontFamily: "var(--font-mono)",
              fontSize: "0.75rem",
              background: "rgba(10, 15, 29, 0.7)",
              borderRadius: "0.375rem",
              padding: "0.75rem",
              border: "1px solid var(--border)",
            }}
          >
            {executionLogs.map((log, idx) => (
              <div
                key={log.event_id || idx}
                style={{
                  display: "flex",
                  gap: "0.75rem",
                  padding: "0.3rem 0",
                  borderBottom: "1px solid rgba(255, 255, 255, 0.04)",
                }}
              >
                <span style={{ color: "var(--text-muted)", flexShrink: 0 }}>
                  {log.timestamp ? log.timestamp.slice(11, 19) : "--:--:--"}
                </span>
                <span style={{ color: "var(--accent-cyan)", fontWeight: 600, flexShrink: 0 }}>
                  [{log.event_type}]
                </span>
                <span style={{ color: "var(--text-secondary)", wordBreak: "break-all" }}>
                  {log.payload?.message ||
                    (log.payload?.status ? `Status: ${log.payload.status}` : JSON.stringify(log.payload || {}))}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default RunTaskView;

