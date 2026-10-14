import React from "react";

export function StatusBadge({ status, type = "status" }) {
  if (!status) return null;

  const s = String(status).toUpperCase();

  // Agent / Task / Workflow Statuses
  if (s === "ACTIVE" || s === "READY" || s === "COMPLETED" || s === "NORMAL" || s === "AVAILABLE" || s === "HEALTHY") {
    return (
      <span className="badge badge-success" role="status" aria-label={`Status: ${s}`}>
        <span aria-hidden="true">●</span>
        <span>{s}</span>
      </span>
    );
  }

  if (s === "RUNNING" || s === "PLANNED" || s === "BUSY" || s === "QUEUED") {
    return (
      <span className="badge badge-info" role="status" aria-label={`Status: ${s}`}>
        <span aria-hidden="true">◐</span>
        <span>{s}</span>
      </span>
    );
  }

  if (s === "WARNING" || s === "DEGRADED" || s === "PAUSED" || s === "SUSPICIOUS") {
    return (
      <span className="badge badge-warning" role="status" aria-label={`Status: ${s}`}>
        <span aria-hidden="true">▲</span>
        <span>{s}</span>
      </span>
    );
  }

  if (s === "FAILED" || s === "BLOCKED" || s === "QUARANTINED" || s === "UNHEALTHY" || s === "UNREADY") {
    return (
      <span className="badge badge-danger" role="status" aria-label={`Status: ${s}`}>
        <span aria-hidden="true">✖</span>
        <span>{s}</span>
      </span>
    );
  }

  return (
    <span className="badge badge-neutral" role="status" aria-label={`Status: ${s}`}>
      <span aria-hidden="true">○</span>
      <span>{s}</span>
    </span>
  );
}

export function SecurityBadge({ status }) {
  const s = String(status || "NORMAL").toUpperCase();
  const icons = {
    NORMAL: "✓ Normal",
    MONITORED: "👁 Monitored",
    SUSPICIOUS: "⚠ Suspicious",
    QUARANTINED: "⛔ Quarantined",
    BLOCKED: "✖ Blocked",
  };
  const icon = icons[s] || s;

  if (s === "NORMAL") return <span className="badge badge-success">{icon}</span>;
  if (s === "MONITORED") return <span className="badge badge-info">{icon}</span>;
  if (s === "SUSPICIOUS") return <span className="badge badge-warning">{icon}</span>;
  return <span className="badge badge-danger">{icon}</span>;
}

export function TrustScoreBar({ score }) {
  const val = Number(score ?? 0);
  const pct = Math.min(100, Math.max(0, Math.round(val * 100)));
  let color = "#ef4444";
  if (val >= 0.75) color = "#10b981";
  else if (val >= 0.5) color = "#f59e0b";

  return (
    <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
      <div className="progress-container" style={{ width: "60px", height: "6px" }}>
        <div className="progress-bar" style={{ width: `${pct}%`, background: color }} />
      </div>
      <span className="font-mono" style={{ fontSize: "0.75rem", fontWeight: 600 }}>
        {val.toFixed(2)}
      </span>
    </div>
  );
}
