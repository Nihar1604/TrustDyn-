"""Dynamic Trust-Aware Agent Selection Engine.

Implements multi-factor utility ranking, risk evaluation, and eligibility filtering.
"""

from abc import ABC, abstractmethod
from typing import List, Optional, Set, Tuple

from app.core.utils import normalize_capability
from app.models.agent import Agent, AgentAvailability, AgentSecurityStatus, AgentStatus
from app.models.trust import AgentTrustProfile
from app.orchestration.risk_engine import BaseRiskEngine, rule_based_risk_engine
from app.orchestration.selection_config import SelectionConfig, default_selection_config
from app.orchestration.trust_engine import clamp
from app.schemas.selection import (
    AgentCandidateEvaluation,
    AgentSelectionRequest,
    CandidateScoreBreakdown,
)


class BaseAgentSelector(ABC):
    """Abstract interface for agent selection engines."""

    @abstractmethod
    def evaluate_candidate(
        self,
        agent: Agent,
        profile: Optional[AgentTrustProfile],
        request: AgentSelectionRequest,
        config: Optional[SelectionConfig] = None,
    ) -> AgentCandidateEvaluation:
        """Evaluate eligibility and compute multi-factor score for an individual agent."""
        pass

    @abstractmethod
    def rank_candidates(
        self,
        candidates: List[AgentCandidateEvaluation],
    ) -> List[AgentCandidateEvaluation]:
        """Rank evaluated candidate agents according to utility and deterministic tie-breaking rules."""
        pass

    @abstractmethod
    def select_best_agent(
        self,
        ranked_candidates: List[AgentCandidateEvaluation],
    ) -> Tuple[AgentCandidateEvaluation, str]:
        """Select the highest-ranked eligible agent and generate an explainability reason."""
        pass


class DynamicAgentSelector(BaseAgentSelector):
    """Deterministic, explainable multi-factor agent selection engine incorporating trust, capabilities,
    security compliance, risk penalties, historical reliability, latency SLA, and resource efficiency."""

    def __init__(
        self,
        config: Optional[SelectionConfig] = None,
        risk_engine: Optional[BaseRiskEngine] = None,
    ):
        self.config = config or default_selection_config
        self.risk_engine = risk_engine or rule_based_risk_engine

    def evaluate_candidate(
        self,
        agent: Agent,
        profile: Optional[AgentTrustProfile],
        request: AgentSelectionRequest,
        config: Optional[SelectionConfig] = None,
    ) -> AgentCandidateEvaluation:
        """Evaluate a single agent against task constraints and compute its utility breakdown."""
        cfg = config or self.config
        rejection_reasons: List[str] = []

        # 1. Normalize and match capabilities
        agent_caps: Set[str] = set()
        if isinstance(agent.capabilities, list):
            agent_caps = {normalize_capability(c) for c in agent.capabilities}
        elif isinstance(agent.capabilities, dict):
            agent_caps = {normalize_capability(k) for k in agent.capabilities.keys()}

        req_caps: Set[str] = {normalize_capability(c) for c in request.required_capabilities}
        if req_caps:
            matched_caps = agent_caps.intersection(req_caps)
            capability_ratio = len(matched_caps) / len(req_caps)
            if len(matched_caps) == 0:
                missing = req_caps - agent_caps
                rejection_reasons.append(f"Missing required capabilities: {', '.join(sorted(missing))}")
        else:
            capability_ratio = 1.0

        # 1b. Excluded Agent Filter (e.g. for dynamic retry replacement)
        if request.excluded_agent_ids and agent.id in request.excluded_agent_ids:
            rejection_reasons.append(f"Agent '{agent.id}' ({agent.name}) is excluded from selection for this attempt")

        # 2. Lifecycle Status Filter
        if agent.status != AgentStatus.ACTIVE.value:
            rejection_reasons.append(f"Agent lifecycle status is {agent.status} (must be ACTIVE)")

        # 3. Availability Filter
        if agent.availability != AgentAvailability.AVAILABLE.value:
            rejection_reasons.append(f"Agent availability is {agent.availability} (must be AVAILABLE)")

        # 4. Security Status Filter
        if agent.security_status in [
            AgentSecurityStatus.SUSPICIOUS.value,
            AgentSecurityStatus.COMPROMISED.value,
            AgentSecurityStatus.BLOCKED.value,
        ]:
            rejection_reasons.append(f"Agent security status is {agent.security_status} (security risk)")

        task_complexity_upper = (request.task_complexity or "LOW").upper()
        if request.security_required or task_complexity_upper == "CRITICAL":
            if agent.security_status != AgentSecurityStatus.TRUSTED.value:
                rejection_reasons.append(f"Task requires TRUSTED security status (agent has {agent.security_status})")

        # 5. Evaluate Multi-Factor Risk Score
        risk_assessment = self.risk_engine.evaluate_risk(
            agent=agent,
            profile=profile,
            task_type=request.task_type or "GENERAL",
            task_complexity=request.task_complexity or "LOW",
            workflow_id=request.workflow_id,
            workflow_step_id=request.workflow_step_id,
        )
        candidate_risk_score = risk_assessment.risk_score

        # Hard Risk Filter
        if candidate_risk_score >= cfg.max_allowed_risk:
            rejection_reasons.append(
                f"Agent evaluated risk score ({candidate_risk_score:.2f}) "
                f"meets or exceeds critical threshold ({cfg.max_allowed_risk:.2f})"
            )

        # 6. Latency Hard Constraint
        if request.max_latency_ms is not None and request.max_latency_ms > 0:
            if agent.total_tasks > 0 and agent.average_latency > request.max_latency_ms:
                rejection_reasons.append(
                    f"Agent average latency ({agent.average_latency:.1f}ms) "
                    f"exceeds maximum constraint ({request.max_latency_ms:.1f}ms)"
                )

        # 7. Trust Floor Filter
        agent_trust_val = agent.trust_score if agent.trust_score is not None else cfg.cold_start_baseline_trust
        raw_trust = profile.current_score if (profile and profile.current_score is not None) else agent_trust_val
        confidence = profile.confidence if (profile and profile.confidence is not None) else 0.0
        # Confidence-weighted effective trust: T_eff = T * Conf + T_base * (1 - Conf)
        effective_trust = (raw_trust * confidence) + (cfg.cold_start_baseline_trust * (1.0 - confidence))

        if request.min_trust is not None:
            min_trust_req = request.min_trust
        elif task_complexity_upper == "CRITICAL":
            min_trust_req = cfg.min_trust_threshold_critical
        elif task_complexity_upper == "HIGH":
            min_trust_req = cfg.min_trust_threshold_high
        else:
            min_trust_req = cfg.min_trust_threshold_default

        if effective_trust < min_trust_req:
            rejection_reasons.append(
                f"Effective trust score ({effective_trust:.3f}) is below requirement threshold ({min_trust_req:.2f})"
            )

        # Determine eligibility
        is_eligible = len(rejection_reasons) == 0

        # 8. Compute Normalized Component Scores
        succ_tasks = agent.successful_tasks if agent.successful_tasks is not None else 0
        tot_tasks = agent.total_tasks if agent.total_tasks is not None else 0
        success_rate = (succ_tasks + 1.0) / (tot_tasks + 2.0)  # Laplace smoothed

        if agent.security_status == AgentSecurityStatus.TRUSTED.value:
            security_score = 1.0
        elif agent.security_status == AgentSecurityStatus.NORMAL.value:
            security_score = 0.85
        elif agent.security_status == AgentSecurityStatus.SUSPICIOUS.value:
            security_score = 0.30
        else:
            security_score = 0.0

        avg_lat = agent.average_latency if agent.average_latency is not None else 0.0
        if avg_lat <= 0:
            latency_score = 1.0
        elif avg_lat <= cfg.latency_target_ms:
            latency_score = 1.0
        elif avg_lat >= cfg.latency_max_ms:
            latency_score = 0.0
        else:
            latency_score = clamp(
                1.0 - ((avg_lat - cfg.latency_target_ms) / (cfg.latency_max_ms - cfg.latency_target_ms)),
                0.0,
                1.0,
            )

        cost_score = profile.resource_score if (profile and profile.resource_score is not None) else 1.0
        availability_score = 1.0 if agent.availability == AgentAvailability.AVAILABLE.value else 0.0

        # 9. Compute Multi-Factor Utility with Risk Deduction
        risk_penalty = cfg.risk_penalty_weight * candidate_risk_score
        if is_eligible:
            final_utility = (
                cfg.trust_weight * effective_trust
                + cfg.capability_weight * capability_ratio
                + cfg.success_rate_weight * success_rate
                + cfg.security_weight * security_score
                + cfg.latency_weight * latency_score
                + cfg.cost_weight * cost_score
                + cfg.availability_weight * availability_score
                - risk_penalty
            )
            final_utility = clamp(final_utility, 0.0, 1.0)
        else:
            final_utility = None

        breakdown = CandidateScoreBreakdown(
            trust=round(raw_trust, 4),
            trust_confidence=round(confidence, 4),
            effective_trust=round(effective_trust, 4),
            capability=round(capability_ratio, 4),
            success_rate=round(success_rate, 4),
            security=round(security_score, 4),
            latency=round(latency_score, 4),
            cost=round(cost_score, 4),
            availability=round(availability_score, 4),
            risk_score=round(candidate_risk_score, 4),
            risk_penalty=round(risk_penalty, 4),
            final_utility=round(final_utility, 4) if final_utility is not None else 0.0,
        )

        explanation = self._generate_candidate_explanation(
            agent_name=agent.name,
            is_eligible=is_eligible,
            utility=final_utility,
            breakdown=breakdown,
            rejection_reasons=rejection_reasons,
        )

        return AgentCandidateEvaluation(
            agent_id=agent.id,
            agent_name=agent.name,
            agent_type=agent.agent_type,
            eligible=is_eligible,
            utility_score=round(final_utility, 4) if final_utility is not None else None,
            breakdown=breakdown,
            rejection_reasons=rejection_reasons,
            explanation=explanation,
        )

    def rank_candidates(
        self,
        candidates: List[AgentCandidateEvaluation],
    ) -> List[AgentCandidateEvaluation]:
        """Rank candidates with deterministic tie-breaking:
        1. Eligible candidates before ineligible
        2. Utility score (descending)
        3. Security score (descending)
        4. Effective trust (descending)
        5. Trust confidence (descending)
        6. Historical success rate (descending)
        7. Latency score (descending)
        8. Agent ID (lexicographic tie-breaker)
        """

        def sort_key(cand: AgentCandidateEvaluation):
            b = cand.breakdown
            return (
                1 if cand.eligible else 0,
                cand.utility_score if cand.utility_score is not None else -1.0,
                b.security if b else 0.0,
                b.effective_trust if b else 0.0,
                b.trust_confidence if b else 0.0,
                b.success_rate if b else 0.0,
                b.latency if b else 0.0,
                cand.agent_id,  # Deterministic string tie-breaker
            )

        return sorted(candidates, key=sort_key, reverse=True)

    def select_best_agent(
        self,
        ranked_candidates: List[AgentCandidateEvaluation],
    ) -> Tuple[AgentCandidateEvaluation, str]:
        """Select the winning eligible candidate agent and generate a human-readable selection rationale."""
        eligible_candidates = [c for c in ranked_candidates if c.eligible]
        if not eligible_candidates:
            raise ValueError("Cannot select best agent: No eligible candidates available in ranked list")

        best = eligible_candidates[0]
        b = best.breakdown

        reasons = [
            f"Selected '{best.agent_name}' with highest multi-factor utility score ({best.utility_score:.3f}).",
            (
                f"Effective trust: {b.effective_trust:.3f} "
                f"(raw trust: {b.trust:.2f}, confidence: {b.trust_confidence:.2f})."
            ),
            f"Capability match: {b.capability * 100:.0f}%, Historical success rate: {b.success_rate * 100:.1f}%.",
            (
                f"Security status compliance: {b.security:.2f}, "
                f"Risk score: {b.risk_score:.2f} (penalty: -{b.risk_penalty:.3f})."
            ),
            f"Normalized latency: {b.latency:.2f}.",
        ]
        return best, " ".join(reasons)

    def _generate_candidate_explanation(
        self,
        agent_name: str,
        is_eligible: bool,
        utility: Optional[float],
        breakdown: CandidateScoreBreakdown,
        rejection_reasons: List[str],
    ) -> str:
        """Generate human-readable summary of candidate evaluation."""
        if not is_eligible:
            return f"Agent '{agent_name}' rejected: {'; '.join(rejection_reasons)}."
        return (
            f"Agent '{agent_name}' is eligible with utility score {utility:.3f} "
            f"(effective trust={breakdown.effective_trust:.2f}, capability={breakdown.capability:.2f}, "
            f"security={breakdown.security:.2f}, risk={breakdown.risk_score:.2f}, latency={breakdown.latency:.2f})."
        )


agent_selector = DynamicAgentSelector()
dynamic_agent_selector = agent_selector
