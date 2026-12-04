import React from "react";
import {
  DashboardIcon,
  PlayIcon,
  BotIcon,
  WorkflowIcon,
  ShieldIcon,
  ActivityIcon,
} from "./Icons";

export function Navigation({ activeTab, setActiveTab, counts = {} }) {
  const tabs = [
    { id: "overview", label: "Overview", IconComponent: DashboardIcon },
    { id: "run-task", label: "Run a Task", IconComponent: PlayIcon },
    { id: "agents", label: "Agent Registry", IconComponent: BotIcon, badge: counts.agents },
    { id: "workflows", label: "Workflow Monitor", IconComponent: WorkflowIcon, badge: counts.workflows },
    { id: "security", label: "Security & Trust", IconComponent: ShieldIcon, badge: counts.securityAlerts },
    { id: "telemetry", label: "Telemetry & Logs", IconComponent: ActivityIcon },
  ];

  return (
    <nav className="nav-bar" aria-label="Dashboard Navigation">
      {tabs.map((tab) => {
        const Icon = tab.IconComponent;
        const isActive = activeTab === tab.id;
        return (
          <button
            key={tab.id}
            className={`nav-tab ${isActive ? "active" : ""}`}
            onClick={() => setActiveTab(tab.id)}
            aria-selected={isActive}
            role="tab"
          >
            <span className="nav-tab-icon">
              <Icon size={16} />
            </span>
            <span className="nav-tab-label">{tab.label}</span>
            {tab.badge !== undefined && tab.badge > 0 && (
              <span
                className="font-mono nav-tab-badge"
                style={{
                  fontSize: "0.6875rem",
                  background: isActive ? "rgba(6, 182, 212, 0.2)" : "rgba(255, 255, 255, 0.08)",
                  color: isActive ? "var(--accent-cyan)" : "var(--text-secondary)",
                  border: isActive ? "1px solid rgba(6, 182, 212, 0.4)" : "1px solid rgba(255, 255, 255, 0.1)",
                  padding: "0.1rem 0.45rem",
                  borderRadius: "9999px",
                }}
              >
                {tab.badge}
              </span>
            )}
          </button>
        );
      })}
    </nav>
  );
}
