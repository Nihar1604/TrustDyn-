# Day 27 Implementation Plan: Multi-Stage Semantic Guardrails, Bounded Dynamic Agent Provisioning & Distributed Telemetry

**Date**: October 11, 2026  
**Status**: APPROVED FOR EXECUTION  
**Author**: Antigravity Senior Engineering Team  

---

## 1. Context & Baseline Review

Following the successful completion of the Day 26 audit milestone (486 passing tests, 0 failures, verified Black/isort/Flake8, and clean Vite frontend build), four architectural limitations remain:
1. **Multi-Turn & Distributed Injections**: Adversaries can distribute malicious prompt injection instructions across sequential DAG subtasks (e.g. Subtask 1 extracts schema, Subtask 2 attempts exfiltration) to evade single-step regex patterns.
2. **Candidate Pool Exhaustion Recovery Limit**: The orchestrator terminates truthfully with `FAIL_WORKFLOW` when all eligible replacement agents are quarantined or unavailable, lacking the ability to dynamically provision fresh, verified replacement agents.
3. **Process-Local Telemetry**: `TelemetryEventBus` is confined to a single OS process; horizontal scaling across multiple worker processes requires an optional shared message broker.
4. **Mock vs. Multi-Node Validation**: Most experiments run against deterministic mock agents, and distributed behavior requires structured transport isolation.

### Baseline Quality Invariants:
- Existing 486 tests must continue to pass without regressions.
- Offline-first execution: No mandatory third-party credentials, cloud APIs, live Docker daemons, or live Redis instances.
- Deterministic rule-based security checks must maintain absolute precedence over semantic model decisions.
- Append-only preservation of `docs/journey.md` (lines 1 to 4011 remain strictly untouched).

---

## 2. Architectural Blueprint & Component Design

```
+---------------------------------------------------------------------------------------------------+
|                                     Runtime Orchestrator                                          |
+---------------------------------------------------------------------------------------------------+
       |                                           |                                     |
       v                                           v                                     v
+-------------------------------+   +-------------------------------+   +-------------------------------+
|     Security & Guardrails     |   |   Dynamic Agent Provisioning  |   |     Telemetry Transport       |
+-------------------------------+   +-------------------------------+   +-------------------------------+
| 1. Rule-Based Regex (Layer 1) |   | 1. Provisioning Policy        |   | 1. TelemetryTransport Interface|
|    - Instant blocking         |   |    - Missing capability check |   | 2. MemoryTransport (Default)  |
| 2. Multi-Stage Semantic       |   |    - Budget & deadline check  |   |    - Process-local ring buffer|
|    Guardrail (Layer 2)        |   | 2. MockAgentProvisioner       |   | 3. RedisTransport (Optional)  |
|    - Cross-step context check |   |    - Offline test double      |   |    - Redis Pub/Sub broadcast  |
|    - Split injection detector |   | 3. DockerAgentProvisioner     |   |    - Degraded-mode fallback   |
| 3. Local Model Judge (Opt-in) |   |    - Hardened container spin  |   | 4. SSE Client Stream          |
|    - SLM / Ollama adapter     |   |    - Image allowlist & bounds |   |    - Ring buffer replay       |
|    - Fail-closed on ambiguity |   | 4. Cold-Start Trust Assigner  |   |    - Drop-oldest backpressure |
+-------------------------------+   +-------------------------------+   +-------------------------------+
```

---

## 3. Subsystem Detailed Plans

### Subsystem B: Multi-Stage Semantic Security Guardrails
- **Directory**: `backend/app/orchestration/guardrails/`
- **Modules**:
  - `base.py`: Defines `SemanticGuardrailResult` schema and abstract `BaseSemanticGuardrail`.
  - `multi_stage_analyzer.py`: Concrete `MultiStageSemanticGuardrail` inspecting bounded preceding step contexts:
    - Bounded context window: $k \le 5$ prior steps, max $4,000$ characters.
    - Correlated threat detection: Split prompt injections across steps, information collection followed by exfiltration, and prompt override embedding in agent outputs.
    - Context isolation: Strict workflow attribution preventing cross-workflow prompt contamination.
  - `local_model_guardrail.py`: Optional `LocalModelGuardrail` querying local LLM/SLM judge endpoints via HTTP:
    - Strict $2.0$-second timeout, non-blocking asynchronous execution.
    - Fail-safe fallback: If model is offline, times out, or returns invalid schema, it safely falls back to deterministic rule analysis. Model approval can never override a deterministic block.
- **Integration**: Incorporated directly into `RuntimeSecurityMonitor.inspect_request()`.

### Subsystem C: Bounded Dynamic Agent Provisioning
- **Directory**: `backend/app/orchestration/provisioning/`
- **Modules**:
  - `base.py`: Defines `ProvisioningStatus`, `ProvisioningRequest`, `ProvisioningResult`, and `BaseAgentProvisioner`.
  - `provisioning_policy.py`: Enforces budget ceiling (`max_provisioned_agents_per_workflow = 2`), capability verification, and exclusion of quarantined identities.
  - `mock_provisioner.py`: Deterministic offline mock provisioner capable of simulating success, failure, timeout, and budget exhaustion.
  - `docker_provisioner.py`: Optional container-backed provisioner enabled strictly via `ENABLE_DOCKER_PROVISIONING=True`:
    - Strict image allowlist (e.g. `trust-orchestrator-agent:latest`, `python:3.11-slim`).
    - Enforces non-privileged mode, memory ceiling ($512\text{MB}$), CPU quota ($0.5$ CPU), and no host socket/filesystem mounts.
- **Integration**:
  - `RecoveryManager.decide_strategy()` returns `RecoveryStrategy.PROVISION_REPLACEMENT` when existing candidate pool is exhausted but provisioning budget permits.
  - `RuntimeOrchestrator` triggers provisioner, executes health check, assigns cold-start baseline trust score ($0.50$), and resumes workflow execution.

### Subsystem D: Optional Distributed Telemetry Transport
- **Directory**: `backend/app/services/telemetry_transport.py`
- **Modules**:
  - `BaseTelemetryTransport`: Common contract for publishing, subscribing, and lifecycle management.
  - `MemoryTelemetryTransport`: Bounded in-memory event bus (retained as default).
  - `RedisTelemetryTransport`: Optional Redis Pub/Sub transport:
    - Serializes and broadcasts `TelemetryStreamEvent` over configurable channel (`telemetry:events`).
    - Asynchronous listener routing distributed events into local SSE queues.
    - Degraded-mode resilience: If Redis connection drops, falls back to memory mode without blocking execution loop.
    - Preserves local `Last-Event-ID` ring buffer replay and drop-oldest backpressure.
- **Integration**: Refactored `TelemetryEventBus` to wrap `BaseTelemetryTransport`. Configurable via `TELEMETRY_TRANSPORT` (`memory` vs `redis`).

---

## 4. Test Strategy & Quality Gates

1. **`backend/tests/test_day27_semantic_guardrails.py`**:
   - Direct prompt injection baseline.
   - Paraphrased and obfuscated injections.
   - Distributed split injections across sequential DAG steps.
   - Cross-workflow context isolation (foreign workflow ID rejection).
   - Malicious instruction embedded in agent output payload.
   - Unauthorized tool calls blocked despite benign prompt.
   - Local model judge timeout and malformed response fail-safe handling.
   - Context boundary enforcement (oversized context truncated safely).
   - Legitimate multi-step workflow non-blocking (zero false positives).
   - Memory boundedness under repeated inspections.

2. **`backend/tests/test_day27_dynamic_provisioning.py`**:
   - Successful dynamic provision-and-recover flow.
   - Candidate pool exhaustion with provisioning disabled.
   - Provisioning failure and timeout handling.
   - Unhealthy provisioned agent rejection.
   - Capability mismatch rejection.
   - Duplicate concurrent provisioning request prevention.
   - Workflow provisioning budget exhaustion.
   - Quarantined agent exclusion from provisioning candidate generation.
   - Cold-start trust score assignment and clearance validation.
   - Safe workflow termination upon provisioning failure.

3. **`backend/tests/test_day27_distributed_telemetry.py`**:
   - Event serialization and deserialization integrity.
   - Memory transport backward compatibility.
   - Redis transport publication and subscription via mocked client.
   - Degraded mode fallback when Redis is unreachable.
   - Malformed message rejection without crashing listener.
   - Prevention of publish-subscribe event loops.
   - Subscriber isolation across concurrent queues.
   - Clean shutdown and subscription resource release.

4. **`backend/tests/test_day27_end_to_end_integration.py`**:
   - Complete multi-stage workflow demonstrating DAG decomposition, multi-stage injection interception, dynamic agent provisioning on failure, and live telemetry broadcast.

5. **Full Regression Suite**:
   - Pytest full run ($\ge 516$ passing tests).
   - Flake8 (`--max-line-length=120`), Black (`--check`), isort (`--check-only`).
   - Frontend production build (`npm run build`).

---

## 5. Documentation Deliverables
- `docs/day27_implementation_plan.md` (this document)
- `docs/semantic_guardrails.md`
- `docs/dynamic_agent_provisioning.md`
- `docs/distributed_telemetry.md`
- `docs/day27_validation.md`
- Append `Day 27` entry to `docs/journey.md` with at least 10 Viva Voce Q&As.
