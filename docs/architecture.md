# Trust-Aware Dynamic Multi-Agent Orchestration Architecture

This document describes the architectural design for the research platform:
**"Trust-Aware Dynamic Multi-Agent Orchestration for Secure, Efficient, and Resilient AI Agent Systems"**

---

## 1. Day 6 Architecture: Dynamic Trust-Aware Agent Selection Engine

```mermaid
graph TD
    Client["User / API Client / Orchestrator"]
    
    subgraph FastAPI_Backend ["FastAPI Backend (app/)"]
        Router["API Router (/api/v1)"]
        HealthAPI["Health Endpoints (/health, /health/db)"]
        AgentAPI["Agent Endpoints (/agents)"]
        TaskAPI["Task Endpoints (/tasks)"]
        WorkflowAPI["Workflow Endpoints (/workflows)"]
        TrustAPI["Trust Endpoints (/trust)"]
        SelectionAPI["Selection Endpoints (/selection)"]
        
        subgraph Selection_Subsystem ["Dynamic Agent Selection Subsystem (Day 6)"]
            SelectionService["AgentSelectionService"]
            AgentSelector["DynamicAgentSelector"]
            SelectionConfig["SelectionConfig (Utility Weights, Policies, & Thresholds)"]
        end
        
        subgraph Trust_Subsystem ["Mathematical Trust Subsystem (Day 5)"]
            TrustService["TrustService"]
            TrustEngine["MathematicalTrustEngine"]
            TrustConfig["TrustConfig (Weights, Decay, Penalties)"]
        end
        
        subgraph Workflow_Subsystem ["Workflow Execution Subsystem (Day 4)"]
            WorkflowService["WorkflowService"]
            WorkflowPlanner["WorkflowPlanner (Topological Batching)"]
            StateMachine["Workflow & Step State Machines"]
            PropagationEngine["Context & Artifact Propagation Engine"]
        end
        
        subgraph Task_Subsystem ["Task Orchestration Subsystem (Day 3)"]
            TaskService["TaskService"]
            TaskAnalyzer["TaskAnalyzer"]
            TaskDecomposer["TaskDecomposer"]
        end
        
        subgraph Agent_Registry ["Agent Registry Subsystem (Day 2)"]
            AgentService["AgentService (Discovery, Lifecycle, Guards)"]
            AgentModels["ORM Model: Agent (agents table)"]
        end
        
        subgraph Execution_Subsystem ["Agent Execution Subsystem (Decoupled)"]
            Factory["AgentFactory / Resolver"]
            BaseAgent["BaseAgent Interface"]
            RA["ResearchAgent"]
            CA["CodingAgent"]
            DA["DataAgent"]
            VA["VerifierAgent"]
            SA["SecurityAgent"]
        end
    end
    
    subgraph Data_Layer ["PostgreSQL Storage Layer"]
        PostgresSelection[("Selection Events Table (agent_selection_events)")]
        PostgresTrust[("Trust Tables (agent_trust_profiles, agent_trust_events)")]
        PostgresWorkflows[("Workflows Tables (workflows, workflow_steps)")]
        PostgresTasks[("Tasks Tables (tasks, subtasks)")]
        PostgresAgents[("Agents Table (agents)")]
    end
    
    Client --> Router
    Router --> HealthAPI
    Router --> AgentAPI
    Router --> TaskAPI
    Router --> WorkflowAPI
    Router --> TrustAPI
    Router --> SelectionAPI
    
    SelectionAPI --> SelectionService
    SelectionService --> AgentSelector
    AgentSelector --> SelectionConfig
    SelectionService --> TrustService
    SelectionService --> PostgresSelection
    SelectionService --> PostgresWorkflows
    
    TrustAPI --> TrustService
    TrustService --> TrustEngine
    TrustEngine --> TrustConfig
    TrustService --> PostgresTrust
    TrustService --> PostgresAgents
    
    WorkflowAPI --> WorkflowService
    WorkflowService --> WorkflowPlanner
    WorkflowService --> StateMachine
    WorkflowService --> PropagationEngine
    WorkflowService --> PostgresWorkflows
    
    TaskAPI --> TaskService
    TaskService --> TaskAnalyzer
    TaskAnalyzer --> TaskDecomposer
    TaskService --> PostgresTasks
    
    AgentAPI --> AgentService
    AgentService --> PostgresAgents
    
    Factory --> BaseAgent
    BaseAgent --> RA
    BaseAgent --> CA
    BaseAgent --> DA
    BaseAgent --> VA
    BaseAgent --> SA
```

---

## 2. Complete Orchestration Architecture (14-Day Sprint Roadmap)

```mermaid
flowchart TD
    User([User Request / Task])
    
    subgraph Planning_Decomposition ["1. Task Decomposition & Planning (Days 3-4)"]
        TA["Task Analyzer (Day 3)"]
        TD["Task Decomposer (Day 3)"]
        WP["Workflow Planner & State Machine (Day 4)"]
    end

    subgraph Trust_Risk_Registry ["2. Trust, Risk & Registry System (Days 2, 5, 6, 9)"]
        AR["Agent Registry (Discovery, Availability, Metadata - Day 2)"]
        TE["Trust Engine (Score Computation, Decay, Audit - Day 5)"]
        RE["Security & Risk Engine (Prompt Guard, Sandboxing - Day 9)"]
        ASE["Agent Selection Engine (Capability Match, Trust Ranking - Day 6)"]
    end

    subgraph Agent_Execution_Pool ["3. Specialized Agent Fleet (Days 2, 10)"]
        RA["Research Agent"]
        CA["Coding Agent"]
        DA["Data Agent"]
        VA["Verifier Agent"]
        SA["Security Agent"]
    end

    subgraph Monitoring_Recovery ["4. Runtime Monitoring & Self-Healing (Days 7-8)"]
        RM["Runtime Monitor (Latency, Tokens, Cost - Day 7)"]
        SM["Security Monitor (Anomalies, Policy Checks - Day 9)"]
        REC["Recovery Manager (Failure Retry, Dynamic Replacement - Day 8)"]
        TU["Trust Update Engine (Feedback & Score Adjustments - Day 5)"]
    end

    User --> TA
    TA --> TD
    TD --> WP
    WP --> ASE
    
    ASE <--> AR
    TE --> ASE
    RE -.-> ASE
    
    ASE --> Agent_Execution_Pool
    Agent_Execution_Pool --> RM
    Agent_Execution_Pool --> SM
    
    RM -->|Failure / Timeout| REC
    SM -->|Suspicious Behavior| REC
    
    REC -->|Re-route Task| ASE
    
    RM -->|Execution Metrics| TU
    SM -->|Security Audit| TU
    TU -->|Update DB| TE
    
    RM -->|Completed Workflow| User
```

---

## 3. Sprint Roadmap & Current Progress

| Sprint Phase | Milestone | Status | Key Features |
| :--- | :--- | :--- | :--- |
| **Day 1** | **Backend Foundation** | **Completed** | FastAPI, PostgreSQL, SQLAlchemy 2.x, Alembic, Health APIs, Initial CRUD, Pytest baseline |
| **Day 2** | **Agent Registry & BaseAgent** | **Completed** | Extended metadata, capability search normalization, availability filter, lifecycle states, heartbeat, `BaseAgent` abstraction, 5 mock agents, `AgentFactory`, seed script |
| **Day 3** | **Task Decomposition Engine** | **Completed** | `TaskAnalyzer` (capability, domain, complexity heuristics), `TaskDecomposer` (Subtask DAG pipelines, parallel branches, Kahn's cycle validation), `Task` & `SubTask` DB models, REST APIs |
| **Day 4** | **Workflow Planning & State Machine** | **Completed** | `WorkflowPlanner` (topological depth, concurrent batch grouping), `Workflow` & `WorkflowStep` ORM models, state machines, context/artifact propagation, failure boundary cascade blocking, REST APIs |
| **Day 5** | **Mathematical Trust Engine** | **Completed** | Multi-factor trust scoring formulation ($T_t = \alpha \cdot T_{t-1} + (1-\alpha) \cdot P_{\text{task}} - \delta$), component metrics, exponential time-decay, sample confidence, audit event trails, REST APIs |
| **Day 6** | **Dynamic Agent Selection** | **Completed** | Multi-factor utility ranking ($U(A) = \sum w_i C_i$), dynamic selection policies (`BALANCED`, `CRITICAL_SECURITY`, `LATENCY_SENSITIVE`, `COST_SENSITIVE`, `RESEARCH_SPECIALIZED`), hard eligibility filtering, deterministic tie-breaking, `WorkflowStep.selected_agent_id` assignment, audit snapshots |
| **Day 7** | **Runtime Execution Attempts** | **Completed** | Step attempt tracking, real-time trust updates, dynamic retry failover |
| **Day 8** | **Risk Engine & Security Monitor** | **Completed** | Multi-factor dynamic risk formula, regex prompt injection screening, tool permission auditing, security events |
| **Day 9** | **Recovery Manager & Replacement** | **Completed** | 10-category failure taxonomy, deterministic recovery strategies, agent replacement, recovery audit events |
| **Day 10** | **Observability & Execution Telemetry**| **Completed** | Execution telemetry ORM, state snapshots, SQL aggregated metrics, monitoring APIs |
| **Day 11** | **Adaptive Learning & Historical Intelligence** | **Completed** | Multidimensional performance profiles, recency decay, degradation detection, recommendation APIs |
| **Day 12** | **Unified Decision & Policy Engine** | **Completed** | Multi-signal synthesis, policy outcomes (`APPROVE`, `APPROVE_WITH_WARNING`, `DEFER`, `REJECT`, `REQUIRE_REPLACEMENT`), reason codes |
| **Day 13** | **Decision Enforcement & Control** | **Completed** | `DecisionEnforcer`, typed runtime actions, closed-loop feedback, decision effectiveness |
| **Day 14** | **Unified Observability & Explainability** | **Completed** | Unified execution traces, 27-event lifecycle timeline, explainability engine, REST APIs |
| **Day 15** | **Experimental Evaluation & Benchmarking** | **Completed** | 5 baseline strategies, Wilson score CIs, composite resilience/security scores, fault injection, H1–H7 empirical verification |
| **Day 16** | **Consensus & Byzantine Fault Tolerance** | **Completed** | Trust-weighted agreement, pairwise agreement matrix, BFT outlier detection, closed-loop trust updates |
| **Day 17** | **CLI Foundation & Interactive Runtime** | **Completed** | 16 subsystems, 10-stage pipeline visualizer, ASCII DAG visualizer, 12-item interactive menu, SQLite fallback |
| **Day 18** | **CLI Hardening & True End-to-End** | **Completed** | Diagnostic health probes across 11 engines, zero-prompt execution, dynamic candidate snapshots, live consensus display |
| **Day 19** | **CLI v1.2 Production Readiness** | **Completed** | Universal `--json` output, system bootstrap `system setup`, non-interactive demos, file export `--output`, 322 tests passing |
| **Day 20** | **Real-Agent Integration & Evaluation Readiness** | **Completed** | Provider abstraction (`BaseLLMProvider`), `RealAgentAdapter`, normalized responses (`AgentExecutionResponse`), zero-secret config, 10 deterministic evaluation benchmarks, computational overhead analyzer, 338 tests passing |
| **Day 21** | **Machine Learning Predictive Intelligence Engine** | **Completed** | 21-feature pre-execution vectorization, zero data leakage, LogisticRegression failure predictor, IsolationForest anomaly detector, RandomForest performance regressor, versioned model registry, non-causal explainability, batch pre-fetching latency optimization (153ms -> 17ms, -88.7%), 365 tests passing |
| **Day 22** | **Reinforcement Learning & Adaptive Policy Refinement** | Planned | Contextual bandits / RL for dynamic utility weights, exploration vs exploitation |

---

## 4. Day 20 Architecture: Provider-Independent Real-Agent Integration

```mermaid
graph TD
    UserTask["User Task / Prompt"]
    
    subgraph Orchestration_Pipeline ["10-Stage Zero-Trust Orchestration Pipeline"]
        TA["1. Task Analyzer & Decomposer"]
        WP["2. Topological Workflow Planner"]
        TE["3. Mathematical Trust Engine"]
        RE["4. Multi-Factor Risk Engine"]
        AS["5. Dynamic Agent Selector"]
        DE["6. Unified Decision Enforcer"]
        SM1["7. Runtime Security Monitor (Pre-Screen)"]
        SM2["8. Runtime Security Monitor (Post-Verification)"]
        TEL["9. Telemetry & Observability Trace Commit"]
        REC["10. Self-Healing Recovery Manager"]
    end
    
    subgraph Agent_Interface_Layer ["Agent Abstraction & Adapter Layer"]
        BaseAgent["BaseAgent (Abstract Interface)"]
        MockFleet["Specialized Mock Fleet (Research, Coding, Data, Verifier, Security)"]
        RealAdapter["RealAgentAdapter (Universal Bridge)"]
    end
    
    subgraph Provider_Subsystem ["Provider-Independent LLM Subsystem"]
        Registry["ProviderRegistry (Factory with Fallback)"]
        BaseProvider["BaseLLMProvider"]
        MockProv["MockProvider (Deterministic Test Double)"]
        OpenAIProv["OpenAICompatibleProvider (Groq, Ollama, DeepSeek, OpenAI)"]
        AnthropicProv["AnthropicProvider (Claude Messages API)"]
    end
    
    UserTask --> TA --> WP --> TE --> RE --> AS --> DE --> SM1
    SM1 --> BaseAgent
    BaseAgent -.-> MockFleet
    BaseAgent -.-> RealAdapter
    
    RealAdapter --> Registry
    Registry --> BaseProvider
    BaseProvider -.-> MockProv
    BaseProvider -.-> OpenAIProv
    BaseProvider -.-> AnthropicProv
    
    RealAdapter -->|Normalized AgentExecutionResponse| SM2
    MockFleet -->|Normalized AgentExecutionResponse| SM2
    SM2 --> TEL
    SM2 -.->|Violation / Failure| REC
    REC -.->|Reschedule / Replace| AS
```

### Architectural Guarantees:
1. **Zero Provider Lock-in**: The core orchestration engine depends strictly on `BaseAgent` and receives `AgentExecutionResponse`. No provider-specific SDK or client leaks into the orchestrator.
2. **Zero-Secret Leakage**: API keys are read solely from environment variables (`LLM_API_KEY`), never persisted, never logged, and masked (`mask_api_key`) in diagnostic commands.
3. **Offline & CI Determinism**: If no provider is configured, the system automatically defaults to `MockProvider` or deterministic mock agents with 0 external API dependencies.
4. **Full Zero-Trust Pipeline Enforcement**: Real agents pass through the identical 10-stage pipeline as mock agents—trust scoring, risk assessment, security scanning, decision enforcer, telemetry, and self-healing recovery are strictly applied to all executions.

---

## 5. Day 21 Architecture: Hybrid Deterministic & ML Advisory Intelligence Engine

```mermaid
graph TD
    subgraph Orchestration_Core ["Authoritative Deterministic Governance Core"]
        HardSecurity["1. Hard Constraint Filter<br/>(Security Status != BLOCKED, Active, Capabilities)"]
        MathTrust["2. Dirichlet-Laplace Mathematical Trust<br/>(T_eff, Beta Confidence, Degradation Penalty)"]
        RiskEngine["3. Multi-Factor Risk Assessment<br/>(System Risk, Capability Risk, Workflow Risk)"]
        DeterministicScore["4. Deterministic Composite Utility Formulation<br/>(U_det = w_t*T + w_p*P + w_c*C + w_a*A - Risk_Pen)"]
        Enforcement["5. Authoritative Policy Enforcer<br/>(APPROVE / APPROVE_WITH_WARNING / REJECT)"]
    end

    subgraph Feature_Engineering ["Strict Zero-Leakage Pre-Execution Feature Extractor"]
        PreFeatures["21-Dimension AgentFeatureVector<br/>• Trust & Risk Pre-Execution Snapshots<br/>• Historical Adaptive Efficiency & Variance<br/>• Task Complexity & Capability Match<br/>• Operational Availability & Retry Context<br/>*(Categorically zero post-execution runtime targets)*"]
    end

    subgraph Advisory_ML_Subsystem ["Advisory Predictive Intelligence Layer (scikit-learn)"]
        subgraph Models ["Active Baseline Model Fleet"]
            FP["Task A: Failure Predictor<br/>LogisticRegression(balanced)<br/>P(fail | x) in [0.0, 1.0]"]
            AD["Task B: Anomaly Detector<br/>IsolationForest(c=0.1)<br/>Outlier Flag & Anomaly Score"]
            PP["Task C: Performance Regressor<br/>RandomForestRegressor(50 trees)<br/>Expected Quality Score in [0.0, 1.0]"]
        end
        Registry["MLModelRegistry (manifest.json & versioned .joblib)"]
        Cache["In-Memory Model Cache (_model_cache)"]
        Explain["MLExplainabilityEngine<br/>(Non-Causal Narrative Attribution)"]
    end

    subgraph Decision_Synthesis ["Advisory Utility Modulation & Synthesis"]
        AdvisoryMod["Advisory Utility Calibration<br/>U_final = U_det modulated by ML Advisory<br/>*(Strictly within bounded safety guardrails)*"]
    end

    HardSecurity -->|Passed Candidates| MathTrust
    MathTrust --> RiskEngine
    RiskEngine --> DeterministicScore
    
    DeterministicScore --> PreFeatures
    PreFeatures --> Cache
    Registry -.->|Load Artifacts| Cache
    Cache --> FP & AD & PP
    
    FP --> Explain
    AD --> Explain
    PP --> Explain
    
    DeterministicScore --> AdvisoryMod
    FP -.->|P_fail Advisory| AdvisoryMod
    PP -.->|Quality Bonus| AdvisoryMod
    Explain -.->|Narrative| AdvisoryMod
    
    AdvisoryMod --> Enforcement
    HardSecurity -.->|Hard Rejection / Security Breach| Enforcement
```

### Architectural Guarantees:
1. **Advisory Non-Authoritative Status**: Machine learning predictions **never** override deterministic security status, trust threshold rejection, or capability validation.
2. **Strict Zero Data Leakage**: All 21 input features are derived strictly from pre-execution state. Current task execution duration, token output, or post-task outcomes are strictly prohibited from the feature space.
3. **Batch Pre-Fetching Database Optimization**: SQLite N+1 roundtrips eliminated by batch pre-fetching trust and performance profiles via SQL `IN` queries (decision engine latency dropped from 153.39ms to 17.28ms, an 88.7% reduction).
4. **Resilient Fail-Safe Operation**: If ML is disabled (`ml_enabled = False`), model files are absent, or an inference exception occurs, the system logs an advisory warning and defaults smoothly to deterministic utility with zero orchestrator downtime.

---

## 6. Day 22 Architecture: Comparative Experimental Evaluation & Research Validation Engine

```mermaid
graph TD
    subgraph Benchmark_Workloads ["18 Standardized Benchmark Workloads (A through R)"]
        CatA["Nominal Execution<br/>(A: Basic, B: Heavy, C: Heterogeneous)"]
        CatB["Adversarial Security<br/>(D: Direct Injection, E: Jailbreak, F: Privilege Escalation)"]
        CatC["Reliability & Faults<br/>(G: Agent Crash, H: Timeout, I: Intermittent Error)"]
        CatD["Capacity & Cascades<br/>(J: Load Spikes, K: Concurrency Saturation, L: Cascading Failure)"]
        CatE["Consensus & Byzantine<br/>(M: Split Quorum, N: Byzantine Deception, O: Sybil Collusion)"]
        CatF["Ablation & Trade-offs<br/>(P: Trust Ablation, Q: Risk Ablation, R: Overhead Profiling)"]
    end

    subgraph Dispatch_Strategies ["6 Formal Dispatch Strategies"]
        S1["1. RANDOM"]
        S2["2. ROUND_ROBIN"]
        S3["3. CAPABILITY_ONLY"]
        S4["4. TRUST_AWARE"]
        S5["5. PROPOSED (Trust + Risk + Cost Utility)"]
        S6["6. ML_ASSISTED (Proposed + ML Advisory)"]
    end

    subgraph Specialized_Runners ["Dedicated Research Benchmark Runners"]
        SecBench["SecurityBenchmarkRunner<br/>(8 Attack Vectors: Injections, Escalation, Evasion)"]
        RecBench["RecoveryBenchmarkRunner<br/>(8 Fault Modes: Timeout, Crash, Exceptions, Retries <= 3)"]
        ConBench["ConsensusBenchmarkRunner<br/>(5 Scenarios: Quorum, Trust-Weighted, BFT Outlier Isolation)"]
        AblBench["AblationStudyRunner<br/>(Configs A through F: Component Sensitivity Breakdown)"]
        ScaBench["ScalabilityBenchmarkRunner<br/>(Workload Steps: 10, 25, 50 Tasks Throughput Scaling)"]
        MLBench["MLBenchmarkRunner<br/>(Tasks A, B, C Accuracy/ROC-AUC/MAE & Governance Notice)"]
        PerfBench["PerformanceBenchmarkRunner<br/>(Stage Latency Breakdown & Day 20 vs Day 21/22 Deltas)"]
    end

    subgraph Statistical_Metrics_Engine ["ExperimentMetricsEngine (20 Primary Metrics)"]
        Stats["Statistical Rigor & Significance<br/>• Wilson Score 95% Confidence Intervals<br/>• Empirical Bootstrap CIs (1000 resamples)<br/>• Two-Proportion Z-Tests (p-values)<br/>• Mann-Whitney U Non-Parametric Latency Tests<br/>• Cohen's d Effect Size Calculations"]
        HypothesisEngine["Hypothesis Testing Framework (H1–H8)<br/>• H1: Task Success Rate Superiority<br/>• H2: Security Violation Mitigation<br/>• H3: Autonomous Fault Recovery Efficiency<br/>• H4: Dynamic Security Adaptability<br/>• H5: Byzantine Consensus Robustness<br/>• H6: ML Predictive Advisory Value<br/>• H7: Bounded Latency Overhead<br/>• H8: Database Pre-Fetch Optimization"]
    end

    subgraph Report_Generation ["Academic Evaluation Report Service"]
        RepMarkdown["18-Section Markdown Academic Report"]
        RepJSON["Structured Evaluation Dashboard JSON"]
        RepCSV["Comparative Metrics CSV Export"]
    end

    Benchmark_Workloads --> Dispatch_Strategies
    Dispatch_Strategies --> Specialized_Runners
    Specialized_Runners --> Statistical_Metrics_Engine
    Statistical_Metrics_Engine --> HypothesisEngine
    HypothesisEngine --> Report_Generation
```

### Architectural Guarantees:
1. **Backward Compatibility & Reproducibility**: All 18 benchmark scenarios are deterministically reproducible with fixed random seeds (`random_seed=42`). Legacy 10-scenario suites remain 100% executable and backwards compatible.
2. **Rigorous Uncertainty Bounds**: All categorical proportions (success rate, security violation rate, recovery rate) are reported alongside Wilson 95% confidence intervals, and continuous latency distributions are accompanied by non-parametric bootstrap intervals.
3. **Data-Driven Hypothesis Outcomes**: Hypotheses H1–H8 are evaluated algorithmically using measured test statistics, reporting outcomes (`SUPPORTED`, `NOT SUPPORTED`, `INCONCLUSIVE`) strictly based on empirical evidence without fabricated conclusions.
4. **Isolated Benchmark Testbeds**: Security, recovery, consensus, ablation, and scalability benchmark suites run in isolated database sessions, guaranteeing zero state bleed between trials.

---

## 14. Deployment Topology & Live Telemetry Dashboard Integration (Day 24)

Day 24 extends the multi-agent system into a containerized, deployable, and demonstrable research prototype. The architecture decouples the persistent storage, backend orchestration engine, and live presentation layers:

```mermaid
graph TD
    subgraph Client_Presentation_Tier ["Presentation & Observation Tier"]
        Browser["Research Client / Faculty Browser"]
        Dashboard["React 18 + Vite Live Dashboard<br/>(Nginx Alpine : Port 3000)<br/>• 6 Telemetry Views<br/>• 15s Periodic Poll<br/>• Sample Pipeline Runner"]
    end

    subgraph Container_Networking ["Bridge Network: trust-net"]
        subgraph Application_Tier ["FastAPI Orchestration Backend"]
            Backend["Uvicorn Server : Port 8000<br/>• Non-Root User (UID 10001)<br/>• Multi-Stage Python 3.11-slim<br/>• Async Background Worker<br/>• Liveness / Readiness Probes"]
            LivenessProbe["/api/v1/health/liveness (Process Alive)"]
            ReadinessProbe["/api/v1/health/readiness (DB Accessible)"]
            StatusProbe["/api/v1/health/status (Fleet & DAG Telemetry)"]
        end

        subgraph Data_Tier ["Persistent Database Tier"]
            Postgres["PostgreSQL 16 Alpine<br/>• Persistent Volume: postgres_data<br/>• Internal Port: 5432<br/>• Host Bind: 127.0.0.1:5432 (optional)"]
        end
    end

    Browser -->|HTTP Port 3000| Dashboard
    Dashboard -->|Reverse Proxy /api/v1/| Backend
    Backend --> LivenessProbe
    Backend --> ReadinessProbe
    Backend --> StatusProbe
    Backend -->|Connection Pool (SQLAlchemy + psycopg)| Postgres
```

### Key Architectural Enhancements
1. **Probe Separation**: Decouples process liveness (`/health/liveness`) from live database readiness (`/health/readiness`), adhering to Kubernetes and Docker health standards.
2. **Non-Blocking Research Stress Jobs**: Asynchronous background worker (`_execute_stress_job`) offloads sustained concurrent workloads (10 to 100 tasks) from normal HTTP request threads, providing non-blocking polling via `POST/GET /experiments/stress/jobs`.
3. **Accessible Live Observability**: React/Vite dashboard provides 6 real-time evaluation views without hardcoded synthetic metrics, preserving strict data lineage from active database sessions.
4. **CI/CD Quality Gates**: Automated GitHub Actions pipelines enforce Black, isort, Flake8, 439 regression tests, PostgreSQL 16 connectivity, and deterministic smoke benchmarks on every pull request.

---

## 15. Real-LLM Evaluation, Live Telemetry Streaming & Research Artifacts (Day 25)

```mermaid
graph TD
    subgraph Client_Tier ["Presentation Tier (Browser)"]
        Dashboard["React Live Dashboard"]
        SSEConn["EventSource Client<br/>/api/v1/telemetry/stream"]
    end

    subgraph Streaming_Telemetry_Subsystem ["Sub-second Telemetry Streaming Subsystem (Day 25)"]
        SSEEndpoint["SSE Streaming Endpoint<br/>GET /api/v1/telemetry/stream"]
        EventBus["TelemetryEventBus (Process-Local In-Memory Bus)<br/>• 150-event Ring Buffer<br/>• Bounded Subscriber Queues (size=100)<br/>• Drop-Oldest Backpressure<br/>• 15s Heartbeat Ping Comments"]
    end

    subgraph LLM_Provider_Subsystem ["Standardized LLM Provider & Evaluation Framework (Day 25)"]
        ProviderEvaluator["ProviderEvaluator Engine"]
        CostTracker["Cost Estimator & Pricing Model<br/>(gpt-4o-mini, llama-3.1-8b-instant, claude-3-5, ollama, mock)"]
        ProviderRegistry["ProviderRegistry Resolver"]
        MockProvider["MockProvider (Deterministic)"]
        GroqProvider["Groq Provider (llama-3.1)"]
        OpenAIProvider["OpenAI Provider (gpt-4o-mini)"]
        OllamaProvider["Ollama Provider (Local)"]
    end

    subgraph Orchestration_Core ["Core Orchestration & Security"]
        RuntimeOrch["RuntimeOrchestrator"]
        WorkflowSvc["WorkflowService"]
        SecMonitor["SecurityMonitor"]
        TrustEngine["TrustEngine"]
        RecoveryMgr["RecoveryManager"]
    end

    subgraph Academic_Dissemination ["Academic Dissemination Artifacts (Day 25)"]
        LatexManuscript["IEEE Manuscript Draft<br/>research/paper/main.tex"]
        BibtexRefs["research/paper/references.bib"]
        TableGen["Programmatic Generator<br/>research/generate_tables.py"]
        Tables["LaTeX Tables: Strategy, Security, Scalability, Provider"]
    end

    RuntimeOrch -->|publish_sync(agent.*, security.*, recovery.*, trust.*)| EventBus
    WorkflowSvc -->|publish_sync(workflow.*, task.*)| EventBus
    EventBus -->|dispatch queue| SSEEndpoint
    SSEEndpoint -->|text/event-stream| SSEConn
    SSEConn -->|Live Updates| Dashboard

    ProviderEvaluator --> ProviderRegistry
    ProviderRegistry --> MockProvider
    ProviderRegistry --> GroqProvider
    ProviderRegistry --> OpenAIProvider
    ProviderRegistry --> OllamaProvider
    ProviderEvaluator --> CostTracker
    ProviderEvaluator -->|publish_sync(experiment.*)| EventBus

    TableGen --> Tables
    Tables --> LatexManuscript
    BibtexRefs --> LatexManuscript
```

### Key Architectural Enhancements
1. **Server-Sent Events (SSE) Live Transport**: Implemented `GET /api/v1/telemetry/stream` using FastAPI `StreamingResponse` over standard HTTP. Eliminates WebSocket handshake overhead while guaranteeing sub-second latency ($< 20$~ms local event delivery).
2. **Bounded Non-Blocking Event Bus**: `TelemetryEventBus` uses a 150-event circular ring buffer for client reconnect replay (`Last-Event-ID`) and bounded subscriber queues with drop-oldest backpressure to eliminate memory leak hazards during disconnections.
3. **Normalized Multi-Provider Evaluation Suite**: `ProviderEvaluator` executes standardized 5-prompt evaluation batteries across Mock, Groq, OpenAI, Ollama, and Anthropic. Enforces timeout ceilings and per-run cost limits (`max_cost_budget_usd`). Unconfigured providers gracefully skip without raising network or unhandled exceptions.
4. **Programmatic Academic Reproducibility**: Automated script (`research/generate_tables.py`) compiles empirical benchmark records into formatted LaTeX tables in `research/paper/tables/` for immediate inclusion in the accompanying IEEE-style research manuscript (`research/paper/main.tex`).

