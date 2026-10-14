# Bounded Dynamic Agent Provisioning

## 1. Motivation and Problem Definition

Prior to Day 27, when all eligible replacement agents for a required task capability were either suspended, quarantined, or failed, the runtime orchestrator safely halted workflow execution with `NoEligibleAgentException` and transitioned the step to `RecoveryStatus.EXHAUSTED`.

While this prevented infinite retry loops and maintained trust safety, it leftworkflows permanently halted whenever a single transient node failure depleted the local pool.

**Bounded Dynamic Agent Provisioning** extends the recovery subsystem by enabling dynamic provisioning of replacement agents while preserving strict quarantine boundaries, cold-start trust constraints, and bounded recovery limits.

---

## 2. Architecture and Provisioning State Machine

```
[Agent Fails Execution or Security Inspection]
                      |
                      v
[Attempt In-Registry Replacement (RecoveryManager)]
                      |
         (Pool Exhausted: NoEligibleAgentException)
                      v
      +-------------------------------+
      |   Check Provisioning Policy   | ----(Disabled / Over Budget)----> Safe Terminal Halt (EXHAUSTED)
      +-------------------------------+
                      | (Permitted & Budget Available)
                      v
      +-------------------------------+
      | Request Dynamic Provisioning  |
      | (Mock or Docker Backend)      |
      +-------------------------------+
                      |
            +---------+---------+
            |                   |
        (Success)           (Failure / Timeout)
            |                   |
            v                   v
+-----------------------+ +-----------------------+
| Health Check & Verify | | Decommission / Cleanup|
+-----------------------+ +-----------------------+
            |                   |
        (Passed)                v
            |             Safe Terminal Halt (EXHAUSTED)
            v
+-------------------------------+
| Register with Cold-Start Trust|
| (Trust: 0.50, Confidence: 0.2)|
+-------------------------------+
            |
            v
+-------------------------------+
| Verify Step Clearance & Resume|
+-------------------------------+
```

---

## 3. Provisioning Policy and Guardrails (`ProvisioningPolicy`)

Dynamic provisioning is governed by strict bounds:
- **Explicit Opt-in**: Disabled by default (`enabled=False` on the policy or `enable_dynamic_provisioning=False` on the step execution request). Existing baseline tests run without accidental dynamic provisioning.
- **Quota Budgets**: Workflows are strictly limited to at most $2$ dynamic replacements per workflow (`max_provisioned_per_workflow = 2`).
- **Capability Validation**: Provisioning requests must specify valid required capabilities. Requests with empty or unauthorized capabilities are rejected immediately.
- **Cold-Start Trust Enforcement**: Newly provisioned agents are never assigned high trust. They enter the registry with baseline cold-start trust ($0.50$) and confidence ($0.20$).
- **High-Clearance Protection**: Tasks with `security_required=True` mandate high security clearance; cold-start agents ($0.50$) cannot perform sensitive actions until reputation is earned through verified execution.
- **Quarantined Agent Exclusion**: Quarantined, suspended, or compromised agents are never recycled or unquarantined during dynamic provisioning.

---

## 4. Backends: Mock Provisioner vs. Optional Docker Provisioner

### A. Offline Mock Provisioner (`MockAgentProvisioner`)
- **Default for Development & Tests**: Requires 0 Docker daemons, 0 socket mounts, and works 100% offline.
- **Deterministic Fault Injection**: Supports programmatic simulation of backend unavailability (`simulate_unavailable_backend`), network timeout (`simulate_timeout`), provisioning failure (`simulate_failure`), and failed health checks (`simulate_unhealthy`).
- **Registration**: Registers synthetic agents in the active SQLite/PostgreSQL database along with an initial `AgentTrustProfile`.

### B. Optional Containerized Provisioner (`DockerAgentProvisioner`)
- **Strict Opt-in**: Disabled by default (`enabled=False`). Requires explicit configuration.
- **Security Isolation & Allowlist**:
  - Image Allowlist: Only executes pre-approved images (`APPROVED_IMAGES` like `trust-agent-worker:standard`).
  - No Host Volume Mounts: Zero host filesystem or `docker.sock` mounts permitted.
  - Privileged Mode Disabled: Containers run unprivileged with least-privilege networking.
  - Resource Bounds: Hard limits on memory ($512$ MB default) and CPU quota ($0.5$ cores).
- **Graceful Degradation**: If Docker CLI or daemon is unavailable, reports `UNAVAILABLE` status safely without crashing the orchestration loop.

---

## 5. Resilience Test Coverage

The suite in `backend/tests/test_day27_dynamic_provisioning.py` verifies 12 operational scenarios:
1. `test_successful_provisioning_flow`: Provision, register, health-check, and return ready agent.
2. `test_exhausted_pool_with_provisioning_disabled`: Denies provisioning when disabled by policy.
3. `test_provisioning_failure_and_timeout`: Handles synthetic failures and timeouts gracefully.
4. `test_unhealthy_replacement_deprovisioned`: Unhealthy instance automatically cleaned up.
5. `test_capability_mismatch_validation`: Rejects provisioning requests with missing capabilities.
6. `test_duplicate_provisioning_request_policy`: Enforces budget limit across duplicate requests.
7. `test_resource_budget_exhaustion`: Terminates when workflow provisioning budget is exceeded.
8. `test_quarantined_agent_exclusion`: Ensures compromised agents are excluded from replacement.
9. `test_cold_start_trust_clearance_enforcement`: Restricts cold-start agents on sensitive tasks.
10. `test_recovery_retry_limit_enforcement`: Prevents infinite loops via strict retry counters.
11. `test_cleanup_after_failed_provisioning`: Deactivates failed instances cleanly in registry.
12. `test_safe_termination_when_provisioner_unavailable`: Safe terminal termination when backend is offline.
