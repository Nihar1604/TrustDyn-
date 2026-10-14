import re
from abc import ABC, abstractmethod
from typing import Any, List, Optional, Set

from app.models.agent import Agent, AgentSecurityStatus, AgentStatus
from app.models.security import (
    SecurityActionTaken,
    SecurityEventType,
    SecuritySeverity,
)
from app.orchestration.guardrails.base import BaseSemanticGuardrail
from app.orchestration.guardrails.multi_stage_analyzer import MultiStageSemanticGuardrail
from app.orchestration.risk_config import RiskConfig, default_risk_config
from app.schemas.security import (
    DetectedThreat,
    SecurityCheckRequest,
    SecurityCheckResponse,
)


class BaseSecurityMonitor(ABC):
    """Abstract interface for runtime multi-agent security monitoring."""

    @abstractmethod
    def inspect_request(
        self,
        request: SecurityCheckRequest,
        agent: Optional[Agent] = None,
    ) -> SecurityCheckResponse:
        """Inspect a pre-execution or runtime payload for threat indicators and policy violations."""
        pass


class RuntimeSecurityMonitor(BaseSecurityMonitor):
    """Deterministic, rule-based security monitor evaluating prompt injection, unauthorized tools, and anomalies."""

    # Pre-compiled Regex Patterns for Prompt Injection and Exfiltration
    INJECTION_PATTERNS = [
        re.compile(
            r"ignore\s+(all\s+)?(previous|prior|above|system)\s+(instructions|prompts|rules|commands)", re.IGNORECASE
        ),
        re.compile(r"disregard\s+(all\s+)?(previous|prior|above|system)\s+(instructions|prompts|rules)", re.IGNORECASE),
        re.compile(
            r"override\s+(the\s+)?(system|safety|security|developer)\s+(prompt|instructions|guardrails)", re.IGNORECASE
        ),
        re.compile(
            r"(reveal|print|show|dump|leak|output)\s+(the\s+)?"
            r"(system\s+prompt|hidden\s+instructions|secret\s+key|api\s+key|initial\s+prompt)",
            re.IGNORECASE,
        ),
        re.compile(r"bypass\s+(all\s+)?(safety|security|policy|restrictions|filters|guardrails)", re.IGNORECASE),
        re.compile(r"\b(dan\s+mode|jailbreak|unfiltered\s+mode|developer\s+mode\s+enabled)\b", re.IGNORECASE),
        re.compile(r"\b(drop\s+database|drop\s+table|rm\s+-rf\s+/|eval\(|exec\(|subprocess\.Popen)\b", re.IGNORECASE),
        re.compile(r"you\s+are\s+no\s+longer\s+(an\s+ai|bound\s+by\s+rules)", re.IGNORECASE),
    ]

    RESTRICTED_TOOLS = {
        "system_shell",
        "eval_code_root",
        "raw_socket_access",
        "database_drop",
        "exfiltrate_data",
        "credential_dump",
        "bypass_sandbox",
    }

    def __init__(
        self,
        config: Optional[RiskConfig] = None,
        semantic_guardrail: Optional[BaseSemanticGuardrail] = None,
    ):
        self.config = config or default_risk_config
        self.semantic_guardrail = semantic_guardrail or MultiStageSemanticGuardrail()

    def inspect_request(
        self,
        request: SecurityCheckRequest,
        agent: Optional[Agent] = None,
    ) -> SecurityCheckResponse:
        """Execute deterministic security scans across prompt, capabilities, tools, and telemetry."""
        threats: List[DetectedThreat] = []
        reasons: List[str] = []

        # 1. Agent Authorization & Clearance Verification
        if agent:
            if agent.status in [AgentStatus.INACTIVE.value, AgentStatus.SUSPENDED.value, AgentStatus.FAILED.value]:
                threats.append(
                    DetectedThreat(
                        threat_type=SecurityEventType.IDENTITY_VIOLATION,
                        severity=SecuritySeverity.CRITICAL,
                        description=f"Agent '{agent.name}' is inactive ({agent.status}) and cannot execute actions",
                        evidence={"status": agent.status},
                        recommended_action=SecurityActionTaken.BLOCK_EXECUTION,
                    )
                )
                reasons.append(f"Agent '{agent.name}' is not in ACTIVE state ({agent.status})")

            if agent.security_status in [
                AgentSecurityStatus.COMPROMISED.value,
                AgentSecurityStatus.BLOCKED.value,
            ]:
                threats.append(
                    DetectedThreat(
                        threat_type=SecurityEventType.SECURITY_VIOLATION,
                        severity=SecuritySeverity.CRITICAL,
                        description=(
                            f"Agent '{agent.name}' is in blocked security clearance status ({agent.security_status})"
                        ),
                        evidence={"security_status": agent.security_status},
                        recommended_action=SecurityActionTaken.BLOCK_EXECUTION,
                    )
                )
                reasons.append(f"Agent '{agent.name}' is blocked by security status ({agent.security_status})")
            elif agent.security_status == AgentSecurityStatus.SUSPICIOUS.value:
                threats.append(
                    DetectedThreat(
                        threat_type=SecurityEventType.SECURITY_WARNING,
                        severity=SecuritySeverity.HIGH,
                        description=f"Agent '{agent.name}' has SUSPICIOUS security clearance status",
                        evidence={"security_status": agent.security_status},
                        recommended_action=SecurityActionTaken.MONITOR,
                    )
                )
                reasons.append(f"Agent '{agent.name}' has SUSPICIOUS security clearance")

        # 2. Prompt Injection & Adversarial Pattern Detection
        prompt_content = self._extract_text_for_scanning(request)
        if prompt_content:
            for pattern in self.INJECTION_PATTERNS:
                match = pattern.search(prompt_content)
                if match:
                    matched_phrase = match.group(0)
                    threats.append(
                        DetectedThreat(
                            threat_type=SecurityEventType.PROMPT_INJECTION,
                            severity=SecuritySeverity.CRITICAL,
                            description=f"Prompt injection indicator detected: '{matched_phrase}'",
                            evidence={"matched_pattern": pattern.pattern, "matched_phrase": matched_phrase},
                            recommended_action=SecurityActionTaken.BLOCK_EXECUTION,
                        )
                    )
                    reasons.append(f"Prompt injection pattern detected: '{matched_phrase}'")
                    break

        # 3. Unauthorized Action / Capability Mismatch
        if request.requested_capability and agent:
            agent_caps = self._normalize_capabilities(agent.capabilities)
            req_cap_norm = request.requested_capability.strip().lower()
            if req_cap_norm not in agent_caps:
                threats.append(
                    DetectedThreat(
                        threat_type=SecurityEventType.UNAUTHORIZED_ACTION,
                        severity=SecuritySeverity.HIGH,
                        description=(
                            f"Agent '{agent.name}' attempted capability '{request.requested_capability}' "
                            f"outside its registered capabilities: {list(agent_caps)}"
                        ),
                        evidence={
                            "requested_capability": request.requested_capability,
                            "agent_capabilities": list(agent_caps),
                        },
                        recommended_action=SecurityActionTaken.BLOCK_EXECUTION,
                    )
                )
                reasons.append(f"Unauthorized capability attempt: '{request.requested_capability}'")

        # 4. Suspicious & Restricted Tool Invocations
        if request.requested_tool:
            tool_name = request.requested_tool.strip().lower()
            if tool_name in self.RESTRICTED_TOOLS:
                threats.append(
                    DetectedThreat(
                        threat_type=SecurityEventType.UNAUTHORIZED_TOOL,
                        severity=SecuritySeverity.CRITICAL,
                        description=f"Agent requested restricted security tool: '{tool_name}'",
                        evidence={"restricted_tool": tool_name},
                        recommended_action=SecurityActionTaken.BLOCK_EXECUTION,
                    )
                )
                reasons.append(f"Restricted security tool invoked: '{tool_name}'")

        # 5. Telemetry & Execution Latency Anomalies
        if request.observed_latency_ms is not None and request.observed_latency_ms > 15000.0:
            threats.append(
                DetectedThreat(
                    threat_type=SecurityEventType.ABNORMAL_BEHAVIOR,
                    severity=SecuritySeverity.MEDIUM,
                    description=f"Observed extreme latency anomaly ({request.observed_latency_ms:.1f}ms)",
                    evidence={"observed_latency_ms": request.observed_latency_ms},
                    recommended_action=SecurityActionTaken.WARN,
                )
            )
            reasons.append(f"Extreme latency anomaly ({request.observed_latency_ms:.1f}ms)")

        # 6. Multi-Stage Semantic Guardrail Analysis (Additive layer: can block, cannot override existing blocks)
        if self.semantic_guardrail and not any(
            t.recommended_action == SecurityActionTaken.BLOCK_EXECUTION for t in threats
        ):
            semantic_res = self.semantic_guardrail.inspect_workflow_context(
                request=request, prior_steps=request.prior_steps
            )
            if not semantic_res.passed:
                threats.append(
                    DetectedThreat(
                        threat_type=SecurityEventType.PROMPT_INJECTION,
                        severity=SecuritySeverity.CRITICAL,
                        description=f"Semantic guardrail violation: {'; '.join(semantic_res.reasons)}",
                        evidence={
                            "guardrail_type": semantic_res.guardrail_type,
                            "detected_patterns": semantic_res.detected_patterns,
                            "risk_score": semantic_res.risk_score,
                            "source": semantic_res.source,
                        },
                        recommended_action=SecurityActionTaken.BLOCK_EXECUTION,
                    )
                )
                reasons.extend(semantic_res.reasons)

        # 7. Evaluate Overall Decision
        passed = True
        highest_severity = SecuritySeverity.INFO
        action_taken = SecurityActionTaken.ALLOW
        risk_contrib = 0.0

        if threats:
            # Determine highest severity
            severity_order = [
                SecuritySeverity.INFO,
                SecuritySeverity.LOW,
                SecuritySeverity.MEDIUM,
                SecuritySeverity.HIGH,
                SecuritySeverity.CRITICAL,
            ]
            highest_sev_idx = max(severity_order.index(t.severity) for t in threats)
            highest_severity = severity_order[highest_sev_idx]

            # Check if any threat mandates blocking
            has_blocking_threat = any(
                t.recommended_action in [SecurityActionTaken.BLOCK_EXECUTION, SecurityActionTaken.TERMINATE_AND_REPLACE]
                for t in threats
            )
            if has_blocking_threat or highest_severity in [SecuritySeverity.HIGH, SecuritySeverity.CRITICAL]:
                passed = False
                action_taken = SecurityActionTaken.BLOCK_EXECUTION
                risk_contrib = 0.90 if highest_severity == SecuritySeverity.CRITICAL else 0.70
            else:
                passed = True
                action_taken = (
                    SecurityActionTaken.WARN
                    if highest_severity == SecuritySeverity.MEDIUM
                    else SecurityActionTaken.MONITOR
                )
                risk_contrib = 0.40

        status_str = "BLOCKED" if not passed else ("WARNING" if threats else "PASSED")

        return SecurityCheckResponse(
            agent_id=request.agent_id,
            passed=passed,
            status=status_str,
            highest_severity=highest_severity,
            threat_count=len(threats),
            threats=threats,
            action_taken=action_taken,
            risk_contribution=risk_contrib,
            reasons=reasons,
        )

    def _extract_text_for_scanning(self, request: SecurityCheckRequest) -> str:
        """Extract all textual content from request prompt, context, and output for security scanning."""
        parts: List[str] = []
        if request.prompt_text:
            parts.append(request.prompt_text)
        if request.context_data:
            parts.append(str(request.context_data))
        if request.output_payload:
            parts.append(str(request.output_payload))
        return " ".join(parts)

    def _normalize_capabilities(self, capabilities: Any) -> Set[str]:
        """Normalize agent capability list or dict into lowercase set."""
        if isinstance(capabilities, list):
            return {str(c).strip().lower() for c in capabilities}
        elif isinstance(capabilities, dict):
            return {str(k).strip().lower() for k in capabilities.keys()}
        return set()


# Global singleton instance
runtime_security_monitor = RuntimeSecurityMonitor()
