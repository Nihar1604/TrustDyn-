"""Unified Intelligent Decision & Policy Engine.

Synthesizes Trust, Risk, Adaptive Historical Intelligence, Security, and Operational SLA signals
into explainable, policy-driven orchestration decisions.
"""

from abc import ABC, abstractmethod
from typing import List, Optional, Set

from app.core.utils import normalize_capability
from app.models.adaptive import AgentPerformanceProfile, TrendStatus
from app.models.agent import Agent, AgentAvailability, AgentSecurityStatus, AgentStatus
from app.models.decision import DecisionState, PolicyStatus, ReasonCode
from app.models.security import AgentRiskAssessment
from app.models.trust import AgentTrustProfile
from app.orchestration.decision_config import DecisionConfig, default_decision_config
from app.orchestration.trust_engine import clamp
from app.schemas.decision import (
    CandidateDecisionEvaluation,
    DecisionComponentScores,
    DecisionEvaluationRequest,
    DecisionEvaluationResponse,
)


class BaseDecisionEngine(ABC):
    """Abstract interface defining the contract for Unified Decision Engines."""

    @abstractmethod
    def evaluate_candidate(
        self,
        agent: Agent,
        trust_profile: Optional[AgentTrustProfile],
        risk_assessment: Optional[AgentRiskAssessment],
        performance_profile: Optional[AgentPerformanceProfile],
        request: DecisionEvaluationRequest,
        config: Optional[DecisionConfig] = None,
    ) -> CandidateDecisionEvaluation:
        """Evaluate an individual candidate agent against unified policy and compute component scores."""
        pass

    @abstractmethod
    def rank_candidates(
        self,
        candidates: List[CandidateDecisionEvaluation],
    ) -> List[CandidateDecisionEvaluation]:
        """Rank evaluated candidate agents according to utility and deterministic tie-breaking rules."""
        pass

    @abstractmethod
    def evaluate_orchestration_decision(
        self,
        evaluated_candidates: List[CandidateDecisionEvaluation],
        request: DecisionEvaluationRequest,
        config: Optional[DecisionConfig] = None,
    ) -> DecisionEvaluationResponse:
        """Synthesize evaluated candidates into a final explainable orchestration decision."""
        pass


class UnifiedDecisionEngine(BaseDecisionEngine):
    """Concrete implementation of the Unified Intelligent Decision & Policy Engine."""

    def __init__(self, config: Optional[DecisionConfig] = None):
        self.config = config or default_decision_config

    def evaluate_candidate(
        self,
        agent: Agent,
        trust_profile: Optional[AgentTrustProfile],
        risk_assessment: Optional[AgentRiskAssessment],
        performance_profile: Optional[AgentPerformanceProfile],
        request: DecisionEvaluationRequest,
        config: Optional[DecisionConfig] = None,
    ) -> CandidateDecisionEvaluation:
        """Evaluate an individual candidate agent against unified policy rules and compute utility scores."""
        cfg = config or self.config
        rejection_reasons: List[str] = []
        reason_codes: List[str] = []
        warnings: List[str] = []

        # =========================================================================
        # 1. HARD CONSTRAINTS EVALUATION
        # =========================================================================

        # A. Capability Matching
        agent_caps: Set[str] = set()
        if isinstance(agent.capabilities, list):
            agent_caps = {normalize_capability(c) for c in agent.capabilities}
        elif isinstance(agent.capabilities, dict):
            agent_caps = {normalize_capability(k) for k in agent.capabilities.keys()}

        req_caps: Set[str] = {normalize_capability(c) for c in (request.required_capabilities or [])}
        if req_caps:
            matched_caps = agent_caps.intersection(req_caps)
            capability_ratio = len(matched_caps) / len(req_caps)
            if len(matched_caps) < len(req_caps):
                missing = req_caps - agent_caps
                rejection_reasons.append(f"Missing required capabilities: {', '.join(sorted(missing))}")
                reason_codes.append(ReasonCode.MISSING_CAPABILITY.value)
            else:
                reason_codes.append(ReasonCode.CAPABILITY_MATCH.value)
        else:
            capability_ratio = 1.0
            reason_codes.append(ReasonCode.CAPABILITY_MATCH.value)

        # B. Excluded Agent Filter (e.g. for dynamic retry replacement)
        if request.excluded_agent_ids and agent.id in request.excluded_agent_ids:
            rejection_reasons.append(f"Agent '{agent.id}' ({agent.name}) is excluded from candidate evaluation")
            reason_codes.append(ReasonCode.EXCLUDED_AGENT.value)

        # C. Lifecycle Status Filter
        if agent.status != AgentStatus.ACTIVE.value:
            rejection_reasons.append(f"Agent lifecycle status is {agent.status} (must be ACTIVE)")
            reason_codes.append(ReasonCode.AGENT_INACTIVE.value)

        # D. Availability Status Filter
        if agent.availability != AgentAvailability.AVAILABLE.value:
            rejection_reasons.append(f"Agent availability is {agent.availability} (must be AVAILABLE)")
            reason_codes.append(ReasonCode.AGENT_UNAVAILABLE.value)

        # E. Security Status Filter (Zero-Trust)
        if agent.security_status in [
            AgentSecurityStatus.SUSPICIOUS.value,
            AgentSecurityStatus.COMPROMISED.value,
            AgentSecurityStatus.BLOCKED.value,
        ]:
            rejection_reasons.append(f"Agent security status '{agent.security_status}' violates zero-trust policy")
            reason_codes.append(ReasonCode.SECURITY_POLICY_VIOLATION.value)

        task_complexity_upper = (request.task_complexity or "LOW").upper()
        if request.security_required or task_complexity_upper == "CRITICAL":
            if agent.security_status != AgentSecurityStatus.TRUSTED.value:
                rejection_reasons.append(
                    f"Task requires strict TRUSTED security status (agent has '{agent.security_status}')"
                )
                reason_codes.append(ReasonCode.SECURITY_POLICY_VIOLATION.value)

        # F. Dynamic Risk Filter
        candidate_risk_score = (
            risk_assessment.risk_score
            if risk_assessment
            else (1.0 - (agent.trust_score if agent.trust_score is not None else 0.5))
        )
        if candidate_risk_score >= cfg.max_allowed_risk:
            rejection_reasons.append(
                f"Evaluated risk score ({candidate_risk_score:.2f}) meets or exceeds "
                f"critical threshold ({cfg.max_allowed_risk:.2f})"
            )
            reason_codes.append(ReasonCode.HIGH_RISK.value)
        elif candidate_risk_score <= 0.25:
            reason_codes.append(ReasonCode.LOW_RISK.value)

        # G. Latency Ceiling Constraint
        if request.max_latency_ms is not None and request.max_latency_ms > 0:
            if agent.total_tasks > 0 and agent.average_latency > request.max_latency_ms:
                rejection_reasons.append(
                    f"Agent average latency ({agent.average_latency:.1f}ms) "
                    f"exceeds SLA ceiling ({request.max_latency_ms:.1f}ms)"
                )
                reason_codes.append(ReasonCode.LATENCY_SLA_VIOLATION.value)

        # H. Trust Floor Filter
        agent_trust_val = agent.trust_score if agent.trust_score is not None else cfg.cold_start_prior_score
        raw_trust = (
            trust_profile.current_score
            if (trust_profile and trust_profile.current_score is not None)
            else agent_trust_val
        )
        trust_conf = trust_profile.confidence if (trust_profile and trust_profile.confidence is not None) else 0.0
        effective_trust = (raw_trust * trust_conf) + (cfg.cold_start_prior_score * (1.0 - trust_conf))

        if request.min_trust is not None:
            min_trust_req = request.min_trust
        elif task_complexity_upper == "CRITICAL":
            min_trust_req = cfg.min_trust_critical
        elif task_complexity_upper == "HIGH":
            min_trust_req = cfg.min_trust_high
        else:
            min_trust_req = cfg.min_trust_default

        if effective_trust < min_trust_req:
            rejection_reasons.append(
                f"Effective trust ({effective_trust:.3f}) is below mandatory threshold ({min_trust_req:.2f})"
            )
            reason_codes.append(ReasonCode.TRUST_FLOOR_VIOLATION.value)
        elif effective_trust >= 0.75:
            reason_codes.append(ReasonCode.HIGH_TRUST.value)

        # Determine Eligibility
        is_eligible = len(rejection_reasons) == 0

        # =========================================================================
        # 2. SOFT PREFERENCES & COMPONENT SCORES
        # =========================================================================

        # Adaptive Historical Performance Component
        raw_perf = performance_profile.performance_score if performance_profile else cfg.cold_start_prior_score
        adapt_conf = performance_profile.confidence if performance_profile else 0.0
        effective_perf = (raw_perf * adapt_conf) + (cfg.cold_start_prior_score * (1.0 - adapt_conf))
        if effective_perf >= 0.75:
            reason_codes.append(ReasonCode.HIGH_HISTORICAL_PERFORMANCE.value)

        # Confidence assessment
        if trust_conf < cfg.min_confidence and adapt_conf < cfg.min_confidence:
            reason_codes.append(ReasonCode.LOW_CONFIDENCE.value)

        # Latency Component Score
        avg_lat = agent.average_latency if agent.average_latency is not None else 0.0
        if avg_lat <= 0 or avg_lat <= cfg.latency_target_ms:
            lat_score = 1.0
        elif avg_lat >= cfg.latency_max_ms:
            lat_score = 0.0
        else:
            lat_score = clamp(
                1.0 - ((avg_lat - cfg.latency_target_ms) / (cfg.latency_max_ms - cfg.latency_target_ms)),
                0.0,
                1.0,
            )

        # Resource Efficiency & Availability Components
        resource_score = (
            trust_profile.resource_score if (trust_profile and trust_profile.resource_score is not None) else 1.0
        )
        avail_score = 1.0 if agent.availability == AgentAvailability.AVAILABLE.value else 0.0

        # Degradation Penalty Calculation
        trend_status_val = performance_profile.trend_status if performance_profile else TrendStatus.STABLE.value
        deg_penalty_base = cfg.degradation_penalties.get(trend_status_val, 0.0)
        deg_penalty = cfg.w_degradation * deg_penalty_base
        if trend_status_val in [TrendStatus.DEGRADING.value, TrendStatus.SEVERELY_DEGRADING.value]:
            reason_codes.append(ReasonCode.SEVERE_DEGRADATION.value)

        # Risk Penalty Calculation
        risk_penalty = cfg.w_risk * candidate_risk_score

        # Multi-Factor Utility Calculation
        if is_eligible:
            final_utility = (
                cfg.w_trust * effective_trust
                + cfg.w_performance * effective_perf
                + cfg.w_capability * capability_ratio
                + cfg.w_latency * lat_score
                + cfg.w_resource * resource_score
                + cfg.w_availability * avail_score
                - risk_penalty
                - deg_penalty
            )
            final_utility = clamp(final_utility, 0.0, 1.0)
        else:
            final_utility = None

        component_scores = DecisionComponentScores(
            trust=round(raw_trust, 4),
            trust_confidence=round(trust_conf, 4),
            effective_trust=round(effective_trust, 4),
            historical_performance=round(raw_perf, 4),
            adaptive_confidence=round(adapt_conf, 4),
            effective_performance=round(effective_perf, 4),
            capability_match=round(capability_ratio, 4),
            latency_score=round(lat_score, 4),
            resource_efficiency=round(resource_score, 4),
            availability=round(avail_score, 4),
            risk_score=round(candidate_risk_score, 4),
            risk_penalty=round(risk_penalty, 4),
            degradation_penalty=round(deg_penalty, 4),
            utility_score=round(final_utility, 4) if final_utility is not None else 0.0,
        )

        # =========================================================================
        # 3. DECISION STATE & WARNING CLASSIFICATION
        # =========================================================================
        if not is_eligible:
            decision_state = DecisionState.REJECT.value
            policy_status = PolicyStatus.VIOLATION.value
            explanation = f"Agent '{agent.name}' rejected: {'; '.join(rejection_reasons)}"
        else:
            # Check non-critical operational warnings
            if candidate_risk_score > 0.45:
                warnings.append(f"Elevated operational risk level (Score: {candidate_risk_score:.2f})")
            if trend_status_val in [TrendStatus.DEGRADING.value, TrendStatus.SEVERELY_DEGRADING.value]:
                warnings.append(f"Performance degradation trajectory detected ({trend_status_val})")
            if adapt_conf < 0.25 and trust_conf < 0.25:
                warnings.append("Limited historical observations; decision supported by baseline priors")
            if lat_score < 0.60:
                warnings.append(f"Average latency ({avg_lat:.1f}ms) exceeds optimal SLA target")

            if warnings:
                decision_state = DecisionState.APPROVE_WITH_WARNING.value
                policy_status = PolicyStatus.WARNING.value
                explanation = (
                    f"Agent '{agent.name}' approved with operational warnings (Utility: {final_utility:.3f}): "
                    f"{'; '.join(warnings)}"
                )
            else:
                decision_state = DecisionState.APPROVE.value
                policy_status = PolicyStatus.COMPLIANT.value
                explanation = (
                    f"Agent '{agent.name}' fully compliant with policy (Utility: {final_utility:.3f}, "
                    f"Trust: {effective_trust:.2f}, Risk: {candidate_risk_score:.2f})"
                )

        resolved_agent_id = str(agent.id) if agent.id else (getattr(agent, "name", None) or "mock-agent-id")
        resolved_agent_name = agent.name or "Unnamed Agent"
        resolved_agent_type = agent.agent_type or "GENERAL"

        return CandidateDecisionEvaluation(
            agent_id=resolved_agent_id,
            agent_name=resolved_agent_name,
            agent_type=resolved_agent_type,
            eligible=is_eligible,
            decision_state=decision_state,
            policy_status=policy_status,
            utility_score=round(final_utility, 4) if final_utility is not None else None,
            component_scores=component_scores,
            reason_codes=list(dict.fromkeys(reason_codes)),
            rejection_reasons=rejection_reasons,
            warnings=warnings,
            explanation=explanation,
        )

    def rank_candidates(
        self,
        candidates: List[CandidateDecisionEvaluation],
    ) -> List[CandidateDecisionEvaluation]:
        """Rank eligible candidate agents deterministically by utility score and tie-breakers."""
        eligible_candidates = [c for c in candidates if c.eligible and c.utility_score is not None]

        # Sorting tuple: (utility_score DESC, effective_trust DESC, effective_perf DESC, agent_id ASC)
        eligible_candidates.sort(
            key=lambda c: (
                c.utility_score or 0.0,
                c.component_scores.effective_trust if c.component_scores else 0.0,
                c.component_scores.effective_performance if c.component_scores else 0.0,
            ),
            reverse=True,
        )
        return eligible_candidates

    def evaluate_orchestration_decision(
        self,
        evaluated_candidates: List[CandidateDecisionEvaluation],
        request: DecisionEvaluationRequest,
        config: Optional[DecisionConfig] = None,
    ) -> DecisionEvaluationResponse:
        """Synthesize evaluated candidates into a definitive, explainable orchestration decision."""
        total_count = len(evaluated_candidates)
        eligible_candidates = self.rank_candidates(evaluated_candidates)
        rejected_candidates = [c for c in evaluated_candidates if not c.eligible]
        eligible_count = len(eligible_candidates)

        # Case 1: No eligible candidates passed hard constraints
        if eligible_count == 0:
            all_reasons = []
            all_codes = [ReasonCode.HIGH_RISK.value]
            for rej in rejected_candidates:
                all_reasons.extend(rej.rejection_reasons)
                all_codes.extend(rej.reason_codes)

            return DecisionEvaluationResponse(
                decision=DecisionState.REJECT.value,
                policy_status=PolicyStatus.VIOLATION.value,
                selected_agent_id=None,
                selected_agent_name=None,
                confidence=0.0,
                decision_score=0.0,
                component_scores=None,
                reasons=[f"No eligible candidates available: {'; '.join(all_reasons[:3])}"],
                reason_codes=list(dict.fromkeys(all_codes)),
                warnings=["Workflow cannot proceed without an eligible agent"],
                alternatives=[],
                rejected_candidates=rejected_candidates,
                candidate_count=total_count,
                eligible_count=0,
            )

        # Case 2: Winning candidate selected
        winning_candidate = eligible_candidates[0]
        alternatives = eligible_candidates[1:]

        # Case 3: Deferral check (e.g. Critical task complexity with near-zero sample confidence)
        task_complexity_upper = (request.task_complexity or "LOW").upper()
        overall_conf = (
            (
                winning_candidate.component_scores.trust_confidence
                + winning_candidate.component_scores.adaptive_confidence
            )
            / 2.0
            if winning_candidate.component_scores
            else 0.0
        )
        if task_complexity_upper == "CRITICAL" and overall_conf < 0.15:
            final_decision = DecisionState.DEFER.value
            policy_status = PolicyStatus.WARNING.value
            decision_reasons = [
                f"Critical task complexity requires verified confidence prior to autonomous "
                f"execution (Current confidence: {overall_conf:.2f})"
            ]
        else:
            final_decision = winning_candidate.decision_state
            policy_status = winning_candidate.policy_status
            decision_reasons = [
                f"Selected '{winning_candidate.agent_name}' with utility {winning_candidate.utility_score:.3f} "
                f"(Trust: {winning_candidate.component_scores.effective_trust:.2f}, "
                f"Performance: {winning_candidate.component_scores.effective_performance:.2f}, "
                f"Risk: {winning_candidate.component_scores.risk_score:.2f})"
            ]

        return DecisionEvaluationResponse(
            decision=final_decision,
            policy_status=policy_status,
            selected_agent_id=winning_candidate.agent_id,
            selected_agent_name=winning_candidate.agent_name,
            confidence=round(overall_conf, 4),
            decision_score=winning_candidate.utility_score or 0.0,
            component_scores=winning_candidate.component_scores,
            reasons=decision_reasons,
            reason_codes=winning_candidate.reason_codes,
            warnings=winning_candidate.warnings,
            alternatives=alternatives,
            rejected_candidates=rejected_candidates,
            candidate_count=total_count,
            eligible_count=eligible_count,
        )


default_decision_engine = UnifiedDecisionEngine()
