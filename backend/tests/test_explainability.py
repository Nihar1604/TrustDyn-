"""Unit tests for ExplainabilityEngine generating human-readable justifications and factor breakdowns."""

from app.orchestration.explainability_engine import ExplainabilityEngine


def test_explain_selection_factor_synthesis():
    """Verify explain_selection generates coherent text and structured factor metrics."""
    result = ExplainabilityEngine.explain_selection(
        agent_name="ResearcherPrime",
        agent_id="agent-12345",
        decision_score=0.885,
        confidence=0.92,
        component_scores={
            "trust": 0.89,
            "risk": 0.12,
            "performance": 0.94,
            "capability": 1.0,
            "latency": 0.85,
        },
        reason_codes=["HIGH_TRUST", "LOW_RISK", "CAPABILITY_MATCH"],
        warnings=["Agent load near threshold"],
    )

    assert "ResearcherPrime" in result["summary"]
    assert "agent-12345" in result["summary"]
    assert "Trust score = 0.89" in result["summary"]
    assert "LOW" in result["summary"]
    assert "Operational warnings: Agent load near threshold" in result["summary"]

    details = result["details"]
    assert details["agent_id"] == "agent-12345"
    assert details["composite_utility"] == 0.885
    assert details["factors"]["trust_score"] == 0.89
    assert details["factors"]["risk_score"] == 0.12
    assert "HIGH_TRUST" in details["reason_codes"]


def test_explain_rejection():
    """Verify explain_rejection handles high risk and capability mismatch disqualifications."""
    # Disqualification by high risk
    res1 = ExplainabilityEngine.explain_rejection(
        agent_name="RiskyAgent",
        agent_id="agent-999",
        rejection_reasons=["Exceeded threshold"],
        risk_score=0.85,
    )
    assert not res1["eligible"]
    assert "policy ceiling" in res1["summary"]

    # Disqualification by missing capabilities
    res2 = ExplainabilityEngine.explain_rejection(
        agent_name="IncompetentAgent",
        agent_id="agent-888",
        rejection_reasons=[],
        missing_capabilities=["python", "docker"],
    )
    assert not res2["eligible"]
    assert "Missing required capabilities" in res2["summary"]


def test_generate_trace_narrative():
    """Verify narrative synthesis incorporates replacements, durations, and outcomes."""
    narrative = ExplainabilityEngine.generate_trace_narrative(
        trace_id="trace-abc",
        workflow_step_id="step-xyz",
        selected_agent_name="AgentOmega",
        final_outcome="SUCCESS",
        total_duration_ms=145.2,
        replacement_count=1,
        security_violations=0,
    )

    assert "trace-abc" in narrative
    assert "SUCCESS" in narrative
    assert "145.2ms" in narrative
    assert "AgentOmega" in narrative
    assert "1 agent replacement(s)" in narrative
