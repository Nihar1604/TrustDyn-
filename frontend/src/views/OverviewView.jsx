import React from "react";
import { StatusBadge, SecurityBadge } from "../components/StatusBadge";
import {
  PlayIcon,
  CpuIcon,
  BotIcon,
  WorkflowIcon,
  ShieldIcon,
  CheckCircleIcon,
  AlertCircleIcon,
} from "../components/Icons";

export function OverviewView({
  systemStatus,
  workflows = [],
  agents = [],
  securityEvents = [],
  onNavigateToRunTask,
  onNavigateToWorkflow,
}) {
  const isDbConnected = systemStatus?.database_connected ?? false;
  const isEngineHealthy = systemStatus?.status === "healthy";
  const isGroqReady = systemStatus?.provider_configured ?? false;
  const groqModel = systemStatus?.llm_model || "qwen/qwen3.8-27b";

  // Derive actual agent fleet metrics from agents array
  const totalAgents = agents.length;
  const availableAgents = agents.filter(
    (a) => a.availability === "AVAILABLE" && a.security_status !== "BLOCKED" && a.security_status !== "COMPROMISED"
  ).length;
  const busyAgents = agents.filter((a) => a.availability === "BUSY").length;
  const isolatedAgents = agents.filter(
    (a) => a.security_status === "BLOCKED" || a.security_status === "COMPROMISED" || a.availability === "QUARANTINED"
  ).length;

  // Derive workflow metrics from workflows array
  const runningWorkflows = workflows.filter((w) => w.status === "RUNNING").length;
  const completedWorkflows = workflows.filter((w) => w.status === "COMPLETED").length;
  const failedWorkflows = workflows.filter((w) => w.status === "FAILED").length;
  const recentWorkflows = workflows.slice(0, 5);

  // Recent security alerts (High / Critical)
  const recentSecurityAlerts = securityEvents.slice(0, 5);

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      {/* 1. Operational KPI Tiles */}
      <div className="grid-4">
        {/* System Health */}
        <div className="stat-tile">
          <div className="stat-label">System Health</div>
          <div className="stat-value">
            <span style={{ color: isDbConnected && isEngineHealthy ? "var(--accent-emerald)" : "var(--accent-rose)" }}>
              {isDbConnected && isEngineHealthy ? "OPERATIONAL" : "DEGRADED"}
            </span>
          </div>
          <div className="stat-subtext">
            DB: {systemStatus?.database_dialect?.toUpperCase() || "SQLITE"} | Engine: {isEngineHealthy ? "Healthy" : "Degraded"}
          </div>
        </div>

        {/* Groq LLM Engine */}
        <div className="stat-tile">
          <div className="stat-label">Groq LLM Engine</div>
          <div className="stat-value">
            <span style={{ color: isGroqReady ? "var(--accent-cyan)" : "var(--accent-amber)" }}>
              {isGroqReady ? "GROQ READY" : "UNCONFIGURED"}
            </span>
          </div>
          <div className="stat-subtext font-mono">
            {groqModel.split("/").pop()}
          </div>
        </div>

        {/* Agent Fleet */}
        <div className="stat-tile">
          <div className="stat-label">Agent Fleet</div>
          <div className="stat-value">
            <span>{totalAgents}</span>
            <span style={{ fontSize: "0.875rem", color: "var(--accent-emerald)", marginLeft: "0.35rem" }}>
              ({availableAgents} available)
            </span>
          </div>
          <div className="stat-subtext">
            {busyAgents} busy | {isolatedAgents} isolated
          </div>
        </div>

        {/* Orchestrated Workflows */}
        <div className="stat-tile">
          <div className="stat-label">Orchestrated Workflows</div>
          <div className="stat-value">
            <span>{runningWorkflows} Active</span>
          </div>
          <div className="stat-subtext">
            {completedWorkflows} completed | {failedWorkflows} failed ({workflows.length} total)
          </div>
        </div>
      </div>

      {/* 2. Prominent Action Banner: Run a Task */}
      <div
        className="card"
        style={{
          border: "1px solid var(--accent-cyan)",
          background: "linear-gradient(135deg, rgba(6, 182, 212, 0.08) 0%, rgba(15, 23, 42, 0.9) 100%)",
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "1rem" }}>
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.4rem" }}>
              <span className="badge badge-info">ORCHESTRATION PIPELINE</span>
              <span className="badge badge-success">LIVE INFERENCE</span>
            </div>
            <h2 style={{ fontSize: "1.25rem", fontWeight: 700, margin: 0, color: "var(--text-primary)" }}>
              Launch an Autonomous Multi-Agent Workflow
            </h2>
            <p style={{ fontSize: "0.875rem", color: "var(--text-secondary)", marginTop: "0.35rem", maxWidth: "680px" }}>
              Submit any natural-language objective. TrustDyn decomposes tasks into dependency DAGs, dynamically assigns specialized agents using Bayesian trust scoring, and enforces zero-trust security checks at runtime.
            </p>
          </div>

          <div>
            <button
              type="button"
              className="btn btn-primary"
              onClick={onNavigateToRunTask}
              style={{ padding: "0.75rem 1.5rem", fontSize: "0.95rem", display: "flex", alignItems: "center", gap: "0.5rem" }}
            >
              <PlayIcon size={16} />
              <span>Run a Task</span>
            </button>
          </div>
        </div>
      </div>

      {/* 3. Operational Overview Grid */}
      <div className="grid-2">
        {/* Recent Workflows */}
        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                <WorkflowIcon size={16} color="var(--accent-cyan)" />
                <span>Recent Workflows</span>
              </h3>
              <p className="card-subtitle">Last executed multi-agent workflows</p>
            </div>
            <span className="font-mono text-cyan" style={{ fontSize: "0.75rem" }}>
              {workflows.length} total
            </span>
          </div>

          {recentWorkflows.length === 0 ? (
            <div className="empty-state" style={{ padding: "2rem 1rem" }}>
              <p>No workflows have been executed yet.</p>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={onNavigateToRunTask}
                style={{ marginTop: "0.75rem" }}
              >
                Launch your first task
              </button>
            </div>
          ) : (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Workflow ID</th>
                    <th>Status</th>
                    <th>Steps</th>
                    <th>Created At</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {recentWorkflows.map((wf) => {
                    const steps = wf.steps || [];
                    const completed = steps.filter((s) => s.status === "COMPLETED").length;
                    return (
                      <tr key={wf.id}>
                        <td>
                          <span className="font-mono" style={{ fontWeight: 600 }}>
                            {wf.id.slice(0, 8)}...
                          </span>
                        </td>
                        <td>
                          <StatusBadge status={wf.status} />
                        </td>
                        <td className="font-mono" style={{ fontSize: "0.75rem" }}>
                          {completed}/{steps.length}
                        </td>
                        <td className="font-mono" style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
                          {wf.created_at ? new Date(wf.created_at).toLocaleTimeString() : "-"}
                        </td>
                        <td>
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() => onNavigateToWorkflow && onNavigateToWorkflow(wf.id)}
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

        {/* Security & Fleet Isolation Status */}
        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                <ShieldIcon size={16} color="var(--accent-emerald)" />
                <span>Security & Isolation Status</span>
              </h3>
              <p className="card-subtitle">Active security guardrails and quarantine enforcement</p>
            </div>
            <span
              className={`badge ${isolatedAgents > 0 ? "badge-warning" : "badge-success"}`}
            >
              {isolatedAgents} Isolated Agents
            </span>
          </div>

          {recentSecurityAlerts.length === 0 ? (
            <div className="empty-state" style={{ padding: "2rem 1rem" }}>
              <CheckCircleIcon size={24} color="var(--accent-emerald)" />
              <p style={{ marginTop: "0.5rem", color: "var(--accent-emerald)", fontWeight: 600 }}>
                All Security Guardrails Active
              </p>
              <p style={{ fontSize: "0.75rem", color: "var(--text-secondary)", marginTop: "0.25rem" }}>
                Zero active intrusion attempts or policy violations detected.
              </p>
            </div>
          ) : (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Timestamp</th>
                    <th>Threat Classification</th>
                    <th>Severity</th>
                    <th>Enforcement Action</th>
                  </tr>
                </thead>
                <tbody>
                  {recentSecurityAlerts.map((evt) => (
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
                      <td style={{ fontSize: "0.75rem", color: "var(--text-secondary)" }}>
                        {evt.details?.action || evt.details?.reason || "Blocked execution"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default OverviewView;
