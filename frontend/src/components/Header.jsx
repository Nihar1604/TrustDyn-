import React, { useState, useEffect } from "react";

export function Header({ systemStatus, onRefresh, isRefreshing, autoRefresh, setAutoRefresh, streamStatus = "connected" }) {
  const [time, setTime] = useState(new Date().toUTCString());

  useEffect(() => {
    const timer = setInterval(() => {
      setTime(new Date().toUTCString());
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  const isConnected = systemStatus?.database_connected ?? false;
  const isHealthy = systemStatus?.status === "healthy";

  const streamBadgeColors = {
    connected: "#10b981",
    reconnecting: "#f59e0b",
    fallback_polling: "#f97316",
    connecting: "#38bdf8",
    disconnected: "#64748b",
  };

  const streamBadgeLabels = {
    connected: "SSE: Live Stream",
    reconnecting: "SSE: Reconnecting...",
    fallback_polling: "SSE: Polling Fallback",
    connecting: "SSE: Connecting",
    disconnected: "SSE: Offline",
  };

  return (
    <header className="header">
      <div className="header-title-group">
        <div>
          <h1 className="header-title">Trust-Aware Multi-Agent Orchestrator</h1>
          <p className="header-subtitle">
            Autonomous Closed-Loop Multi-Agent Telemetry, Security & Research Validation Dashboard
          </p>
        </div>
      </div>

      <div className="header-actions">
        {/* SSE Stream status pill */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: "0.4rem",
            padding: "0.35rem 0.65rem",
            background: "rgba(15, 23, 42, 0.8)",
            border: "1px solid var(--border)",
            borderRadius: "0.5rem",
            fontSize: "0.75rem",
          }}
          title={`Server-Sent Events Telemetry Stream Status: ${streamStatus}`}
        >
          <span
            style={{
              width: "8px",
              height: "8px",
              borderRadius: "50%",
              background: streamBadgeColors[streamStatus] || "#10b981",
              display: "inline-block",
              boxShadow: streamStatus === "connected" ? "0 0 8px rgba(16, 185, 129, 0.6)" : "none",
            }}
          />
          <span style={{ fontWeight: 600 }}>{streamBadgeLabels[streamStatus] || "SSE Stream"}</span>
        </div>

        {/* Connectivity status pill */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: "0.5rem",
            padding: "0.35rem 0.75rem",
            background: "rgba(15, 23, 42, 0.8)",
            border: "1px solid var(--border)",
            borderRadius: "0.5rem",
            fontSize: "0.75rem",
          }}
        >
          <span
            style={{
              width: "8px",
              height: "8px",
              borderRadius: "50%",
              background: isConnected ? "#10b981" : "#ef4444",
              display: "inline-block",
            }}
          />
          <span>DB: {isConnected ? "Connected" : "Disconnected"}</span>
          <span style={{ color: "var(--text-muted)" }}>|</span>
          <span>Engine: {isHealthy ? "Healthy" : "Degraded"}</span>
          {systemStatus?.version && (
            <>
              <span style={{ color: "var(--text-muted)" }}>|</span>
              <span className="font-mono">v{systemStatus.version}</span>
            </>
          )}
        </div>

        {/* Auto-refresh toggle */}
        <label
          style={{
            display: "flex",
            alignItems: "center",
            gap: "0.35rem",
            fontSize: "0.75rem",
            color: "var(--text-secondary)",
            cursor: "pointer",
          }}
        >
          <input
            type="checkbox"
            checked={autoRefresh}
            onChange={(e) => setAutoRefresh(e.target.checked)}
            style={{ accentColor: "var(--accent-cyan)" }}
          />
          Live 15s
        </label>

        {/* Manual Refresh Button */}
        <button
          className="btn btn-secondary btn-sm"
          onClick={onRefresh}
          disabled={isRefreshing}
          title="Manually fetch latest data from backend"
        >
          {isRefreshing ? "Refreshing..." : "↻ Refresh"}
        </button>

        <span className="font-mono" style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>
          {time.slice(17, 25)} UTC
        </span>
      </div>
    </header>
  );
}
