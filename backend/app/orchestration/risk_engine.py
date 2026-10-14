from abc import ABC, abstractmethod
from typing import List, Optional

from app.models.agent import Agent, AgentSecurityStatus
from app.models.trust import AgentTrustProfile
from app.orchestration.risk_config import RiskConfig, default_risk_config
from app.schemas.risk import RiskAssessmentResponse, RiskFactorBreakdown


class BaseRiskEngine(ABC):
    """Abstract base class for risk evaluation engines."""

    @abstractmethod
    def evaluate_risk(
        self,
        agent: Agent,
        profile: Optional[AgentTrustProfile] = None,
        task_type: Optional[str] = "GENERAL",
        task_complexity: Optional[str] = "LOW",
        workflow_id: Optional[str] = None,
        workflow_step_id: Optional[str] = None,
        observed_latency_ms: Optional[float] = None,
        observed_retry_count: int = 0,
        recent_security_warning: bool = False,
        recent_security_violation: bool = False,
        security_event_count: int = 0,
    ) -> RiskAssessmentResponse:
        """Compute the multi-factor risk assessment for a given candidate agent and task context."""
        pass


class RuleBasedRiskEngine(BaseRiskEngine):
    """Deterministic, explainable rule-based risk evaluation engine."""

    def __init__(self, config: Optional[RiskConfig] = None):
        self.config = config or default_risk_config

    def evaluate_risk(
        self,
        agent: Agent,
        profile: Optional[AgentTrustProfile] = None,
        task_type: Optional[str] = "GENERAL",
        task_complexity: Optional[str] = "LOW",
        workflow_id: Optional[str] = None,
        workflow_step_id: Optional[str] = None,
        observed_latency_ms: Optional[float] = None,
        observed_retry_count: int = 0,
        recent_security_warning: bool = False,
        recent_security_violation: bool = False,
        security_event_count: int = 0,
    ) -> RiskAssessmentResponse:
        """Compute multi-factor normalized risk score and explainable factor breakdown."""
        cfg = self.config
        reasons: List[str] = []

        # 1. Trust Risk Component (1 - T_effective)
        raw_trust = (
            profile.current_score
            if (profile and profile.current_score is not None)
            else (agent.trust_score if agent.trust_score is not None else 0.70)
        )
        confidence = profile.confidence if (profile and profile.confidence is not None) else 0.0
        effective_trust = (raw_trust * confidence) + (0.70 * (1.0 - confidence))
        trust_risk = max(0.0, min(1.0, 1.0 - effective_trust))

        if effective_trust < 0.60:
            reasons.append(f"Low effective trust score ({effective_trust:.2f}) elevates agent risk")
        elif effective_trust >= 0.85:
            reasons.append(f"High effective trust score ({effective_trust:.2f}) provides strong risk mitigation")

        # 2. Security History Risk Component
        sec_status = agent.security_status or AgentSecurityStatus.NORMAL.value
        base_sec_risk = 0.15
        if sec_status == AgentSecurityStatus.TRUSTED.value:
            base_sec_risk = 0.00
        elif sec_status == AgentSecurityStatus.NORMAL.value:
            base_sec_risk = 0.15
        elif sec_status == AgentSecurityStatus.SUSPICIOUS.value:
            base_sec_risk = 0.70
            reasons.append("Agent flagged with SUSPICIOUS security clearance status")
        elif sec_status in [AgentSecurityStatus.COMPROMISED.value, AgentSecurityStatus.BLOCKED.value]:
            base_sec_risk = 1.00
            reasons.append(f"Agent is in critical security state: {sec_status}")

        penalty_sec = 0.0
        if recent_security_warning:
            penalty_sec += cfg.security_warning_risk
            reasons.append("Recent security warning active on this agent")
        if recent_security_violation:
            penalty_sec += cfg.security_violation_risk
            reasons.append("Critical security violation recorded against this agent")
        if security_event_count > 0:
            penalty_sec += min(0.40, security_event_count * 0.10)
            reasons.append(f"Agent has {security_event_count} historical security audit events")

        security_risk = max(0.0, min(1.0, base_sec_risk + penalty_sec))

        # 3. Failure History Risk Component
        tot_tasks = agent.total_tasks if agent.total_tasks is not None else 0
        succ_tasks = agent.successful_tasks if agent.successful_tasks is not None else 0
        failed_tasks = max(0, tot_tasks - succ_tasks)

        if tot_tasks > 0:
            failure_rate = (failed_tasks + 1.0) / (tot_tasks + 2.0)
        else:
            failure_rate = 0.20  # Neutral prior for cold-start

        retry_risk = min(1.0, observed_retry_count * 0.35)
        if observed_retry_count > 0:
            reasons.append(f"Observed {observed_retry_count} task retry attempts in execution sequence")

        failure_risk = max(0.0, min(1.0, 0.65 * failure_rate + 0.35 * retry_risk))
        if failure_rate > 0.40:
            reasons.append(f"Elevated historical failure rate ({failure_rate:.1%}) contributes to risk")

        # 4. Runtime Behavior Risk Component
        eff_latency = observed_latency_ms if observed_latency_ms is not None else (agent.average_latency or 0.0)
        if eff_latency <= 0:
            behavior_risk = 0.05
        elif eff_latency <= cfg.latency_sla_target_ms:
            behavior_risk = 0.10
        elif eff_latency >= cfg.latency_sla_max_ms:
            behavior_risk = 0.90
            reasons.append(
                f"Execution latency ({eff_latency:.1f}ms) exceeds SLA maximum ({cfg.latency_sla_max_ms:.1f}ms)"
            )
        else:
            span = cfg.latency_sla_max_ms - cfg.latency_sla_target_ms
            fraction = (eff_latency - cfg.latency_sla_target_ms) / (span if span > 0 else 1.0)
            behavior_risk = max(0.0, min(1.0, 0.10 + 0.80 * fraction))
            if behavior_risk > 0.50:
                reasons.append(f"Moderate latency degradation ({eff_latency:.1f}ms) observed")

        # 5. Task Sensitivity Risk Component
        domain_key = (task_type or "GENERAL").upper()
        comp_key = (task_complexity or "LOW").upper()

        domain_risk = cfg.task_sensitivity_map.get(domain_key, 0.20)
        complexity_risk = cfg.complexity_risk_map.get(comp_key, 0.10)

        task_risk = max(0.0, min(1.0, 0.55 * domain_risk + 0.45 * complexity_risk))
        if domain_key in ["SECURITY", "CODING"]:
            reasons.append(f"Task domain '{domain_key}' carries higher inherent operational sensitivity")
        if comp_key in ["HIGH", "CRITICAL"]:
            reasons.append(f"Task complexity tier '{comp_key}' requires strict safety boundaries")

        # 6. Composite Weighted Risk Score
        total_risk = (
            (cfg.w_trust * trust_risk)
            + (cfg.w_security * security_risk)
            + (cfg.w_failure * failure_risk)
            + (cfg.w_behavior * behavior_risk)
            + (cfg.w_task * task_risk)
        )
        total_risk = round(max(0.0, min(1.0, total_risk)), 4)
        risk_level = cfg.classify_risk_level(total_risk)

        factors = RiskFactorBreakdown(
            trust_risk=round(trust_risk, 4),
            security_risk=round(security_risk, 4),
            failure_risk=round(failure_risk, 4),
            behavior_risk=round(behavior_risk, 4),
            task_risk=round(task_risk, 4),
        )

        return RiskAssessmentResponse(
            agent_id=agent.id,
            risk_score=total_risk,
            risk_level=risk_level,
            factors=factors,
            reasons=reasons,
            workflow_id=workflow_id,
            workflow_step_id=workflow_step_id,
        )


# Global singleton instance
rule_based_risk_engine = RuleBasedRiskEngine()
