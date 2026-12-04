import React from "react";
import {
  CheckCircleIcon,
  AlertTriangleIcon,
  AlertCircleIcon,
  XCircleIcon,
  EyeIcon,
  ShieldCheckIcon,
  ShieldAlertIcon,
} from "./Icons";

export function StatusBadge({ status, type = "status" }) {
  if (!status) return null;

  const s = String(status).toUpperCase();

  // Active / Ready / Completed / Healthy
  if (
    s === "ACTIVE" ||
    s === "READY" ||
    s === "COMPLETED" ||
    s === "NORMAL" ||
    s === "AVAILABLE" ||
    s === "HEALTHY" ||
    s === "SUCCESS"
  ) {
    return (
      <span className="badge badge-success" role="status" aria-label={`Status: ${s}`}>
        <span className="badge-dot badge-dot-success" aria-hidden="true" />
        <span>{s}</span>
      </span>
    );
  }

  // Running / Planned / Busy / Queued
  if (s === "RUNNING" || s === "PLANNED" || s === "BUSY" || s === "QUEUED") {
    return (
      <span className="badge badge-info" role="status" aria-label={`Status: ${s}`}>
        <span className="badge-dot badge-dot-info badge-pulse" aria-hidden="true" />
        <span>{s}</span>
      </span>
    );
  }

  // Warning / Degraded / Paused / Suspicious
  if (s === "WARNING" || s === "DEGRADED" || s === "PAUSED" || s === "SUSPICIOUS") {
    return (
      <span className="badge badge-warning" role="status" aria-label={`Status: ${s}`}>
        <span className="badge-dot badge-dot-warning" aria-hidden="true" />
        <span>{s}</span>
      </span>
    );
  }

  // Failed / Blocked / Quarantined / Unhealthy / Error
  if (
    s === "FAILED" ||
    s === "BLOCKED" ||
    s === "QUARANTINED" ||
    s === "UNHEALTHY" ||
    s === "UNREADY" ||
    s === "ERROR"
  ) {
    return (
      <span className="badge badge-danger" role="status" aria-label={`Status: ${s}`}>
        <span className="badge-dot badge-dot-danger" aria-hidden="true" />
        <span>{s}</span>
      </span>
    );
  }

  return (
    <span className="badge badge-neutral" role="status" aria-label={`Status: ${s}`}>
      <span className="badge-dot badge-dot-neutral" aria-hidden="true" />
      <span>{s}</span>
    </span>
  );
}

export function SecurityBadge({ status }) {
  const s = String(status || "NORMAL").toUpperCase();

  if (s === "NORMAL") {
    return (
      <span className="badge badge-success">
        <ShieldCheckIcon size={12} />
        <span>Normal</span>
      </span>
    );
  }

  if (s === "MONITORED") {
    return (
      <span className="badge badge-info">
        <EyeIcon size={12} />
        <span>Monitored</span>
      </span>
    );
  }

  if (s === "SUSPICIOUS") {
    return (
      <span className="badge badge-warning">
        <AlertTriangleIcon size={12} />
        <span>Suspicious</span>
      </span>
    );
  }

  if (s === "QUARANTINED") {
    return (
      <span className="badge badge-danger">
        <ShieldAlertIcon size={12} />
        <span>Quarantined</span>
      </span>
    );
  }

  if (s === "BLOCKED" || s === "CRITICAL") {
    return (
      <span className="badge badge-danger">
        <XCircleIcon size={12} />
        <span>Blocked</span>
      </span>
    );
  }

  return (
    <span className="badge badge-neutral">
      <span>{s}</span>
    </span>
  );
}

export function TrustScoreBar({ score }) {
  const val = Number(score ?? 0);
  const pct = Math.min(100, Math.max(0, Math.round(val * 100)));
  let color = "var(--accent-rose)";
  if (val >= 0.75) color = "var(--accent-emerald)";
  else if (val >= 0.5) color = "var(--accent-amber)";

  return (
    <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
      <div className="progress-container" style={{ width: "64px", height: "5px" }}>
        <div className="progress-bar" style={{ width: `${pct}%`, background: color }} />
      </div>
      <span className="font-mono" style={{ fontSize: "0.75rem", fontWeight: 600 }}>
        {val.toFixed(2)}
      </span>
    </div>
  );
}
