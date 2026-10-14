import React, { useState } from "react";
import { StatusBadge } from "../components/StatusBadge";

export function WorkflowMonitorView({
  workflows = [],
  loading = false,
  onSelectWorkflow,
  liveEvents = [],
  streamStatus = "connected",
}) {
  const [selectedWorkflow, setSelectedWorkflow] = useState(null);
  const [statusFilter, setStatusFilter] = useState("ALL");

  const filteredWorkflows = workflows.filter((w) => {
    if (statusFilter === "ALL") return true;
    return w.status === statusFilter;
  });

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
              <span
                style={{
                  width: "6px",
                  height: "6px",
                  borderRadius: "50%",
                  background: streamStatus === "connected" ? "#10b981" : "#f59e0b",
                  display: "inline-block",
                }}
              />
              Live SSE Telemetry Stream Feed ({liveEvents.length} events)
            </span>
            <span style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>
              Transport: {streamStatus === "connected" ? "SSE Active (text/event-stream)" : streamStatus}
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
                  {evt.payload?.status || evt.payload?.reason || ""}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">⚡ Multi-Agent Workflow Monitor</h2>
            <p className="card-subtitle">
              Live tracking of DAG execution batches, topological steps, and agent assignments
            </p>
          </div>
          <div style={{ display: "flex", gap: "0.5rem" }}>
            {["ALL", "PLANNED", "RUNNING", "COMPLETED", "FAILED"].map((s) => (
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
          <div className="empty-state">Loading active workflows...</div>
        ) : filteredWorkflows.length === 0 ? (
          <div className="empty-state">
            <p>No workflows found matching status filter "{statusFilter}".</p>
            <p style={{ fontSize: "0.75rem", marginTop: "0.5rem" }}>
              Launch a demo workflow from the Overview tab to view DAG progression here.
            </p>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Workflow ID</th>
                  <th>Status</th>
                  <th>Current Batch</th>
                  <th>Step Execution Progress</th>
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

                  return (
                    <tr key={wf.id}>
                      <td>
                        <span className="font-mono" style={{ fontWeight: 600 }}>
                          {wf.id.slice(0, 8)}...
                        </span>
                        <div style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>
                          Task: {wf.task_id?.slice(0, 8)}...
                        </div>
                      </td>
                      <td>
                        <StatusBadge status={wf.status} />
                      </td>
                      <td>
                        <span className="font-mono">
                          Batch {wf.current_batch} / {wf.total_batches}
                        </span>
                      </td>
                      <td style={{ minWidth: "220px" }}>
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
                        {/* Step Badges Preview */}
                        <div className="dag-steps">
                          {steps.slice(0, 5).map((step, idx) => (
                            <div key={step.id || idx} className="dag-step-item">
                              <span style={{ fontSize: "0.7rem", fontWeight: 600 }}>{step.subtask_alias || `S${idx+1}`}:</span>
                              <StatusBadge status={step.status} />
                            </div>
                          ))}
                          {steps.length > 5 && (
                            <span style={{ fontSize: "0.7rem", color: "var(--text-muted)", alignSelf: "center" }}>
                              +{steps.length - 5}
                            </span>
                          )}
                        </div>
                      </td>
                      <td>
                        <span className="font-mono" style={{ fontSize: "0.75rem" }}>
                          {wf.created_at ? new Date(wf.created_at).toLocaleTimeString() : "-"}
                        </span>
                      </td>
                      <td>
                        <button
                          className="btn btn-secondary btn-sm"
                          onClick={() => setSelectedWorkflow(wf)}
                        >
                          View DAG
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

      {/* Workflow Detailed DAG Modal */}
      {selectedWorkflow && (
        <div
          style={{
            position: "fixed",
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            background: "rgba(0,0,0,0.7)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 100,
            padding: "1rem",
          }}
          onClick={() => setSelectedWorkflow(null)}
        >
          <div
            className="card"
            style={{ maxWidth: "800px", width: "100%", maxHeight: "90vh", overflowY: "auto", margin: 0 }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="card-header">
              <div>
                <h3 className="card-title">DAG Details: {selectedWorkflow.id}</h3>
                <p className="card-subtitle font-mono">Status: {selectedWorkflow.status} | Batch: {selectedWorkflow.current_batch}/{selectedWorkflow.total_batches}</p>
              </div>
              <button className="btn btn-secondary btn-sm" onClick={() => setSelectedWorkflow(null)}>
                ✕ Close
              </button>
            </div>

            <div style={{ display: "grid", gap: "1rem" }}>
              <div style={{ fontSize: "0.875rem", fontWeight: 600 }}>Topological Execution Steps:</div>
              <div style={{ display: "grid", gap: "0.5rem" }}>
                {(selectedWorkflow.steps || []).map((step, idx) => (
                  <div
                    key={step.id || idx}
                    style={{
                      background: "rgba(15, 23, 42, 0.6)",
                      border: "1px solid var(--border)",
                      padding: "0.75rem 1rem",
                      borderRadius: "0.5rem",
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                    }}
                  >
                    <div>
                      <div style={{ fontWeight: 600, fontSize: "0.875rem" }}>
                        {step.subtask_alias || `Step ${idx + 1}`} (Batch {step.batch_number})
                      </div>
                      <div className="font-mono" style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
                        Subtask ID: {step.subtask_id}
                        {step.selected_agent_id && ` | Agent: ${step.selected_agent_id.slice(0, 8)}...`}
                      </div>
                      {step.error && (
                        <div style={{ fontSize: "0.75rem", color: "var(--accent-rose)", marginTop: "0.25rem" }}>
                          Error: {step.error}
                        </div>
                      )}
                    </div>
                    <div>
                      <StatusBadge status={step.status} />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
