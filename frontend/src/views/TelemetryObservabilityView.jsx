import React, { useState } from "react";
import { StatusBadge } from "../components/StatusBadge";
import { ActivityIcon, RadioIcon, CloseIcon } from "../components/Icons";

export function TelemetryObservabilityView({
  telemetryItems = [],
  systemMetrics,
  loading = false,
  liveEvents = [],
  streamStatus = "connected",
  streamTransportInfo = null,
}) {
  const [outcomeFilter, setOutcomeFilter] = useState("ALL");
  const [selectedTrace, setSelectedTrace] = useState(null);

  const filteredItems = telemetryItems.filter((t) => {
    if (outcomeFilter === "ALL") return true;
    return t.outcome?.toUpperCase() === outcomeFilter;
  });

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      {/* 1. Live SSE Telemetry Stream Feed */}
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title" style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <span
                className="status-dot-pulse"
                style={{
                  background: streamStatus === "connected" ? "var(--accent-emerald)" : "var(--accent-amber)",
                }}
              />
              <RadioIcon size={16} color="var(--accent-cyan)" />
              <span>Live Telemetry Event Bus (SSE Stream)</span>
            </h2>
            <p className="card-subtitle">
              Real-time multi-agent execution events, agent dispatch, and trust updates ({liveEvents.length} events streamed)
            </p>
          </div>
          <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
            <span
              style={{
                fontSize: "0.75rem",
                padding: "0.3rem 0.6rem",
                borderRadius: "0.375rem",
                background: streamTransportInfo?.distributed ? "rgba(59,130,246,0.15)" : "rgba(16,185,129,0.15)",
                color: streamTransportInfo?.distributed ? "#60a5fa" : "#34d399",
                border: streamTransportInfo?.distributed
                  ? "1px solid rgba(59,130,246,0.3)"
                  : "1px solid rgba(16,185,129,0.3)",
              }}
            >
              Transport: {streamTransportInfo?.transport ? streamTransportInfo.transport.toUpperCase() : "LOCAL MEMORY"}
            </span>
          </div>
        </div>

        {liveEvents.length === 0 ? (
          <div className="empty-state" style={{ padding: "1.5rem" }}>
            Waiting for real-time events. Trigger a workflow from "Run a Task" to observe live streaming events.
          </div>
        ) : (
          <div className="table-responsive" style={{ maxHeight: "240px", overflowY: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Timestamp</th>
                  <th>Event Type</th>
                  <th>Workflow / Agent Target</th>
                  <th>Payload Summary</th>
                </tr>
              </thead>
              <tbody>
                {liveEvents.map((evt) => (
                  <tr key={evt.event_id}>
                    <td className="font-mono" style={{ fontSize: "0.75rem" }}>
                      {evt.timestamp ? evt.timestamp.slice(11, 23) : "-"}
                    </td>
                    <td>
                      <span className="font-mono" style={{ color: "var(--accent-cyan)", fontWeight: 600 }}>
                        {evt.event_type}
                      </span>
                    </td>
                    <td style={{ fontSize: "0.75rem" }}>
                      {evt.workflow_id && (
                        <div>
                          WF: <span className="font-mono">{evt.workflow_id.slice(0, 8)}...</span>
                        </div>
                      )}
                      {evt.agent_id && (
                        <div>
                          Agent: <span className="font-mono">{evt.agent_id.slice(0, 8)}...</span>
                        </div>
                      )}
                    </td>
                    <td style={{ fontSize: "0.72rem", color: "var(--text-secondary)", maxWidth: "340px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      {JSON.stringify(evt.payload || {})}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* 2. Execution Traces & Logs Table */}
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">
              <ActivityIcon size={18} color="var(--accent-cyan)" />
              <span>Persisted Execution Telemetry Traces</span>
            </h2>
            <p className="card-subtitle">
              Audit log of agent execution attempts, latency measurements, and outcomes
            </p>
          </div>
          <div style={{ display: "flex", gap: "0.5rem" }}>
            {["ALL", "SUCCESS", "FAILURE", "SECURITY_VIOLATION"].map((o) => (
              <button
                key={o}
                className={`btn btn-sm ${outcomeFilter === o ? "btn-primary" : "btn-secondary"}`}
                onClick={() => setOutcomeFilter(o)}
              >
                {o}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <div className="empty-state">Loading telemetry logs...</div>
        ) : filteredItems.length === 0 ? (
          <div className="empty-state">
            <p>No execution traces found matching outcome filter "{outcomeFilter}".</p>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Timestamp</th>
                  <th>Workflow ID</th>
                  <th>Agent ID</th>
                  <th>Outcome</th>
                  <th>Latency</th>
                  <th>Trust Delta</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredItems.map((item) => (
                  <tr key={item.id}>
                    <td className="font-mono" style={{ fontSize: "0.75rem" }}>
                      {item.started_at ? new Date(item.started_at).toLocaleTimeString() : "-"}
                    </td>
                    <td className="font-mono" style={{ fontSize: "0.75rem" }}>
                      {item.workflow_id ? `${item.workflow_id.slice(0, 8)}...` : "-"}
                    </td>
                    <td className="font-mono" style={{ fontSize: "0.75rem" }}>
                      {item.agent_id ? `${item.agent_id.slice(0, 8)}...` : "-"}
                    </td>
                    <td>
                      <StatusBadge status={item.outcome || item.status} />
                    </td>
                    <td className="font-mono" style={{ fontSize: "0.8rem" }}>
                      {item.duration_ms ? `${Math.round(item.duration_ms)} ms` : "-"}
                    </td>
                    <td className="font-mono" style={{ fontSize: "0.8rem" }}>
                      {item.trust_score_before !== undefined && item.trust_score_after !== undefined
                        ? `${item.trust_score_before.toFixed(2)} → ${item.trust_score_after.toFixed(2)}`
                        : (item.trust_score ? item.trust_score.toFixed(2) : "-")}
                    </td>
                    <td>
                      <button
                        className="btn btn-secondary btn-sm"
                        onClick={() => setSelectedTrace(item)}
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Trace Details Modal */}
      {selectedTrace && (
        <div
          className="modal-backdrop"
          onClick={() => setSelectedTrace(null)}
        >
          <div
            className="card modal-content"
            style={{ maxWidth: "600px", width: "100%", maxHeight: "90vh", overflowY: "auto", margin: 0 }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="card-header">
              <div>
                <h3 className="card-title">Telemetry Trace: {selectedTrace.id?.slice(0, 8)}</h3>
                <p className="card-subtitle font-mono">Workflow: {selectedTrace.workflow_id || "N/A"}</p>
              </div>
              <button className="btn btn-secondary btn-sm" onClick={() => setSelectedTrace(null)}>
                <CloseIcon size={14} />
                <span>Close</span>
              </button>
            </div>

            <div style={{ display: "grid", gap: "0.75rem", fontSize: "0.8125rem" }}>
              <div className="grid-2">
                <div>
                  <div style={{ color: "var(--text-muted)", fontSize: "0.7rem", textTransform: "uppercase" }}>Executing Agent</div>
                  <div className="font-mono" style={{ marginTop: "0.2rem" }}>{selectedTrace.agent_id || "N/A"}</div>
                </div>
                <div>
                  <div style={{ color: "var(--text-muted)", fontSize: "0.7rem", textTransform: "uppercase" }}>Duration</div>
                  <div className="font-mono" style={{ marginTop: "0.2rem" }}>{selectedTrace.duration_ms ? `${selectedTrace.duration_ms.toFixed(1)} ms` : "N/A"}</div>
                </div>
              </div>

              <div>
                <div style={{ color: "var(--text-muted)", fontSize: "0.7rem", textTransform: "uppercase" }}>Selection Reason</div>
                <div style={{ marginTop: "0.2rem" }}>{selectedTrace.selected_agent_reason || "Dynamic capability matching"}</div>
              </div>

              {selectedTrace.error_message && (
                <div className="alert alert-error" style={{ fontSize: "0.8rem" }}>
                  <strong>Error:</strong> {selectedTrace.error_message}
                </div>
              )}

              <div>
                <div style={{ color: "var(--text-muted)", fontSize: "0.7rem", textTransform: "uppercase", marginBottom: "0.25rem" }}>Raw Trace Payload</div>
                <pre
                  style={{
                    background: "rgba(10, 15, 29, 0.8)",
                    border: "1px solid var(--border)",
                    borderRadius: "0.375rem",
                    padding: "0.75rem",
                    fontSize: "0.75rem",
                    maxHeight: "200px",
                    overflowY: "auto",
                  }}
                >
                  {JSON.stringify(selectedTrace, null, 2)}
                </pre>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default TelemetryObservabilityView;
