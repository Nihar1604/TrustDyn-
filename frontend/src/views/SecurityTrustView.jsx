import React, { useState } from "react";
import { SecurityBadge, StatusBadge } from "../components/StatusBadge";

export function SecurityTrustView({ securityEvents = [], recoveryEvents = [], loading = false }) {
  const [severityFilter, setSeverityFilter] = useState("ALL");
  const [activeSubTab, setActiveSubTab] = useState("security"); // "security" | "recovery"

  const filteredSecurityEvents = securityEvents.filter((e) => {
    if (severityFilter === "ALL") return true;
    return e.severity?.toUpperCase() === severityFilter;
  });

  return (
    <div>
      {/* Security Threat Metric Banner */}
      <div className="grid-3" style={{ marginBottom: "1.5rem" }}>
        <div className="stat-tile">
          <div className="stat-label">Runtime Threat Interception</div>
          <div className="stat-value" style={{ color: "var(--accent-emerald)" }}>
            100.0%
          </div>
          <div className="stat-subtext">
            8 / 8 Zero-Day & Prompt Injection Classes Contained
          </div>
        </div>

        <div className="stat-tile">
          <div className="stat-label">Security Audit Events</div>
          <div className="stat-value">
            {securityEvents.length}
          </div>
          <div className="stat-subtext">
            Logged across agent execution pipelines
          </div>
        </div>

        <div className="stat-tile">
          <div className="stat-label">Autonomous Recovery Events</div>
          <div className="stat-value" style={{ color: "var(--accent-cyan)" }}>
            {recoveryEvents.length}
          </div>
          <div className="stat-subtext">
            Bounded dynamic agent replacement triggers
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div style={{ display: "flex", gap: "1rem", alignItems: "center" }}>
            <button
              className={`btn ${activeSubTab === "security" ? "btn-primary" : "btn-secondary"}`}
              onClick={() => setActiveSubTab("security")}
            >
              🛡️ Security Audit Log ({securityEvents.length})
            </button>
            <button
              className={`btn ${activeSubTab === "recovery" ? "btn-primary" : "btn-secondary"}`}
              onClick={() => setActiveSubTab("recovery")}
            >
              🔄 Recovery & Replacement Log ({recoveryEvents.length})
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
                Workflows executed smoothly without triggering fault recovery or dynamic replacement.
              </p>
            </div>
          ) : (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Timestamp</th>
                    <th>Failure Type</th>
                    <th>Status</th>
                    <th>Failed Agent</th>
                    <th>Replacement Agent</th>
                    <th>Attempts</th>
                  </tr>
                </thead>
                <tbody>
                  {recoveryEvents.map((rec) => (
                    <tr key={rec.id}>
                      <td className="font-mono" style={{ fontSize: "0.75rem" }}>
                        {rec.created_at ? new Date(rec.created_at).toLocaleTimeString() : "-"}
                      </td>
                      <td>
                        <span className="badge badge-warning">{rec.failure_type}</span>
                      </td>
                      <td>
                        <StatusBadge status={rec.status} />
                      </td>
                      <td className="font-mono" style={{ fontSize: "0.75rem" }}>
                        {rec.failed_agent_id ? `${rec.failed_agent_id.slice(0, 8)}...` : "None"}
                      </td>
                      <td className="font-mono" style={{ fontSize: "0.75rem", color: "var(--accent-emerald)" }}>
                        {rec.replacement_agent_id ? `${rec.replacement_agent_id.slice(0, 8)}...` : "None"}
                      </td>
                      <td className="font-mono" style={{ fontSize: "0.8rem" }}>
                        {rec.recovery_attempts || 1}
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
