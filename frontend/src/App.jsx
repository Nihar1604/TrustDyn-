import React, { useState, useEffect, useCallback } from "react";
import { Header } from "./components/Header";
import { Navigation } from "./components/Navigation";
import { OverviewView } from "./views/OverviewView";
import { RunTaskView } from "./views/RunTaskView";
import { AgentRegistryView } from "./views/AgentRegistryView";
import { WorkflowMonitorView } from "./views/WorkflowMonitorView";
import { SecurityTrustView } from "./views/SecurityTrustView";
import { TelemetryObservabilityView } from "./views/TelemetryObservabilityView";
import { AlertTriangleIcon } from "./components/Icons";
import { api, subscribeTelemetryStream } from "./api/client";

export function App() {
  const [activeTab, setActiveTab] = useState("overview");
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [networkError, setNetworkError] = useState(null);

  // Live Telemetry Streaming State
  const [streamStatus, setStreamStatus] = useState("connecting");
  const [liveEvents, setLiveEvents] = useState([]);
  const [streamTransportInfo, setStreamTransportInfo] = useState(null);

  // Application Data States
  const [systemStatus, setSystemStatus] = useState(null);
  const [agents, setAgents] = useState([]);
  const [workflows, setWorkflows] = useState([]);
  const [securityEvents, setSecurityEvents] = useState([]);
  const [recoveryEvents, setRecoveryEvents] = useState([]);
  const [telemetryItems, setTelemetryItems] = useState([]);
  const [systemMetrics, setSystemMetrics] = useState(null);
  const [latestBenchmark, setLatestBenchmark] = useState(null);

  const fetchAllData = useCallback(async () => {
    setIsRefreshing(true);
    setNetworkError(null);
    try {
      // 1. Fetch system health/status
      const statusRes = await api.getHealthStatus().catch(() => null);
      if (statusRes) setSystemStatus(statusRes);

      // 2. Fetch agents
      const agentsRes = await api.getAgents({ limit: 100 }).catch(() => []);
      setAgents(agentsRes || []);

      // 3. Fetch workflows
      const workflowsRes = await api.getWorkflows({ limit: 50 }).catch(() => []);
      setWorkflows(workflowsRes || []);

      // 4. Fetch security events
      const securityRes = await api.getSecurityEvents({ limit: 100 }).catch(() => []);
      setSecurityEvents(securityRes || []);

      // 5. Fetch recovery events
      const recoveryRes = await api.getRecoveryEvents({ limit: 100 }).catch(() => []);
      setRecoveryEvents(recoveryRes || []);

      // 6. Fetch telemetry executions
      const telemetryRes = await api.getTelemetryExecutions({ limit: 50 }).catch(() => ({ items: [] }));
      setTelemetryItems(telemetryRes?.items || []);

      // 7. Fetch system metrics
      const metricsRes = await api.getSystemMetrics().catch(() => null);
      if (metricsRes) setSystemMetrics(metricsRes);

      // 8. Fetch latest benchmark
      const benchmarkRes = await api.getLatestBenchmark().catch(() => null);
      if (benchmarkRes) setLatestBenchmark(benchmarkRes);

      // 9. Fetch telemetry transport and stream status
      const streamStatusRes = await api.getStreamStatus().catch(() => null);
      if (streamStatusRes) setStreamTransportInfo(streamStatusRes);
    } catch (err) {
      if (err.isNetworkError) {
        setNetworkError(err.message);
      }
    } finally {
      setIsRefreshing(false);
    }
  }, []);

  // Initial fetch
  useEffect(() => {
    fetchAllData();
  }, [fetchAllData]);

  // Real-Time Telemetry Streaming Subscription (SSE)
  useEffect(() => {
    const unsubscribe = subscribeTelemetryStream(
      (event) => {
        // Prepend new live event to recent events queue (keep max 30)
        setLiveEvents((prev) => [event, ...prev.slice(0, 29)]);

        // Live state synchronization on critical domain events
        if (event.event_type.startsWith("workflow.") || event.event_type.startsWith("task.")) {
          api.getWorkflows({ limit: 50 }).then((wf) => {
            if (wf) setWorkflows(wf);
          }).catch(() => { });
        } else if (event.event_type === "security.alert") {
          api.getSecurityEvents({ limit: 100 }).then((sec) => {
            if (sec) setSecurityEvents(sec);
          }).catch(() => { });
        } else if (event.event_type.startsWith("recovery.")) {
          api.getRecoveryEvents({ limit: 100 }).then((rec) => {
            if (rec) setRecoveryEvents(rec);
          }).catch(() => { });
        } else if (event.event_type === "trust.updated") {
          api.getAgents({ limit: 100 }).then((ag) => {
            if (ag) setAgents(ag);
          }).catch(() => { });
        }
      },
      (err) => {
        console.warn("SSE error encountered:", err);
      },
      (status) => {
        setStreamStatus(status);
      }
    );

    return () => {
      unsubscribe();
    };
  }, []);

  // Periodic Auto-refresh (15 seconds fallback polling)
  useEffect(() => {
    if (!autoRefresh) return;
    const interval = setInterval(() => {
      fetchAllData();
    }, 15000);
    return () => clearInterval(interval);
  }, [autoRefresh, fetchAllData]);

  const counts = {
    agents: agents.length,
    workflows: workflows.length,
    securityAlerts: securityEvents.filter((e) => e.severity === "HIGH" || e.severity === "CRITICAL").length,
  };

  return (
    <div className="app-container">
      <Header
        systemStatus={systemStatus}
        onRefresh={fetchAllData}
        isRefreshing={isRefreshing}
        autoRefresh={autoRefresh}
        setAutoRefresh={setAutoRefresh}
        streamStatus={streamStatus}
      />

      <Navigation
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        counts={counts}
      />

      <main className="main-content">
        {networkError && (
          <div className="alert alert-error">
            <AlertTriangleIcon size={16} />
            <span><strong>Connection Notice:</strong> {networkError}</span>
          </div>
        )}

        {activeTab === "overview" && (
          <OverviewView
            systemStatus={systemStatus}
            workflows={workflows}
            agents={agents}
            securityEvents={securityEvents}
            onNavigateToRunTask={() => setActiveTab("run-task")}
            onNavigateToWorkflow={(wfId) => setActiveTab("workflows")}
            onRefresh={fetchAllData}
          />
        )}

        {activeTab === "run-task" && (
          <RunTaskView
            systemStatus={systemStatus}
            liveEvents={liveEvents}
            onNavigateToWorkflow={(wfId) => setActiveTab("workflows")}
            onRefresh={fetchAllData}
          />
        )}

        {activeTab === "agents" && (
          <AgentRegistryView
            agents={agents}
            loading={isRefreshing && agents.length === 0}
          />
        )}

        {activeTab === "workflows" && (
          <WorkflowMonitorView
            workflows={workflows}
            loading={isRefreshing && workflows.length === 0}
            liveEvents={liveEvents}
            streamStatus={streamStatus}
          />
        )}

        {activeTab === "security" && (
          <SecurityTrustView
            securityEvents={securityEvents}
            recoveryEvents={recoveryEvents}
            loading={isRefreshing && securityEvents.length === 0}
          />
        )}

        {activeTab === "telemetry" && (
          <TelemetryObservabilityView
            telemetryItems={telemetryItems}
            systemMetrics={systemMetrics}
            loading={isRefreshing && telemetryItems.length === 0}
            liveEvents={liveEvents}
            streamStatus={streamStatus}
            streamTransportInfo={streamTransportInfo}
          />
        )}
      </main>
    </div>
  );
}

export default App;
