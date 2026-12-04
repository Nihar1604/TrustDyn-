import React, { useState } from "react";
import { SecurityBadge, StatusBadge } from "../components/StatusBadge";
import { ShieldIcon, RefreshCwIcon, ShieldCheckIcon, AlertTriangleIcon } from "../components/Icons";

export function SecurityTrustView({ securityEvents = [], recoveryEvents = [], loading = false }) {
  const [severityFilter, setSeverityFilter] = useState("ALL");
  const [activeSubTab, setActiveSubTab] = useState("security"); // "security" | "recovery"

  const filteredSecurityEvents = securityEvents.filter((e) => {
    if (severityFilter === "ALL") return true;
    return e.severity?.toUpperCase() === severityFilter;
  });

  const criticalCount = securityEvents.filter(
    (e) => e.severity === "CRITICAL" || e.severity === "HIGH"
  ).length;

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      {/* Real Security Metrics Tiles */}
      <div className="grid-3">
        <div className="stat-tile">
          <div className="stat-label">Logged Security Events</div>
          <div className="stat-value" style={{ color: criticalCount > 0 ? "var(--accent-amber)" : "var(--accent-emerald)" }}>
            <ShieldCheckIcon size={22} color={criticalCount > 0 ? "var(--accent-amber)" : "var(--accent-emerald)"} />
            <span>{securityEvents.length} Recorded</span>
          </div>
          <div className="stat-subtext">
            {criticalCount} Critical/High severity interventions
          </div>
        </div>

        <div className="stat-tile">
          <div className="stat-label">Autonomous Recovery Events</div>
          <div className="stat-value" style={{ color: "var(--accent-cyan)" }}>
            <RefreshCwIcon size={20} color="var(--accent-cyan)" />
            <span>{recoveryEvents.length} Triggers</span>
          </div>
          <div className="stat-subtext">
            Self-healing agent replacement and retry logs
          </div>
        </div>

        <div className="stat-tile">
          <div className="stat-label">Zero-Trust Policy Enforcement</div>
          <div className="stat-value">
            <span style={{ color: "var(--accent-emerald)" }}>ENFORCING</span>
          </div>
          <div className="stat-subtext">
            Pre-execution semantic inspection & output validation
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div style={{ display: "flex", gap: "0.75rem", alignItems: "center" }}>
            <button
              className={`btn ${activeSubTab === "security" ? "btn-primary" : "btn-secondary"}`}
              onClick={() => setActiveSubTab("security")}
            >
              <ShieldIcon size={14} />
              <span>Security Audit Log ({securityEvents.length})</span>
            </button>
            <button
              className={`btn ${activeSubTab === "recovery" ? "btn-primary" : "btn-secondary"}`}
              onClick={() => setActiveSubTab("recovery")}
            >
              <RefreshCwIcon size={14} />
              <span>Recovery & Replacement Log ({recoveryEvents.length})</span>
            </button>
          </div>

          {activeSubTab === "security" && (
            <div style={{ display: "flex", gap: "0.5rem" }}>
              {["ALL", "CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"].map((sev) => (
                <button
                  key={sev}
                  className={`btn btn-sm ${severityFilter === sev ? "btn-primary" : "btn-secondary"}`}
                  onClick={() => setSeverityFilter(sev)}
                >
                  {sev}
                </button>
              ))}
            </div>
          )}
        </div>

        {activeSubTab === "security" ? (
          loading ? (
            <div className="empty-state">Loading security events...</div>
          ) : filteredSecurityEvents.length === 0 ? (
            <div className="empty-state">
              <p>No security events recorded matching severity "{severityFilter}".</p>
              <p style={{ fontSize: "0.75rem", marginTop: "0.25rem" }}>
                Zero active policy violations or intrusion attempts currently detected.
              </p>
            </div>
          ) : (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Timestamp</th>
                    <th>Event Type</th>
                    <th>Severity</th>
                    <th>Agent ID</th>
                    <th>Details & Enforcement Action</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredSecurityEvents.map((evt) => (
                    <tr key={evt.id}>
                      <td className="font-mono" style={{ fontSize: "0.75rem" }}>
                        {evt.created_at ? new Date(evt.created_at).toLocaleTimeString() : "-"}
                      </td>
                      <td>
                        <strong>{evt.event_type}</strong>
                      </td>
                      <td>
                        <SecurityBadge status={evt.severity} />
                      </td>
                      <td className="font-mono" style={{ fontSize: "0.75rem" }}>
                        {evt.agent_id ? `${evt.agent_id.slice(0, 8)}...` : "SYSTEM"}
                      </td>
                      <td style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
                        {evt.details?.action ? `Enforced: ${evt.details.action} | ` : ""}
                        {evt.details?.reason || JSON.stringify(evt.details || {})}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        ) : (
          loading ? (
            <div className="empty-state">Loading recovery events...</div>
          ) : recoveryEvents.length === 0 ? (
            <div className="empty-state">
              <p>No failure recovery events recorded.</p>
              <p style={{ fontSize: "0.75rem", marginTop: "0.25rem" }}>
                Workflows executed without triggering dynamic agent replacement.
              </p>
            </div>
          ) : (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Timestamp</th>
                    <th>Workflow ID</th>
                    <th>Failed Agent</th>
                    <th>Failure Classification</th>
                    <th>Strategy</th>
                    <th>Replacement Agent</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {recoveryEvents.map((rec) => (
                    <tr key={rec.id}>
                      <td className="font-mono" style={{ fontSize: "0.75rem" }}>
                        {rec.created_at ? new Date(rec.created_at).toLocaleTimeString() : "-"}
                      </td>
                      <td className="font-mono" style={{ fontSize: "0.75rem" }}>
                        {rec.workflow_id ? `${rec.workflow_id.slice(0, 8)}...` : "-"}
                      </td>
                      <td className="font-mono" style={{ fontSize: "0.75rem", color: "var(--accent-rose)" }}>
                        {rec.failed_agent_id ? `${rec.failed_agent_id.slice(0, 8)}...` : "Unknown"}
                      </td>
                      <td>
                        <span className="badge badge-warning" style={{ fontSize: "0.7rem" }}>
                          {rec.failure_type}
                        </span>
                      </td>
                      <td>
                        <span className="badge badge-info" style={{ fontSize: "0.7rem" }}>
                          {rec.strategy}
                        </span>
                      </td>
                      <td className="font-mono" style={{ fontSize: "0.75rem", color: "var(--accent-emerald)" }}>
                        {rec.replacement_agent_id ? `${rec.replacement_agent_id.slice(0, 8)}...` : "None"}
                      </td>
                      <td>
                        <StatusBadge status={rec.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        )}
      </div>
    </div>
  );
}

export default SecurityTrustView;
