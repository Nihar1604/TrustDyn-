import React from "react";

export function Navigation({ activeTab, setActiveTab, counts = {} }) {
  const tabs = [
    { id: "overview", label: "Overview", icon: "📊" },
    { id: "agents", label: "Agent Registry", icon: "🤖", badge: counts.agents },
    { id: "workflows", label: "Workflow Monitor", icon: "⚡", badge: counts.workflows },
    { id: "security", label: "Security & Trust", icon: "🛡️", badge: counts.securityAlerts },
    { id: "telemetry", label: "Telemetry & Observability", icon: "📈" },
    { id: "research", label: "Research Evaluation", icon: "🔬" },
  ];

  return (
    <nav className="nav-bar" aria-label="Dashboard Navigation">
      {tabs.map((tab) => (
        <button
          key={tab.id}
          className={`nav-tab ${activeTab === tab.id ? "active" : ""}`}
          onClick={() => setActiveTab(tab.id)}
          aria-selected={activeTab === tab.id}
          role="tab"
        >
          <span>{tab.icon}</span>
          <span>{tab.label}</span>
          {tab.badge !== undefined && tab.badge > 0 && (
            <span
              className="font-mono"
              style={{
                fontSize: "0.6875rem",
                background: activeTab === tab.id ? "rgba(6, 182, 212, 0.2)" : "rgba(255, 255, 255, 0.1)",
                color: activeTab === tab.id ? "var(--accent-cyan)" : "var(--text-secondary)",
                padding: "0.1rem 0.4rem",
                borderRadius: "9999px",
              }}
            >
              {tab.badge}
            </span>
          )}
        </button>
      ))}
    </nav>
  );
}
