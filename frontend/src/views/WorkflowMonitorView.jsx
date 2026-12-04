import React, { useState } from "react";
import { StatusBadge } from "../components/StatusBadge";
import {
  WorkflowIcon,
  RadioIcon,
  CloseIcon,
  CopyIcon,
  CheckIcon,
  ShieldIcon,
  AlertCircleIcon,
} from "../components/Icons";

export function WorkflowMonitorView({
  workflows = [],
  loading = false,
  liveEvents = [],
  streamStatus = "connected",
}) {
  const [selectedWorkflow, setSelectedWorkflow] = useState(null);
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [copied, setCopied] = useState(false);
  const [activeModalTab, setActiveModalTab] = useState("deliverables"); // "deliverables" | "steps"

  const filteredWorkflows = workflows.filter((w) => {
    if (statusFilter === "ALL") return true;
    return w.status === statusFilter;
  });

  const handleCopy = (text) => {
    if (!text) return;
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const finalResult = selectedWorkflow?.context?.final_result;

  return (
    <div>
      {/* Live SSE Stream Event Ticker */}
      {liveEvents.length > 0 && (
        <div
          style={{
            marginBottom: "1rem",
            background: "rgba(15, 23, 42, 0.8)",
            border: "1px solid var(--border)",
            borderRadius: "0.5rem",
            padding: "0.75rem 1rem",
          }}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              marginBottom: "0.5rem",
            }}
          >
            <span
              style={{
                fontSize: "0.75rem",
                fontWeight: 700,
                textTransform: "uppercase",
                letterSpacing: "0.05em",
                color: "var(--accent-cyan)",
                display: "flex",
                alignItems: "center",
                gap: "0.4rem",
              }}
            >
              <RadioIcon size={13} color="var(--accent-cyan)" />
              <span
                className="status-dot-pulse"
                style={{
                  background: streamStatus === "connected" ? "var(--accent-emerald)" : "var(--accent-amber)",
                }}
              />
              Live Telemetry Stream Feed ({liveEvents.length} active events)
            </span>
            <span style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>
              Transport: {streamStatus === "connected" ? "Live Connected" : streamStatus}
            </span>
          </div>
          <div
            style={{
              display: "flex",
              gap: "0.5rem",
              overflowX: "auto",
              paddingBottom: "0.25rem",
            }}
          >
            {liveEvents.slice(0, 10).map((evt) => (
              <div
                key={evt.event_id}
                style={{
                  background: "rgba(30, 41, 59, 0.85)",
                  border: "1px solid rgba(255, 255, 255, 0.08)",
                  borderRadius: "0.375rem",
                  padding: "0.4rem 0.65rem",
                  minWidth: "190px",
                  flexShrink: 0,
                }}
              >
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    fontSize: "0.7rem",
                    fontWeight: 600,
                  }}
                >
                  <span style={{ color: "var(--accent-cyan)" }}>{evt.event_type}</span>
                  <span style={{ color: "var(--text-muted)", fontSize: "0.65rem" }}>
                    {evt.timestamp ? evt.timestamp.slice(11, 19) : ""}
                  </span>
                </div>
                <div
                  style={{
                    fontSize: "0.68rem",
                    color: "var(--text-secondary)",
                    marginTop: "0.25rem",
                    whiteSpace: "nowrap",
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                  }}
                >
                  {evt.workflow_id ? `WF: ${evt.workflow_id.slice(0, 8)}... ` : ""}
                  {evt.agent_id ? `Agent: ${evt.agent_id.slice(0, 8)}... ` : ""}
                  {evt.payload?.status || evt.payload?.message || evt.payload?.reason || ""}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Main Workflows Card */}
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">
              <WorkflowIcon size={18} color="var(--accent-cyan)" />
              <span>Multi-Agent Workflow Monitor</span>
            </h2>
            <p className="card-subtitle">
              Live tracking of multi-agent DAG execution, topological batches, agent assignments, and final deliverables
            </p>
          </div>
          <div style={{ display: "flex", gap: "0.5rem" }}>
            {["ALL", "RUNNING", "COMPLETED", "FAILED"].map((s) => (
              <button
                key={s}
                className={`btn btn-sm ${statusFilter === s ? "btn-primary" : "btn-secondary"}`}
                onClick={() => setStatusFilter(s)}
              >
                {s}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <div className="empty-state">Loading workflows...</div>
        ) : filteredWorkflows.length === 0 ? (
          <div className="empty-state">
            <p>No workflows found matching status filter "{statusFilter}".</p>
            <p style={{ fontSize: "0.75rem", marginTop: "0.5rem" }}>
              Launch a workflow from the "Run a Task" tab to monitor multi-agent execution here.
            </p>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Workflow ID & Task</th>
                  <th>Status</th>
                  <th>Current Batch</th>
                  <th>Execution Progress</th>
                  <th>Deliverables</th>
                  <th>Created At</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredWorkflows.map((wf) => {
                  const steps = wf.steps || [];
                  const completedSteps = steps.filter((s) => s.status === "COMPLETED").length;
                  const totalSteps = steps.length || 1;
                  const pct = Math.round((completedSteps / totalSteps) * 100);
                  const hasFinalResult = Boolean(wf.context?.final_result?.final_output);

                  return (
                    <tr key={wf.id}>
                      <td>
                        <span className="font-mono" style={{ fontWeight: 600 }}>
                          {wf.id.slice(0, 8)}...
                        </span>
                        <div style={{ fontSize: "0.72rem", color: "var(--text-secondary)", maxWidth: "260px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                          {wf.context?.final_result?.task_title || wf.context?.final_result?.task_description || `Task: ${wf.task_id?.slice(0, 8)}...`}
                        </div>
                      </td>
                      <td>
                        <StatusBadge status={wf.status} />
                      </td>
                      <td>
                        <span className="font-mono" style={{ fontSize: "0.8125rem" }}>
                          Batch {wf.current_batch} / {wf.total_batches}
                        </span>
                      </td>
                      <td style={{ minWidth: "180px" }}>
                        <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.75rem", marginBottom: "0.25rem" }}>
                          <span>{completedSteps}/{steps.length} Steps</span>
                          <span className="font-mono">{pct}%</span>
                        </div>
                        <div className="progress-container">
                          <div
                            className="progress-bar"
                            style={{
                              width: `${pct}%`,
                              background: wf.status === "FAILED" ? "var(--accent-rose)" : "var(--accent-cyan)",
                            }}
                          />
                        </div>
                      </td>
                      <td>
                        {hasFinalResult ? (
                          <span className="badge badge-success" style={{ fontSize: "0.7rem" }}>
                            Generated
                          </span>
                        ) : wf.status === "FAILED" ? (
                          <span className="badge badge-danger" style={{ fontSize: "0.7rem" }}>
                            Failed
                          </span>
                        ) : (
                          <span className="badge badge-neutral" style={{ fontSize: "0.7rem" }}>
                            In Progress
                          </span>
                        )}
                      </td>
                      <td>
                        <span className="font-mono" style={{ fontSize: "0.75rem" }}>
                          {wf.created_at ? new Date(wf.created_at).toLocaleTimeString() : "-"}
                        </span>
                      </td>
                      <td>
                        <button
                          className="btn btn-secondary btn-sm"
                          onClick={() => {
                            setSelectedWorkflow(wf);
                            setActiveModalTab("deliverables");
                          }}
                        >
                          Inspect
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Comprehensive Workflow Execution Modal */}
      {selectedWorkflow && (
        <div
          className="modal-backdrop"
          onClick={() => setSelectedWorkflow(null)}
        >
          <div
            className="card modal-content"
            style={{ maxWidth: "850px", width: "100%", maxHeight: "90vh", overflowY: "auto", margin: 0 }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="card-header">
              <div>
                <h3 className="card-title">Workflow Execution Inspector</h3>
                <p className="card-subtitle font-mono">
                  ID: {selectedWorkflow.id} | Status: {selectedWorkflow.status} | Batch {selectedWorkflow.current_batch}/{selectedWorkflow.total_batches}
                </p>
              </div>
              <button className="btn btn-secondary btn-sm" onClick={() => setSelectedWorkflow(null)}>
                <CloseIcon size={14} />
                <span>Close</span>
              </button>
            </div>

            {/* Modal Navigation Sub-Tabs */}
            <div style={{ display: "flex", gap: "0.5rem", marginBottom: "1rem", borderBottom: "1px solid var(--border)", paddingBottom: "0.5rem" }}>
              <button
                className={`btn btn-sm ${activeModalTab === "deliverables" ? "btn-primary" : "btn-secondary"}`}
                onClick={() => setActiveModalTab("deliverables")}
              >
                Final Deliverables & Answer
              </button>
              <button
                className={`btn btn-sm ${activeModalTab === "steps" ? "btn-primary" : "btn-secondary"}`}
                onClick={() => setActiveModalTab("steps")}
              >
                Topological Execution Steps ({selectedWorkflow.steps?.length || 0})
              </button>
            </div>

            {/* Tab 1: Final Deliverables */}
            {activeModalTab === "deliverables" && (
              <div>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" }}>
                  <div>
                    <h4 style={{ fontSize: "0.95rem", fontWeight: 700 }}>
                      {finalResult?.task_title || "Synthesized Output"}
                    </h4>
                    {finalResult?.is_verified && (
                      <span className="badge badge-info" style={{ marginTop: "0.25rem", display: "inline-flex", alignItems: "center", gap: "0.3rem" }}>
                        <ShieldIcon size={11} />
                        <span>Verified by Critic Agent</span>
                      </span>
                    )}
                  </div>
                  {finalResult?.final_output && (
                    <button
                      className="btn btn-secondary btn-sm"
                      onClick={() => handleCopy(finalResult.final_output)}
                    >
                      {copied ? <CheckIcon size={12} color="var(--accent-emerald)" /> : <CopyIcon size={12} />}
                      <span>{copied ? "Copied" : "Copy"}</span>
                    </button>
                  )}
                </div>

                {finalResult?.final_output ? (
                  <div
                    style={{
                      background: "rgba(10, 15, 29, 0.8)",
                      border: "1px solid rgba(255, 255, 255, 0.08)",
                      borderRadius: "0.5rem",
                      padding: "1rem",
                      fontSize: "0.85rem",
                      lineHeight: "1.6",
                      whiteSpace: "pre-wrap",
                      color: "var(--text-primary)",
                      maxHeight: "400px",
                      overflowY: "auto",
                    }}
                  >
                    {finalResult.final_output}
                  </div>
                ) : (
                  <div className="empty-state">
                    {selectedWorkflow.status === "FAILED" ? (
                      <p style={{ color: "var(--accent-rose)" }}>
                        {selectedWorkflow.failure_reason || "Workflow failed before producing deliverables."}
                      </p>
                    ) : (
                      <p>Deliverables in progress or not yet synthesized.</p>
                    )}
                  </div>
                )}
              </div>
            )}

            {/* Tab 2: Topological Steps */}
            {activeModalTab === "steps" && (
              <div style={{ display: "grid", gap: "0.75rem" }}>
                {(selectedWorkflow.steps || []).map((step, idx) => {
                  const outCtx = step.output_context || {};
                  const content = typeof outCtx === "object" ? (outCtx.result || outCtx.output || outCtx.code || JSON.stringify(outCtx, null, 2)) : String(outCtx);

                  return (
                    <div
                      key={step.id || idx}
                      style={{
                        background: "rgba(15, 23, 42, 0.6)",
                        border: "1px solid var(--border)",
                        padding: "0.75rem 1rem",
                        borderRadius: "0.5rem",
                      }}
                    >
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                        <div>
                          <span style={{ fontWeight: 700, fontSize: "0.875rem", color: "var(--accent-cyan)" }}>
                            {step.subtask_alias || `Step ${idx + 1}`}
                          </span>
                          <span style={{ fontSize: "0.75rem", color: "var(--text-muted)", marginLeft: "0.5rem" }}>
                            (Batch {step.batch_number})
                          </span>
                        </div>
                        <StatusBadge status={step.status} />
                      </div>

                      <div className="font-mono" style={{ fontSize: "0.72rem", color: "var(--text-secondary)", marginTop: "0.25rem" }}>
                        Subtask ID: {step.subtask_id} {step.selected_agent_id ? `| Executing Agent: ${step.selected_agent_id.slice(0, 8)}...` : ""}
                      </div>

                      {step.error && (
                        <div style={{ fontSize: "0.75rem", color: "var(--accent-rose)", marginTop: "0.35rem" }}>
                          <strong>Error:</strong> {step.error}
                        </div>
                      )}

                      {content && content !== "{}" && (
                        <div style={{ marginTop: "0.5rem" }}>
                          <div style={{ fontSize: "0.68rem", color: "var(--text-muted)", textTransform: "uppercase" }}>
                            Step Deliverable / Output:
                          </div>
                          <div
                            style={{
                              background: "rgba(10, 15, 29, 0.7)",
                              border: "1px solid rgba(255, 255, 255, 0.05)",
                              borderRadius: "0.375rem",
                              padding: "0.5rem",
                              fontSize: "0.75rem",
                              lineHeight: "1.4",
                              maxHeight: "140px",
                              overflowY: "auto",
                              whiteSpace: "pre-wrap",
                              fontFamily: "var(--font-mono)",
                              marginTop: "0.25rem",
                            }}
                          >
                            {content}
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default WorkflowMonitorView;
