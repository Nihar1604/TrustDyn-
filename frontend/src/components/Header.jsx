import React, { useState, useEffect } from "react";
import { RefreshCwIcon, DatabaseIcon, RadioIcon, ClockIcon, LogoIcon, CpuIcon } from "./Icons";

export function Header({
  systemStatus,
  onRefresh,
  isRefreshing,
  autoRefresh,
  setAutoRefresh,
  streamStatus = "connected",
}) {
  const [time, setTime] = useState(new Date().toUTCString());

  useEffect(() => {
    const timer = setInterval(() => {
      setTime(new Date().toUTCString());
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  const isConnected = systemStatus?.database_connected ?? false;
  const isHealthy = systemStatus?.status === "healthy";
  const isGroqConfigured = systemStatus?.provider_configured ?? false;
  const groqModel = systemStatus?.llm_model || "qwen/qwen3.8-27b";

  const streamBadgeColors = {
    connected: "var(--accent-emerald)",
    reconnecting: "var(--accent-amber)",
    fallback_polling: "var(--accent-amber)",
    connecting: "var(--accent-cyan)",
    disconnected: "var(--text-muted)",
  };

  const streamBadgeLabels = {
    connected: "Live Updates: Connected",
    reconnecting: "Live Updates: Reconnecting",
    fallback_polling: "Live Updates: Polling",
    connecting: "Live Updates: Connecting",
    disconnected: "Live Updates: Offline",
  };

  return (
    <header className="header">
      <div className="header-title-group">
        <div className="header-logo-wrapper">
          <LogoIcon size={32} />
        </div>
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <h1 className="header-title">TrustDyn</h1>
            <span style={{ fontSize: "0.75rem", color: "var(--text-muted)", fontWeight: 500 }}>
              v{systemStatus?.version || "1.0"}
            </span>
          </div>
          <p className="header-subtitle">
            Trust-Aware Multi-Agent Orchestration Platform
          </p>
        </div>
      </div>

      <div className="header-actions">
        {/* Backend & DB status pill */}
        <div className="header-pill">
          <DatabaseIcon size={13} color={isConnected ? "var(--accent-emerald)" : "var(--accent-rose)"} />
          <span>Backend: {isHealthy ? "Operational" : "Degraded"}</span>
          <span className="pill-divider">|</span>
          <span style={{ color: isConnected ? "var(--accent-emerald)" : "var(--accent-rose)" }}>
            DB: {isConnected ? "Connected" : "Disconnected"}
          </span>
        </div>

        {/* Groq Provider status pill */}
        <div className="header-pill" title={`LLM Provider: ${systemStatus?.llm_provider || "Groq"} (${groqModel})`}>
          <CpuIcon size={13} color={isGroqConfigured ? "var(--accent-cyan)" : "var(--accent-amber)"} />
          <span>
            Groq: <strong style={{ color: isGroqConfigured ? "var(--accent-emerald)" : "var(--accent-amber)" }}>
              {isGroqConfigured ? "Ready" : "Not Configured"}
            </strong>
          </span>
          {isGroqConfigured && (
            <>
              <span className="pill-divider">|</span>
              <span className="font-mono text-cyan" style={{ fontSize: "0.7rem" }}>
                {groqModel.split("/").pop()}
              </span>
            </>
          )}
        </div>

        {/* Live SSE Stream status pill */}
        <div
          className="header-pill"
          title={`Telemetry Stream Status: ${streamStatus}`}
        >
          <span
            className="status-dot-pulse"
            style={{
              background: streamBadgeColors[streamStatus] || "var(--accent-emerald)",
              boxShadow: streamStatus === "connected" ? "0 0 8px rgba(16, 185, 129, 0.7)" : "none",
            }}
          />
          <RadioIcon size={13} color="var(--text-muted)" />
          <span style={{ fontWeight: 600 }}>{streamBadgeLabels[streamStatus] || "Live Updates"}</span>
        </div>

        {/* Auto-refresh toggle */}
        <label className="header-toggle">
          <input
            type="checkbox"
            checked={autoRefresh}
            onChange={(e) => setAutoRefresh(e.target.checked)}
          />
          <span>Auto-refresh (15s)</span>
        </label>

        {/* Manual Refresh Button */}
        <button
          className="btn btn-secondary btn-sm"
          onClick={onRefresh}
          disabled={isRefreshing}
          title="Manually fetch latest data from backend"
        >
          <RefreshCwIcon size={13} className={isRefreshing ? "spin-icon" : ""} />
          <span>{isRefreshing ? "Refreshing..." : "Refresh"}</span>
        </button>

        {/* UTC Clock */}
        <div className="header-clock">
          <ClockIcon size={12} color="var(--text-muted)" />
          <span className="font-mono">
            {time.slice(17, 25)} UTC
          </span>
        </div>
      </div>
    </header>
  );
}
