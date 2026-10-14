"""Experimental selection strategies for baseline comparison and research benchmarking."""

import random
from typing import List, Optional, Tuple, Union

from app.core.utils import normalize_capability
from app.models.agent import Agent, AgentAvailability, AgentSecurityStatus, AgentStatus
from app.models.experiment import ExperimentStrategyType
from app.models.trust import AgentTrustProfile
from app.orchestration.agent_selector import (
    BaseAgentSelector,
    DynamicAgentSelector,
    dynamic_agent_selector,
)
from app.orchestration.selection_config import SelectionConfig
from app.schemas.selection import (
    AgentCandidateEvaluation,
    AgentSelectionRequest,
    CandidateScoreBreakdown,
)


class RandomSelectionStrategy(BaseAgentSelector):
    """Deterministic pseudo-random agent selection strategy for establishing baseline comparison.

    Uses a seeded pseudo-random generator to ensure exact reproducibility across experiment runs.
    """

    def __init__(self, seed: int = 42):
        self.seed = seed
        self._rng = random.Random(seed)

    def evaluate_candidate(
        self,
        agent: Agent,
        profile: Optional[AgentTrustProfile],
        request: AgentSelectionRequest,
        config: Optional[SelectionConfig] = None,
    ) -> AgentCandidateEvaluation:
        # Eligibility: must not be excluded or hard-blocked/failed
        is_excluded = bool(request.excluded_agent_ids and agent.id in request.excluded_agent_ids)
        is_hard_blocked = agent.security_status == AgentSecurityStatus.BLOCKED.value
        is_failed = agent.status == AgentStatus.FAILED.value

        eligible = not (is_excluded or is_hard_blocked or is_failed)
        rejection_reasons = []
        if is_excluded:
            rejection_reasons.append(f"Agent '{agent.id}' is in excluded recovery list")
        if is_hard_blocked:
            rejection_reasons.append("Agent security status is BLOCKED")
        if is_failed:
            rejection_reasons.append("Agent status is FAILED")

        random_score = round(self._rng.random(), 4)
        breakdown = CandidateScoreBreakdown(
            trust=0.5,
            trust_confidence=0.5,
            effective_trust=0.5,
            capability=1.0 if eligible else 0.0,
            success_rate=0.5,
            security=0.5,
            latency=0.5,
            cost=0.5,
            availability=1.0 if eligible else 0.0,
            risk_score=0.1,
            risk_penalty=0.0,
            final_utility=random_score if eligible else 0.0,
        )

        return AgentCandidateEvaluation(
            agent_id=agent.id,
            agent_name=agent.name,
            agent_type=agent.agent_type or "RESEARCH",
            eligible=eligible,
            utility_score=random_score if eligible else None,
            breakdown=breakdown,
            rejection_reasons=rejection_reasons,
            explanation=f"Random selection candidate evaluation (score={random_score:.4f})",
        )

    def rank_candidates(
        self,
        candidates: List[AgentCandidateEvaluation],
    ) -> List[AgentCandidateEvaluation]:
        eligible = [c for c in candidates if c.eligible]
        ineligible = [c for c in candidates if not c.eligible]

        # Shuffle eligible candidates using the deterministic RNG
        shuffled = list(eligible)
        self._rng.shuffle(shuffled)
        return shuffled + ineligible

    def select_best_agent(
        self,
        ranked_candidates: List[AgentCandidateEvaluation],
    ) -> Tuple[AgentCandidateEvaluation, str]:
        eligible = [c for c in ranked_candidates if c.eligible]
        if not eligible:
            raise ValueError("No eligible agents available for random selection")

        selected = eligible[0]
        reason = (
            f"RandomSelectionStrategy: Selected agent '{selected.agent_name}' ({selected.agent_id}) "
            f"via deterministic pseudo-random choice (seed={self.seed})"
        )
        return selected, reason


class RoundRobinSelectionStrategy(BaseAgentSelector):
    """Cyclic Round-Robin selection strategy dispatching sequentially across eligible agents."""

    def __init__(self, starting_index: int = 0):
        self._index = starting_index

    def evaluate_candidate(
        self,
        agent: Agent,
        profile: Optional[AgentTrustProfile],
        request: AgentSelectionRequest,
        config: Optional[SelectionConfig] = None,
    ) -> AgentCandidateEvaluation:
        is_excluded = bool(request.excluded_agent_ids and agent.id in request.excluded_agent_ids)
        is_blocked = agent.security_status == AgentSecurityStatus.BLOCKED.value
        is_inactive = agent.status != AgentStatus.ACTIVE.value

        eligible = not (is_excluded or is_blocked or is_inactive)
        rejection_reasons = []
        if is_excluded:
            rejection_reasons.append(f"Agent '{agent.id}' is excluded")
        if is_blocked:
            rejection_reasons.append("Agent is BLOCKED")
        if is_inactive:
            rejection_reasons.append(f"Agent status is {agent.status}")

        breakdown = CandidateScoreBreakdown(
            trust=0.5,
            trust_confidence=0.5,
            effective_trust=0.5,
            capability=1.0 if eligible else 0.0,
            success_rate=0.5,
            security=0.5,
            latency=0.5,
            cost=0.5,
            availability=1.0 if eligible else 0.0,
            risk_score=0.1,
            risk_penalty=0.0,
            final_utility=0.5 if eligible else 0.0,
        )

        return AgentCandidateEvaluation(
            agent_id=agent.id,
            agent_name=agent.name,
            agent_type=agent.agent_type or "RESEARCH",
            eligible=eligible,
            utility_score=0.5 if eligible else None,
            breakdown=breakdown,
            rejection_reasons=rejection_reasons,
            explanation="Round-robin turn evaluation",
        )

    def rank_candidates(
        self,
        candidates: List[AgentCandidateEvaluation],
    ) -> List[AgentCandidateEvaluation]:
        # Stable deterministic sort by agent_id
        eligible = sorted([c for c in candidates if c.eligible], key=lambda c: c.agent_id)
        ineligible = [c for c in candidates if not c.eligible]
        return eligible + ineligible

    def select_best_agent(
        self,
        ranked_candidates: List[AgentCandidateEvaluation],
    ) -> Tuple[AgentCandidateEvaluation, str]:
        eligible = [c for c in ranked_candidates if c.eligible]
        if not eligible:
            raise ValueError("No eligible agents available for round-robin selection")

        selected_idx = self._index % len(eligible)
        selected = eligible[selected_idx]
        self._index += 1

        reason = (
            f"RoundRobinSelectionStrategy: Selected agent '{selected.agent_name}' ({selected.agent_id}) "
            f"at cyclic turn {selected_idx} of {len(eligible)}"
        )
        return selected, reason


class CapabilityOnlySelectionStrategy(BaseAgentSelector):
    """Capability-Only baseline matching required capabilities without considering trust, risk, or adaptive scores."""

    def evaluate_candidate(
        self,
        agent: Agent,
        profile: Optional[AgentTrustProfile],
        request: AgentSelectionRequest,
        config: Optional[SelectionConfig] = None,
    ) -> AgentCandidateEvaluation:
        is_excluded = bool(request.excluded_agent_ids and agent.id in request.excluded_agent_ids)
        is_blocked = agent.security_status == AgentSecurityStatus.BLOCKED.value
        is_unavailable = agent.availability == AgentAvailability.UNAVAILABLE.value

        # Check capability match
        req_caps = set(normalize_capability(c) for c in (request.required_capabilities or []))
        agent_caps = set(normalize_capability(c) for c in (agent.capabilities or []))
        missing_caps = req_caps - agent_caps

        eligible = not (is_excluded or is_blocked or is_unavailable or missing_caps)
        rejection_reasons = []
        if is_excluded:
            rejection_reasons.append("Agent is excluded from recovery attempt")
        if is_blocked:
            rejection_reasons.append("Agent is BLOCKED")
        if is_unavailable:
            rejection_reasons.append("Agent is UNAVAILABLE")
        if missing_caps:
            rejection_reasons.append(f"Missing required capabilities: {sorted(list(missing_caps))}")

        cap_match_ratio = 1.0 - (len(missing_caps) / max(len(req_caps), 1)) if req_caps else 1.0

        breakdown = CandidateScoreBreakdown(
            trust=0.5,
            trust_confidence=0.5,
            effective_trust=0.5,
            capability=round(cap_match_ratio, 4),
            success_rate=0.5,
            security=0.5,
            latency=0.5,
            cost=0.5,
            availability=1.0 if not is_unavailable else 0.0,
            risk_score=0.1,
            risk_penalty=0.0,
            final_utility=round(cap_match_ratio, 4) if eligible else 0.0,
        )

        return AgentCandidateEvaluation(
            agent_id=agent.id,
            agent_name=agent.name,
            agent_type=agent.agent_type or "RESEARCH",
            eligible=eligible,
            utility_score=round(cap_match_ratio, 4) if eligible else None,
            breakdown=breakdown,
            rejection_reasons=rejection_reasons,
            explanation=f"Capability match ratio {cap_match_ratio:.2f}",
        )

    def rank_candidates(
        self,
        candidates: List[AgentCandidateEvaluation],
    ) -> List[AgentCandidateEvaluation]:
        eligible = [c for c in candidates if c.eligible]
        ineligible = [c for c in candidates if not c.eligible]
        eligible_sorted = sorted(
            eligible,
            key=lambda c: (-c.utility_score if c.utility_score is not None else 0.0, c.agent_id),
        )
        return eligible_sorted + ineligible

    def select_best_agent(
        self,
        ranked_candidates: List[AgentCandidateEvaluation],
    ) -> Tuple[AgentCandidateEvaluation, str]:
        eligible = [c for c in ranked_candidates if c.eligible]
        if not eligible:
            raise ValueError("No eligible agents matching required capabilities")

        selected = eligible[0]
        reason = (
            f"CapabilityOnlySelectionStrategy: Selected agent '{selected.agent_name}' ({selected.agent_id}) "
            f"satisfying capabilities (trust, risk, and adaptive metrics ignored)"
        )
        return selected, reason


class TrustAwareSelectionStrategy(BaseAgentSelector):
    """Trust-Aware baseline selecting agents strictly by Bayesian Laplace effective trust score ($T_{eff}$)."""

    def evaluate_candidate(
        self,
        agent: Agent,
        profile: Optional[AgentTrustProfile],
        request: AgentSelectionRequest,
        config: Optional[SelectionConfig] = None,
    ) -> AgentCandidateEvaluation:
        is_excluded = bool(request.excluded_agent_ids and agent.id in request.excluded_agent_ids)
        is_blocked = agent.security_status == AgentSecurityStatus.BLOCKED.value

        req_caps = set(normalize_capability(c) for c in (request.required_capabilities or []))
        agent_caps = set(normalize_capability(c) for c in (agent.capabilities or []))
        missing_caps = req_caps - agent_caps

        eligible = not (is_excluded or is_blocked or missing_caps)
        rejection_reasons = []
        if is_excluded:
            rejection_reasons.append("Agent is excluded")
        if is_blocked:
            rejection_reasons.append("Agent is BLOCKED")
        if missing_caps:
            rejection_reasons.append(f"Missing capabilities: {sorted(list(missing_caps))}")

        effective_trust = 0.5
        if profile and profile.current_score is not None:
            effective_trust = float(profile.current_score)
        elif agent.trust_score is not None:
            effective_trust = float(agent.trust_score)

        breakdown = CandidateScoreBreakdown(
            trust=round(effective_trust, 4),
            trust_confidence=1.0,
            effective_trust=round(effective_trust, 4),
            capability=1.0 if not missing_caps else 0.0,
            success_rate=0.5,
            security=0.5,
            latency=0.5,
            cost=0.5,
            availability=1.0,
            risk_score=0.1,
            risk_penalty=0.0,
            final_utility=round(effective_trust, 4) if eligible else 0.0,
        )

        return AgentCandidateEvaluation(
            agent_id=agent.id,
            agent_name=agent.name,
            agent_type=agent.agent_type or "RESEARCH",
            eligible=eligible,
            utility_score=round(effective_trust, 4) if eligible else None,
            breakdown=breakdown,
            rejection_reasons=rejection_reasons,
            explanation=f"Effective trust evaluation: {effective_trust:.3f}",
        )

    def rank_candidates(
        self,
        candidates: List[AgentCandidateEvaluation],
    ) -> List[AgentCandidateEvaluation]:
        eligible = [c for c in candidates if c.eligible]
        ineligible = [c for c in candidates if not c.eligible]
        eligible_sorted = sorted(
            eligible,
            key=lambda c: (-c.utility_score if c.utility_score is not None else 0.0, c.agent_id),
        )
        return eligible_sorted + ineligible

    def select_best_agent(
        self,
        ranked_candidates: List[AgentCandidateEvaluation],
    ) -> Tuple[AgentCandidateEvaluation, str]:
        eligible = [c for c in ranked_candidates if c.eligible]
        if not eligible:
            raise ValueError("No eligible agents found for trust-aware selection")

        selected = eligible[0]
        score_val = selected.utility_score if selected.utility_score is not None else 0.0
        reason = (
            f"TrustAwareSelectionStrategy: Selected agent '{selected.agent_name}' ({selected.agent_id}) "
            f"with effective trust score {score_val:.3f}"
        )
        return selected, reason


class ProposedOrchestrationStrategy(BaseAgentSelector):
    """Proposed Research Strategy delegating directly to the full DynamicAgentSelector incorporating multi-factor
    utility, zero-trust security clearance, risk penalties, SLA compliance, and deterministic tie-breaking."""

    def __init__(self, selector: Optional[DynamicAgentSelector] = None):
        self._selector = selector or dynamic_agent_selector

    def evaluate_candidate(
        self,
        agent: Agent,
        profile: Optional[AgentTrustProfile],
        request: AgentSelectionRequest,
        config: Optional[SelectionConfig] = None,
    ) -> AgentCandidateEvaluation:
        return self._selector.evaluate_candidate(
            agent=agent,
            profile=profile,
            request=request,
            config=config,
        )

    def rank_candidates(
        self,
        candidates: List[AgentCandidateEvaluation],
    ) -> List[AgentCandidateEvaluation]:
        return self._selector.rank_candidates(candidates)

    def select_best_agent(
        self,
        ranked_candidates: List[AgentCandidateEvaluation],
    ) -> Tuple[AgentCandidateEvaluation, str]:
        return self._selector.select_best_agent(ranked_candidates)


class MLAssistedOrchestrationStrategy(BaseAgentSelector):
    """Hybrid Strategy combining proposed multi-factor deterministic governance with advisory ML predictions.

    Maintains authoritative zero-trust filtering, risk penalties, and capability boundaries while modulating
    candidate ranking utility based on predictive failure and performance estimates.
    """

    def __init__(self, selector: Optional[DynamicAgentSelector] = None):
        self._selector = selector or dynamic_agent_selector

    def evaluate_candidate(
        self,
        agent: Agent,
        profile: Optional[AgentTrustProfile],
        request: AgentSelectionRequest,
        config: Optional[SelectionConfig] = None,
    ) -> AgentCandidateEvaluation:
        # Base proposed evaluation enforces all hard constraints and baseline utility
        base_eval = self._selector.evaluate_candidate(
            agent=agent,
            profile=profile,
            request=request,
            config=config,
        )
        if not base_eval.eligible or base_eval.utility_score is None:
            return base_eval

        # Advisory ML inference
        try:
            from app.ml.prediction_service import default_prediction_service

            task_ctx = {
                "complexity": getattr(request, "task_complexity", "MEDIUM"),
                "task_type": getattr(request, "task_type", "GENERAL"),
                "trust_score": profile.trust_score if profile else 0.5,
            }
            pred_fail = default_prediction_service.predict_failure(
                agent_id=agent.id,
                task_context=task_ctx,
            )
            pred_perf = default_prediction_service.predict_performance(
                agent_id=agent.id,
                task_context=task_ctx,
            )

            adj_utility = float(base_eval.utility_score)
            advisory_notes = []

            # Modulate utility with bounded advisory weights
            if pred_fail.status == "SUCCESS" and pred_fail.prediction is not None:
                fail_p = float(pred_fail.prediction)
                if fail_p > 0.60:
                    penalty = 0.20 * (fail_p - 0.60) / 0.40
                    adj_utility = max(0.01, adj_utility - penalty)
                    advisory_notes.append(f"ML failure risk P={fail_p:.2f} (-{penalty:.3f})")

            if pred_perf.status == "SUCCESS" and pred_perf.prediction is not None:
                perf_s = float(pred_perf.prediction)
                if perf_s > 0.70:
                    bonus = 0.10 * (perf_s - 0.70) / 0.30
                    adj_utility = min(1.0, adj_utility + bonus)
                    advisory_notes.append(f"ML performance bonus S={perf_s:.2f} (+{bonus:.3f})")

            base_eval.utility_score = round(adj_utility, 4)
            if advisory_notes:
                base_eval.explanation += f" [Advisory: {', '.join(advisory_notes)}]"
        except Exception:
            # Safe fallback: preserve base utility unchanged
            pass

        return base_eval

    def rank_candidates(
        self,
        candidates: List[AgentCandidateEvaluation],
    ) -> List[AgentCandidateEvaluation]:
        return self._selector.rank_candidates(candidates)

    def select_best_agent(
        self,
        ranked_candidates: List[AgentCandidateEvaluation],
    ) -> Tuple[AgentCandidateEvaluation, str]:
        best_agent, reason = self._selector.select_best_agent(ranked_candidates)
        return best_agent, f"MLAssistedOrchestrationStrategy: {reason}"


def create_strategy(
    strategy_type: Union[str, ExperimentStrategyType],
    seed: int = 42,
) -> BaseAgentSelector:
    """Factory creating an evaluation strategy instance configured for benchmarking."""
    key = str(strategy_type).upper()
    if "RANDOM" in key:
        return RandomSelectionStrategy(seed=seed)
    elif "ROUND_ROBIN" in key or "ROUNDROBIN" in key:
        return RoundRobinSelectionStrategy(starting_index=0)
    elif "CAPABILITY" in key:
        return CapabilityOnlySelectionStrategy()
    elif "TRUST" in key and "PROPOSED" not in key and "ML" not in key:
        return TrustAwareSelectionStrategy()
    elif "ML" in key or "ASSISTED" in key:
        return MLAssistedOrchestrationStrategy()
    elif "PROPOSED" in key or "FULL" in key:
        return ProposedOrchestrationStrategy()
    else:
        return ProposedOrchestrationStrategy()
