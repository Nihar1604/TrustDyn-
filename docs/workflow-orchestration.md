# Workflow Orchestration Architecture & Execution Planning

This document details the **Workflow Planner**, **DAG Scheduling Engine**, and **Workflow State Machine** implemented in **Day 4** of the **Trust-Aware Dynamic Multi-Agent Orchestration Platform**.

---

## 1. Architectural Workflow

```mermaid
flowchart TD
    Task([Decomposed Subtask DAG]) --> WP["Workflow Planner (DAGWorkflowPlanner)"]
    
    subgraph Planning_Phase ["1. DAG Planning & Batch Scheduling"]
        TopoSort["Kahn's Topological Sorter & Acyclicity Validator"]
        LevelCalc["Topological Depth Level Calculator"]
        BatchGroup["Parallel Execution Batch Grouping"]
        
        WP --> TopoSort
        TopoSort --> LevelCalc
        LevelCalc --> BatchGroup
    end
    
    subgraph Execution_State_Machine ["2. Workflow State Machine"]
        WFState["Workflow (PLANNED -> READY -> RUNNING -> COMPLETED/FAILED)"]
        StepState["WorkflowStep (PENDING -> READY -> RUNNING -> COMPLETED/FAILED/BLOCKED)"]
    end
    
    subgraph Context_Artifact_Propagation ["3. Propagation Engine"]
        ContextEngine["Context Propagation (build_subtask_input_context)"]
        ArtifactStore["Artifact Metadata Aggregator"]
    end
    
    subgraph Future_Integration ["4. Future Phase Hand-Off"]
        ReadySteps["Eligible READY Steps Batch"]
        AgentSelector["Future Agent Selection Engine (Phase 6)"]
        TrustEngine["Future Trust & Risk Engine (Phase 5/9)"]
    end
    
    BatchGroup --> WFState
    WFState --> StepState
    StepState -->|Step Completion| Context_Artifact_Propagation
    Context_Artifact_Propagation -->|Propagated Context| StepState
    StepState --> ReadySteps
    ReadySteps -.-> AgentSelector
    AgentSelector -.-> TrustEngine
```

---

## 2. DAG Scheduling & Topological Level Calculation

The `DAGWorkflowPlanner` computes the maximum dependency depth for each subtask node:

$$\text{Level}(u) = 1 + \max\Big(\big\{\text{Level}(v) \mid v \in \text{Dependencies}(u)\big\} \cup \{0\}\Big)$$

Nodes with the same topological level are grouped into **Parallel Execution Batches**, guaranteeing that all predecessor dependencies are fulfilled before any batch step becomes eligible.

### Example Multi-Domain DAG Execution Plan
```text
                         S1: Requirements & Scope [Batch 1]
                                    /        \
                                   /          \
  S2: Data Processing [Batch 2]                S3: Security Scan [Batch 2]
  (deps: [S1])                                 (deps: [S1])
                                   \          /
                                    \        /
                         S4: Joint Verification [Batch 3]
                         (deps: [S2, S3])
                                        ↓
                       S5: Final Synthesis Deliverable [Batch 4]
                       (deps: [S4])
```

- **Batch 1**: `[S1]` (Root)
- **Batch 2**: `[S2, S3]` (Parallel Execution)
- **Batch 3**: `[S4]` (Join)
- **Batch 4**: `[S5]` (Final)

---

## 3. Workflow & Subtask State Machines

### Workflow State Machine
```mermaid
stateDiagram-v2
    [*] --> PLANNED: Workflow Created
    PLANNED --> RUNNING: Start Workflow
    RUNNING --> PAUSED: Pause
    PAUSED --> RUNNING: Resume
    RUNNING --> COMPLETED: All Steps Succeeded
    RUNNING --> FAILED: Dependency Stalled / Error
    
    PLANNED --> CANCELLED: Cancel
    RUNNING --> CANCELLED: Cancel
    PAUSED --> CANCELLED: Cancel
    
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

### Subtask / WorkflowStep State Machine
```mermaid
stateDiagram-v2
    [*] --> PENDING: Initial Step State
    PENDING --> READY: Dependencies Met (or Root at Start)
    READY --> RUNNING: Step Execution Begins
    RUNNING --> COMPLETED: Execution Succeeds (Results Saved)
    RUNNING --> FAILED: Execution Exception / Error
    
    PENDING --> BLOCKED: Upstream Dependency Failed/Blocked
    READY --> BLOCKED: Upstream Dependency Failed/Blocked
    
    PENDING --> SKIPPED: Workflow Cancelled
    READY --> SKIPPED: Workflow Cancelled
    RUNNING --> SKIPPED: Workflow Cancelled
    
    COMPLETED --> [*]
    FAILED --> [*]
    BLOCKED --> [*]
    SKIPPED --> [*]
```

---

## 4. Context & Artifact Propagation

When a step completes, its `output_context` and generated `artifacts` metadata are persisted in the `workflow_steps` table.

When downstream dependent steps transition to `READY`, the propagation engine (`build_subtask_input_context`) automatically injects upstream results:

```json
{
  "initial_parameter": "value",
  "upstream_results": {
    "S1": {
      "records_processed": 500,
      "schema_valid": true
    },
    "S2": {
      "anomalies_detected": [14, 88]
    }
  },
  "upstream_artifacts": [
    {
      "artifact_id": "art-1",
      "name": "clean_data.parquet"
    }
  ]
}
```

---

## 5. Failure Boundaries & Cascade Blocking

If a step fails (e.g. `S1` fails during data ingestion):
1. Step `S1` transitions to `FAILED`.
2. All downstream steps transitively depending on `S1` (`S2` $\rightarrow$ `S3` $\rightarrow$ `S4`) immediately transition to `BLOCKED`.
3. If no active runnable steps remain in the DAG, the `Workflow` transitions to `FAILED` with a descriptive `failure_reason`.

---

## 6. REST API Reference

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `POST` | `/api/v1/workflows` | Create workflow execution plan for a decomposed task |
| `GET` | `/api/v1/workflows/{workflow_id}` | Retrieve workflow state, current batch, and step details |
| `POST` | `/api/v1/workflows/{workflow_id}/start` | Start workflow execution, marking root subtasks `READY` |
| `POST` | `/api/v1/workflows/{workflow_id}/advance` | Evaluate completed steps and advance newly eligible steps to `READY` |
| `POST` | `/api/v1/workflows/{workflow_id}/pause` | Pause active workflow |
| `POST` | `/api/v1/workflows/{workflow_id}/resume` | Resume paused workflow |
| `POST` | `/api/v1/workflows/{workflow_id}/cancel` | Cancel workflow and mark active steps `SKIPPED` |
| `POST` | `/api/v1/workflows/{workflow_id}/steps/{step_id}/start` | Mark an eligible `READY` step as `RUNNING` |
| `POST` | `/api/v1/workflows/{workflow_id}/steps/{step_id}/complete`| Mark step `COMPLETED` with output context and artifacts |
| `POST` | `/api/v1/workflows/{workflow_id}/steps/{step_id}/fail` | Mark step `FAILED` and cascade `BLOCKED` status to downstream steps |
