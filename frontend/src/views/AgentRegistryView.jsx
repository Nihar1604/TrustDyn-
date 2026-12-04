import React, { useState, useMemo } from "react";
import { StatusBadge, SecurityBadge, TrustScoreBar } from "../components/StatusBadge";
import { BotIcon, SearchIcon, CloseIcon } from "../components/Icons";

export function AgentRegistryView({ agents = [], loading = false }) {
  const [filterType, setFilterType] = useState("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedAgent, setSelectedAgent] = useState(null);

  const filteredAgents = useMemo(() => {
    return agents.filter((agent) => {
      const matchesType = filterType === "ALL" || agent.agent_type?.toUpperCase() === filterType;
      const matchesSearch =
        searchQuery === "" ||
        agent.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        agent.description?.toLowerCase().includes(searchQuery.toLowerCase()) ||
        (Array.isArray(agent.capabilities) &&
          agent.capabilities.some((c) => c.toLowerCase().includes(searchQuery.toLowerCase())));
      return matchesType && matchesSearch;
    });
  }, [agents, filterType, searchQuery]);

  const agentTypes = useMemo(() => {
    const types = new Set(agents.map((a) => a.agent_type?.toUpperCase()).filter(Boolean));
    return ["ALL", ...Array.from(types)];
  }, [agents]);

  return (
    <div>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">
              <BotIcon size={18} color="var(--accent-cyan)" />
              <span>Registered Agent Fleet</span>
            </h2>
            <p className="card-subtitle">
              Live multi-agent registry with trust scores, capability matrices, and runtime security statuses
            </p>
          </div>
          <div style={{ display: "flex", gap: "0.75rem", alignItems: "center" }}>
            <div className="search-input-wrapper">
              <SearchIcon size={14} className="search-icon" color="var(--text-muted)" />
              <input
                type="text"
                placeholder="Search agents or capabilities..."
                className="form-input search-input"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>
            <select
              className="form-select"
              value={filterType}
              onChange={(e) => setFilterType(e.target.value)}
            >
              {agentTypes.map((t) => (
                <option key={t} value={t}>
                  {t === "ALL" ? "All Types" : t}
                </option>
              ))}
            </select>
          </div>
        </div>

        {loading ? (
          <div className="empty-state">Loading registered agents...</div>
        ) : filteredAgents.length === 0 ? (
          <div className="empty-state">
            <p>No agents found matching the current search criteria.</p>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Agent Name</th>
                  <th>Type & Role</th>
                  <th>Capabilities</th>
                  <th>Availability</th>
                  <th>Security Status</th>
                  <th>Trust Score</th>
                  <th>Success Rate</th>
                  <th>Latency</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredAgents.map((agent) => {
                  const capabilities = Array.isArray(agent.capabilities)
                    ? agent.capabilities
                    : Object.keys(agent.capabilities || {});
                  const totalTasks = agent.total_tasks || 0;
                  const successRate = totalTasks > 0 ? ((agent.successful_tasks || 0) / totalTasks) * 100 : 100;

                  return (
                    <tr key={agent.id}>
                      <td>
                        <div style={{ fontWeight: 600 }}>{agent.name}</div>
                        <div className="font-mono" style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>
                          {agent.id.slice(0, 8)}... | {agent.provider} ({agent.model_name})
                        </div>
                      </td>
                      <td>
                        <span className="badge badge-neutral">{agent.agent_type}</span>
                      </td>
                      <td>
                        <div style={{ display: "flex", flexWrap: "wrap", gap: "0.25rem", maxWidth: "240px" }}>
                          {capabilities.slice(0, 3).map((cap) => (
                            <span
                              key={cap}
                              style={{
                                fontSize: "0.7rem",
                                background: "rgba(255, 255, 255, 0.05)",
                                border: "1px solid var(--border)",
                                borderRadius: "0.25rem",
                                padding: "0.1rem 0.35rem",
                              }}
                            >
                              {cap}
                            </span>
                          ))}
                          {capabilities.length > 3 && (
                            <span style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>
                              +{capabilities.length - 3}
                            </span>
                          )}
                        </div>
                      </td>
                      <td>
                        <StatusBadge status={agent.availability} />
                      </td>
                      <td>
                        <SecurityBadge status={agent.security_status} />
                      </td>
                      <td>
                        <TrustScoreBar score={agent.trust_score} />
                      </td>
                      <td>
                        <span style={{ fontWeight: 500 }}>
                          {successRate.toFixed(1)}%
                        </span>
                        <span style={{ fontSize: "0.7rem", color: "var(--text-muted)", marginLeft: "0.25rem" }}>
                          ({agent.successful_tasks || 0}/{totalTasks})
                        </span>
                      </td>
                      <td>
                        <span className="font-mono" style={{ fontSize: "0.8rem" }}>
                          {Number(agent.average_latency || 0).toFixed(0)} ms
                        </span>
                      </td>
                      <td>
                        <button
                          className="btn btn-secondary btn-sm"
                          onClick={() => setSelectedAgent(agent)}
                        >
                          Details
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

      {/* Agent Detail Modal */}
      {selectedAgent && (
        <div
          className="modal-backdrop"
          onClick={() => setSelectedAgent(null)}
        >
          <div
            className="card modal-content"
            style={{ maxWidth: "600px", width: "100%", maxHeight: "90vh", overflowY: "auto", margin: 0 }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="card-header">
              <div>
                <h3 className="card-title">{selectedAgent.name}</h3>
                <p className="card-subtitle font-mono">{selectedAgent.id}</p>
              </div>
              <button className="btn btn-secondary btn-sm" onClick={() => setSelectedAgent(null)}>
                <CloseIcon size={14} />
                <span>Close</span>
              </button>
            </div>

            <div style={{ display: "grid", gap: "1rem" }}>
              <div>
                <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", textTransform: "uppercase" }}>Description</div>
                <div style={{ marginTop: "0.25rem", fontSize: "0.875rem" }}>{selectedAgent.description || "No description provided."}</div>
              </div>

              <div className="grid-2">
                <div>
                  <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", textTransform: "uppercase" }}>Provider & Model</div>
                  <div style={{ marginTop: "0.25rem", fontSize: "0.875rem" }}>{selectedAgent.provider} / {selectedAgent.model_name}</div>
                </div>
                <div>
                  <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", textTransform: "uppercase" }}>Security Classification</div>
                  <div style={{ marginTop: "0.25rem" }}><SecurityBadge status={selectedAgent.security_status} /></div>
                </div>
              </div>

              <div>
                <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", textTransform: "uppercase" }}>Capabilities</div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem", marginTop: "0.5rem" }}>
                  {(Array.isArray(selectedAgent.capabilities) ? selectedAgent.capabilities : Object.keys(selectedAgent.capabilities || {})).map((c) => (
                    <span key={c} className="badge badge-info">{c}</span>
                  ))}
                </div>
              </div>

              <div className="grid-3" style={{ background: "rgba(15, 23, 42, 0.4)", padding: "1rem", borderRadius: "0.5rem" }}>
                <div>
                  <div style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>TRUST SCORE</div>
                  <div style={{ fontSize: "1.25rem", fontWeight: 700, color: "var(--accent-emerald)" }}>{Number(selectedAgent.trust_score || 0).toFixed(3)}</div>
                </div>
                <div>
                  <div style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>TOTAL TASKS</div>
                  <div style={{ fontSize: "1.25rem", fontWeight: 700 }}>{selectedAgent.total_tasks || 0}</div>
                </div>
                <div>
                  <div style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>AVG LATENCY</div>
                  <div style={{ fontSize: "1.25rem", fontWeight: 700 }}>{Number(selectedAgent.average_latency || 0).toFixed(0)} ms</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
