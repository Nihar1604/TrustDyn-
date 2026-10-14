# Agent Registry & Base Agent Architecture Guide

This document details the **Agent Registry** and **BaseAgent execution architecture** implemented in **Day 2** of the **Trust-Aware Dynamic Multi-Agent Orchestration Platform**.

---

## 1. Architectural Purpose

The Agent Registry acts as the **central, authoritative source of truth** for all autonomous AI agents in the platform.

```mermaid
graph TD
    Client["Client / API Consumer"]
    
    subgraph API_Layer ["API Layer (/api/v1/agents)"]
        Discovery["Discovery & Search (/available, /capability/{cap})"]
        CRUD["Registry CRUD (POST, GET, PATCH)"]
        Lifecycle["Lifecycle Management (/activate, /deactivate, /suspend, /restore)"]
        Health["Telemetry & Heartbeat (/health, /heartbeat)"]
    end
    
    subgraph Service_Layer ["Agent Registry Service (AgentService)"]
        Normalizer["Capability Normalizer"]
        Guard["Security & Trust Guard"]
        LifecycleEngine["Lifecycle State Controller"]
    end
    
    subgraph Database_Layer ["PostgreSQL Storage"]
        AgentModel[("Agent Records (agents table)")]
    end
    
    subgraph Execution_Layer ["Agent Execution Fleet (Decoupled from Registry)"]
        Factory["AgentFactory / Resolver"]
        Base["BaseAgent Abstract Interface"]
        RA["ResearchAgent (mock)"]
        CA["CodingAgent (mock)"]
        DA["DataAgent (mock)"]
        VA["VerifierAgent (mock)"]
        SA["SecurityAgent (mock)"]
    end
    
    Client --> Discovery
    Client --> CRUD
    Client --> Lifecycle
    Client --> Health
    
    Discovery --> Service_Layer
    CRUD --> Service_Layer
    Lifecycle --> Service_Layer
    Health --> Service_Layer
    
    Service_Layer --> AgentModel
    
    Factory --> Base
    Base --> RA
    Base --> CA
    Base --> DA
    Base --> VA
    Base --> SA
```

---

## 2. Separation of Concerns: Registry vs. Execution

A critical architectural principle of this platform is the **strict separation between Registry and Execution**:

| Component | Responsibility | Does NOT Handle |
| :--- | :--- | :--- |
| **Agent Registry** (`AgentService`, `Agent` model) | Metadata storage, capability discovery, availability filtering, lifecycle transitions, heartbeat tracking | Task decomposition, prompt engineering, LLM API calls, task execution |
| **BaseAgent Fleet** (`app/agents/`) | Task execution, prompt synthesis, tool calling, latency logging, result verification | Direct database querying, agent availability routing, trust score persistence |

Later in Phase 4 (Sprint Days 6–7), the **Dynamic Agent Selection Engine** will query the **Agent Registry** to select candidates and invoke them via the **BaseAgent** interface.

---

## 3. Data Model & Lifecycle States

### State Machine Diagram

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Registration (Default)
    ACTIVE --> INACTIVE: Deactivate
    ACTIVE --> SUSPENDED: Suspend
    ACTIVE --> FAILED: Mark Failed (Task failure)
    ACTIVE --> WARNING: Degraded Telemetry
    
    INACTIVE --> ACTIVE: Activate
    SUSPENDED --> ACTIVE: Restore
    FAILED --> ACTIVE: Restore
    
    note right of ACTIVE
        Available for task assignment
        availability = AVAILABLE
    end note
    
    note right of SUSPENDED
        Temporarily quarantined
        availability = UNAVAILABLE
    end note
```

### Security & Trust Protection

- **`trust_score` (0.0 – 1.0)**: Initialized to `0.5` baseline. Read-only through standard client APIs (`PATCH /api/v1/agents/{id}` forbids `trust_score` modification to prevent client spoofing).
- **`security_status` (`TRUSTED`, `NORMAL`, `SUSPICIOUS`, `COMPROMISED`, `BLOCKED`)**: Cannot be modified via standard client updates. Agents marked `BLOCKED` or `COMPROMISED` cannot be activated without explicit administrative restoration (`/restore`).

---

## 4. Capability Normalization

To ensure resilient agent matching, the service normalizes capability queries and storage tokens:
- `"Data Analysis"` $\rightarrow$ `"data_analysis"`
- `"DATA_ANALYSIS"` $\rightarrow$ `"data_analysis"`
- `"data-analysis"` $\rightarrow$ `"data_analysis"`

---

## 5. Benchmark Seed Agent Fleet

| Agent Name | Specialization Type | Primary Capabilities | Initial Seed Trust | Provider / Model |
| :--- | :--- | :--- | :--- | :--- |
| **ResearchAgent** | `research` | `["research", "web_search", "summarization"]` | 0.85 | `mock` / `mock-research-model` |
| **CodingAgent** | `coding` | `["coding", "debugging", "code_generation"]` | 0.82 | `mock` / `mock-coding-model` |
| **DataAgent** | `data` | `["data_analysis", "statistics", "visualization"]` | 0.88 | `mock` / `mock-data-model` |
| **VerifierAgent** | `verifier` | `["verification", "fact_checking", "quality_assurance"]` | 0.93 | `mock` / `mock-verifier-model` |
| **SecurityAgent** | `security` | `["security_analysis", "threat_detection", "risk_analysis"]` | 0.95 | `mock` / `mock-security-model` |

### Running the Seed Script:
```bash
python scripts/seed_agents.py
```
*(Idempotent: Safe to execute repeatedly without generating duplicate agent entries).*
