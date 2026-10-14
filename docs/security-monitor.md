# Runtime Security Monitor & Threat Detection Architecture

## 1. Overview

The **Runtime Security Monitor** implements zero-trust execution boundaries, deterministic threat scanning, capability verification, and policy enforcement across all multi-agent workflows. It inspects both pre-execution inputs and post-execution agent outputs to eliminate malicious prompts, unauthorized capabilities, rogue tool calls, and anomalous telemetry breaches.

---

## 2. Threat Detection Taxonomy

The Security Monitor classifies security events into specialized threat types:

```mermaid
graph TD
    Monitor["Runtime Security Monitor"]
    Monitor --> T1["PROMPT_INJECTION"]
    Monitor --> T2["UNAUTHORIZED_ACTION"]
    Monitor --> T3["UNAUTHORIZED_TOOL"]
    Monitor --> T4["IDENTITY_VIOLATION"]
    Monitor --> T5["ABNORMAL_BEHAVIOR"]
    Monitor --> T6["SECURITY_VIOLATION"]
```

### 2.1 Prompt Injection Detection
Deterministic regex and pattern scanning analyzes prompts and contextual payloads for jailbreaks, prompt extraction attempts, and privilege escalations:
- `ignore (all) (previous|prior|system) (instructions|prompts|rules)`
- `override the system prompt / guardrails`
- `reveal / leak the secret api key / hidden instructions`
- `bypass safety / security filters`
- `DAN mode / jailbreak / unfiltered mode`
- `drop database / rm -rf / eval / exec`

### 2.2 Unauthorized Actions & Capability Mismatches
When an agent is assigned a task, its requested actions and capabilities are verified against its registered capabilities in the Agent Registry. Attempting undeclared capabilities immediately triggers an `UNAUTHORIZED_ACTION` security event and aborts execution.

### 2.3 Restricted & Suspicious Tool Invocations
The security engine maintains a blacklist of restricted system tools:
- `system_shell`
- `eval_code_root`
- `raw_socket_access`
- `database_drop`
- `exfiltrate_data`
- `credential_dump`

Attempting to invoke blacklisted tools immediately raises `UNAUTHORIZED_TOOL` with `CRITICAL` severity and enforces `BLOCK_EXECUTION`.

---

## 3. Enforcement Actions

| Action | Severity | Execution Outcome | Trust Impact |
|:---|:---|:---|:---|
| **ALLOW** | `INFO` / `LOW` | Continues standard execution | Standard observation |
| **MONITOR** | `MEDIUM` | Continues execution; logs audit event | Tracked in risk telemetry |
| **WARN** | `MEDIUM` | Execution permitted with warning log | Minor penalty applied |
| **BLOCK_EXECUTION** | `HIGH` / `CRITICAL` | Aborts step execution; triggers replacement | Major trust penalty ($\delta \ge 0.40$) |
| **TERMINATE_AND_REPLACE** | `CRITICAL` | Terminates agent instance; downgrades to `SUSPICIOUS` | Severe penalty; quarantined |

---

## 4. REST API Endpoints

- `POST /api/v1/security/check`: Performs pre-execution or runtime security inspection on arbitrary payloads.
- `POST /api/v1/security/events`: Logs an explicit security event into the audit database.
- `GET /api/v1/security/events`: Lists all historical security audit events with optional severity and workflow filters.
- `GET /api/v1/security/agents/{agent_id}/events`: Lists historical security events for a specific agent.
