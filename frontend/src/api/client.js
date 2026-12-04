/**
 * API client for the Trust-Aware Multi-Agent Orchestration backend.
 * Uses configurable base URL and handles network errors gracefully.
 */

const BASE_URL = import.meta.env.VITE_API_BASE_URL || "";
const API_PREFIX = "/api/v1";

async function request(endpoint, options = {}) {
  const url = `${BASE_URL}${API_PREFIX}${endpoint}`;
  const config = {
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
    ...options,
  };

  try {
    const response = await fetch(url, config);
    if (!response.ok) {
      const errorText = await response.text();
      let errorData;
      try {
        errorData = JSON.parse(errorText);
      } catch {
        errorData = { message: errorText || response.statusText };
      }
      const err = new Error(errorData.detail || errorData.message || `HTTP ${response.status}`);
      err.status = response.status;
      err.data = errorData;
      throw err;
    }
    return await response.json();
  } catch (error) {
    if (error.name === "TypeError" && error.message.includes("fetch")) {
      const netErr = new Error(`Cannot connect to backend server at ${BASE_URL || window.location.origin}. Is the backend running?`);
      netErr.isNetworkError = true;
      throw netErr;
    }
    throw error;
  }
}

export const api = {
  // System Health & Probes
  getHealthStatus: () => request("/health/status"),
  getHealthLiveness: () => request("/health/liveness"),
  getHealthReadiness: () => request("/health/readiness"),

  // Agent Registry
  getAgents: (params = {}) => {
    const query = new URLSearchParams(params).toString();
    return request(`/agents${query ? `?${query}` : ""}`);
  },
  getAvailableAgents: () => request("/agents/available"),
  getAgentById: (id) => request(`/agents/${id}`),

  // Workflow Lifecycle & DAG
  getWorkflows: (params = {}) => {
    const query = new URLSearchParams(params).toString();
    return request(`/workflows${query ? `?${query}` : ""}`);
  },
  getWorkflowById: (id) => request(`/workflows/${id}`),

  // Security & Audit Events
  getSecurityEvents: (params = {}) => {
    const query = new URLSearchParams(params).toString();
    return request(`/security/events${query ? `?${query}` : ""}`);
  },

  // Recovery Audit Trail
  getRecoveryEvents: (params = {}) => {
    const query = new URLSearchParams(params).toString();
    return request(`/recovery/events${query ? `?${query}` : ""}`);
  },

  // Telemetry & Metrics
  getTelemetryExecutions: (params = {}) => {
    const query = new URLSearchParams(params).toString();
    return request(`/telemetry/executions${query ? `?${query}` : ""}`);
  },
  getSystemMetrics: () => request("/telemetry/metrics"),
  getStreamStatus: () => request("/telemetry/stream/status"),

  // Research Evaluation & Benchmarks
  getLatestBenchmark: () => request("/experiments/benchmarks/latest"),
  getStrategyComparison: () => request("/experiments/compare"),
  getStressJobs: () => request("/experiments/stress/jobs"),
  getStressJob: (id) => request(`/experiments/stress/jobs/${id}`),
  triggerStressJob: (data) =>
    request("/experiments/stress/jobs", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // Interactive Task Runner (for live demonstration)
  launchWorkflow: (data) =>
    request("/workflows/launch", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  createTask: (data) =>
    request("/tasks", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  decomposeTask: (taskId) =>
    request(`/tasks/${taskId}/decompose`, {
      method: "POST",
    }),
  createWorkflow: (taskId) =>
    request("/workflows", {
      method: "POST",
      body: JSON.stringify({ task_id: taskId }),
    }),
  startWorkflow: (workflowId) =>
    request(`/workflows/${workflowId}/start`, {
      method: "POST",
    }),
  executeWorkflow: (workflowId, options = {}) =>
    request(`/workflows/${workflowId}/execute`, {
      method: "POST",
      body: JSON.stringify(options),
    }),

  // Telemetry Streaming & Event Bus
  getStreamStatus: () => request("/telemetry/stream/status"),

  // Real-LLM Provider Evaluation
  evaluateProvider: (data) =>
    request("/experiments/eval/provider", {
      method: "POST",
      body: JSON.stringify(data),
    }),
  getProviderEvaluations: () => request("/experiments/eval/provider/results"),
  getAvailableProviders: () => request("/experiments/eval/providers"),
  getRealGroqSummary: () => request("/experiments/real-groq/summary"),
  getRealGroqClaims: () => request("/experiments/real-groq/claims"),
};

/**
 * Connect to backend Server-Sent Events (SSE) telemetry stream with bounded reconnection.
 *
 * @param {Function} onEvent - Callback receiving parsed TelemetryStreamEvent
 * @param {Function} onError - Callback receiving error notification
 * @param {Function} onStatusChange - Callback receiving connection state ('connecting'|'connected'|'reconnecting'|'fallback_polling'|'disconnected')
 * @returns {Function} Cleanup function to close the stream on unmount
 */
export function subscribeTelemetryStream(onEvent, onError, onStatusChange) {
  const url = `${BASE_URL}${API_PREFIX}/telemetry/stream`;
  let eventSource = null;
  let retryCount = 0;
  const maxRetries = 5;
  let isClosed = false;

  function connect() {
    if (isClosed) return;
    try {
      if (onStatusChange) onStatusChange("connecting");
      eventSource = new EventSource(url);

      eventSource.onopen = () => {
        retryCount = 0;
        if (onStatusChange) onStatusChange("connected");
      };

      eventSource.onmessage = (e) => {
        try {
          const parsed = JSON.parse(e.data);
          if (onEvent) onEvent(parsed);
        } catch (err) {
          // Keep-alive comments or raw non-JSON messages ignored
        }
      };

      const eventTypes = [
        "workflow.created",
        "workflow.started",
        "workflow.completed",
        "workflow.failed",
        "workflow.cancelled",
        "task.started",
        "task.completed",
        "task.failed",
        "agent.selected",
        "agent.replaced",
        "trust.updated",
        "security.alert",
        "recovery.started",
        "recovery.completed",
        "experiment.progress",
        "experiment.completed",
      ];

      eventTypes.forEach((evt) => {
        eventSource.addEventListener(evt, (e) => {
          try {
            const parsed = JSON.parse(e.data);
            if (onEvent) onEvent(parsed);
          } catch (err) {
            console.warn(`Failed to parse SSE ${evt}:`, err);
          }
        });
      });

      eventSource.onerror = () => {
        if (eventSource) eventSource.close();
        if (isClosed) return;

        retryCount += 1;
        if (retryCount <= maxRetries) {
          if (onStatusChange) onStatusChange("reconnecting");
          const backoff = Math.min(1000 * Math.pow(1.5, retryCount), 8000);
          setTimeout(connect, backoff);
        } else {
          if (onStatusChange) onStatusChange("fallback_polling");
          if (onError) onError(new Error("SSE connection unavailable; falling back to REST polling."));
        }
      };
    } catch (err) {
      if (onStatusChange) onStatusChange("fallback_polling");
      if (onError) onError(err);
    }
  }

  connect();

  return () => {
    isClosed = true;
    if (eventSource) {
      eventSource.close();
      eventSource = null;
    }
    if (onStatusChange) onStatusChange("disconnected");
  };
}
