"""Unit tests for Experimental Evaluation selection strategies."""

from app.models.agent import Agent, AgentAvailability, AgentSecurityStatus, AgentStatus
from app.models.trust import AgentTrustProfile
from app.orchestration.experiment_strategies import (
    CapabilityOnlySelectionStrategy,
    ProposedOrchestrationStrategy,
    RandomSelectionStrategy,
    RoundRobinSelectionStrategy,
    TrustAwareSelectionStrategy,
    create_strategy,
)
from app.schemas.selection import AgentSelectionRequest


def _create_mock_agents():
    """Helper to create a pool of test agents with diverse trust and capabilities."""
    a1 = Agent(
        id="agent-1",
        name="Agent-A",
        agent_type="RESEARCH",
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.TRUSTED.value,
        capabilities=["research", "coding"],
        trust_score=0.90,
    )
    a2 = Agent(
        id="agent-2",
        name="Agent-B",
        agent_type="RESEARCH",
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
        capabilities=["research"],
        trust_score=0.60,
    )
    a3 = Agent(
        id="agent-3",
        name="Agent-C",
        agent_type="RESEARCH",
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.SUSPICIOUS.value,
        capabilities=["data"],
        trust_score=0.30,
    )
    a4 = Agent(
        id="agent-4",
        name="Agent-Blocked",
        agent_type="RESEARCH",
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.BLOCKED.value,
        capabilities=["research"],
        trust_score=0.10,
    )
    return [a1, a2, a3, a4]


def test_random_strategy_determinism():
    """Verify that RandomSelectionStrategy produces reproducible deterministic selections for identical seeds."""
    agents = _create_mock_agents()
    req = AgentSelectionRequest(required_capabilities=["research"])

    strat1 = RandomSelectionStrategy(seed=12345)
    strat2 = RandomSelectionStrategy(seed=12345)

    evals1 = [strat1.evaluate_candidate(a, None, req) for a in agents]
    ranked1 = strat1.rank_candidates(evals1)
    sel1, reason1 = strat1.select_best_agent(ranked1)

    evals2 = [strat2.evaluate_candidate(a, None, req) for a in agents]
    ranked2 = strat2.rank_candidates(evals2)
    sel2, reason2 = strat2.select_best_agent(ranked2)

    assert sel1.agent_id == sel2.agent_id
    assert "deterministic pseudo-random choice" in reason1
    assert "seed=12345" in reason1
    # Ensure blocked agent is never eligible
    blocked_eval = next(e for e in evals1 if e.agent_id == "agent-4")
    assert not blocked_eval.eligible


def test_round_robin_strategy_cycling():
    """Verify that RoundRobinSelectionStrategy sequences through eligible candidates cyclically."""
    agents = _create_mock_agents()[:3]
    req = AgentSelectionRequest(required_capabilities=[])

    strat = RoundRobinSelectionStrategy(starting_index=0)
    evals = [strat.evaluate_candidate(a, None, req) for a in agents]
    ranked = strat.rank_candidates(evals)

    # First turn
    sel_1, _ = strat.select_best_agent(ranked)
    # Second turn
    sel_2, _ = strat.select_best_agent(ranked)
    # Third turn
    sel_3, _ = strat.select_best_agent(ranked)
    # Fourth turn (wraps back to first)
    sel_4, _ = strat.select_best_agent(ranked)

    assert sel_1.agent_id != sel_2.agent_id
    assert sel_2.agent_id != sel_3.agent_id
    assert sel_1.agent_id == sel_4.agent_id


def test_capability_only_strategy():
    """Verify that CapabilityOnlySelectionStrategy filters strictly on capabilities ignoring trust."""
    agents = _create_mock_agents()
    # Require "coding" - only agent-1 has it
    req = AgentSelectionRequest(required_capabilities=["coding"])

    strat = CapabilityOnlySelectionStrategy()
    evals = [strat.evaluate_candidate(a, None, req) for a in agents]

    assert evals[0].eligible  # agent-1 has coding
    assert not evals[1].eligible  # agent-2 missing coding
    assert "Missing required capabilities" in evals[1].rejection_reasons[0]

    ranked = strat.rank_candidates(evals)
    sel, reason = strat.select_best_agent(ranked)
    assert sel.agent_id == "agent-1"
    assert "satisfying capabilities" in reason


def test_trust_aware_strategy_ranking():
    """Verify that TrustAwareSelectionStrategy selects the highest trust agent."""
    agents = _create_mock_agents()
    req = AgentSelectionRequest(required_capabilities=["research"])

    p1 = AgentTrustProfile(agent_id="agent-1", current_score=0.92, confidence=0.9)
    p2 = AgentTrustProfile(agent_id="agent-2", current_score=0.74, confidence=0.8)
    profile_map = {"agent-1": p1, "agent-2": p2}

    strat = TrustAwareSelectionStrategy()
    evals = [strat.evaluate_candidate(a, profile_map.get(a.id), req) for a in agents[:2]]
    ranked = strat.rank_candidates(evals)

    sel, reason = strat.select_best_agent(ranked)
    assert sel.agent_id == "agent-1"
    assert "effective trust score 0.920" in reason


def test_proposed_strategy_delegation():
    """Verify that ProposedOrchestrationStrategy delegates to DynamicAgentSelector."""
    strat = ProposedOrchestrationStrategy()
    agents = _create_mock_agents()
    req = AgentSelectionRequest(required_capabilities=["research"])

    evals = [strat.evaluate_candidate(a, None, req) for a in agents[:2]]
    ranked = strat.rank_candidates(evals)
    sel, reason = strat.select_best_agent(ranked)
    assert sel is not None
    assert sel.agent_id == "agent-1"


def test_create_strategy_factory():
    """Verify factory returns appropriate strategy instances."""
    s_rand = create_strategy("RANDOM", seed=99)
    assert isinstance(s_rand, RandomSelectionStrategy)

    s_rr = create_strategy("ROUND_ROBIN")
    assert isinstance(s_rr, RoundRobinSelectionStrategy)

    s_cap = create_strategy("CAPABILITY_ONLY")
    assert isinstance(s_cap, CapabilityOnlySelectionStrategy)

    s_trust = create_strategy("TRUST_AWARE")
    assert isinstance(s_trust, TrustAwareSelectionStrategy)

    s_prop = create_strategy("PROPOSED")
    assert isinstance(s_prop, ProposedOrchestrationStrategy)
