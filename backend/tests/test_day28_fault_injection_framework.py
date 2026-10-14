"""Unit and integration tests for Day 28 Lifecycle Fault-Injection Framework."""

from app.orchestration.fault_injection.lifecycle import (
    FaultCategory,
    FaultLifecyclePoint,
    LifecycleFaultInjector,
    LifecycleFaultRule,
)


def test_lifecycle_fault_injector_initialization():
    """Verify injector initializes with empty rules and tracks trigger count correctly."""
    injector = LifecycleFaultInjector(random_seed=123)
    assert len(injector.recorded_faults) == 0
    assert injector.count_triggered() == 0

    result = injector.evaluate(FaultLifecyclePoint.BEFORE_SELECTION)
    assert result.triggered is False
    assert result.category is None


def test_deterministic_rule_matching_by_point_and_agent():
    """Verify fault triggers deterministically only when point and target agent match."""
    rule = LifecycleFaultRule(
        point=FaultLifecyclePoint.DURING_EXECUTION,
        category=FaultCategory.PERMANENT_AGENT_FAILURE,
        match_agent_id="agent-failing-1",
        max_triggers=1,
        error_message="Hard failure during execution for agent-failing-1",
    )
    injector = LifecycleFaultInjector(rules=[rule])

    # Wrong point -> should not trigger
    res_wrong_point = injector.evaluate(
        FaultLifecyclePoint.BEFORE_SELECTION,
        {"agent_id": "agent-failing-1"},
    )
    assert res_wrong_point.triggered is False

    # Wrong agent -> should not trigger
    res_wrong_agent = injector.evaluate(
        FaultLifecyclePoint.DURING_EXECUTION,
        {"agent_id": "agent-healthy-2"},
    )
    assert res_wrong_agent.triggered is False

    # Matching point and agent -> triggers!
    res_matched = injector.evaluate(
        FaultLifecyclePoint.DURING_EXECUTION,
        {"agent_id": "agent-failing-1"},
    )
    assert res_matched.triggered is True
    assert res_matched.category == FaultCategory.PERMANENT_AGENT_FAILURE
    assert "Hard failure during execution" in res_matched.error_message
    assert injector.count_triggered(FaultCategory.PERMANENT_AGENT_FAILURE) == 1

    # Second invocation exceeds max_triggers (1) -> should not trigger again
    res_subsequent = injector.evaluate(
        FaultLifecyclePoint.DURING_EXECUTION,
        {"agent_id": "agent-failing-1"},
    )
    assert res_subsequent.triggered is False


def test_transient_fault_bounded_by_attempt_number():
    """Verify transient fault triggers only on attempt 1 and allows subsequent attempts to pass."""
    rule = LifecycleFaultRule(
        point=FaultLifecyclePoint.DURING_EXECUTION,
        category=FaultCategory.TRANSIENT_TIMEOUT,
        match_attempt=1,
        max_triggers=1,
        error_message="Attempt 1 timeout",
    )
    injector = LifecycleFaultInjector(rules=[rule])

    # Attempt 1 -> triggers timeout
    res_att1 = injector.evaluate(
        FaultLifecyclePoint.DURING_EXECUTION,
        {"attempt_number": 1, "agent_id": "agent-x"},
    )
    assert res_att1.triggered is True
    assert res_att1.category == FaultCategory.TRANSIENT_TIMEOUT

    # Attempt 2 -> does not trigger, allowing recovery
    res_att2 = injector.evaluate(
        FaultLifecyclePoint.DURING_EXECUTION,
        {"attempt_number": 2, "agent_id": "agent-x"},
    )
    assert res_att2.triggered is False


def test_malformed_output_payload_injection():
    """Verify malformed output payload is carried in LifecycleFaultResult."""
    malformed_payload = {"corrupted": True, "syntax_error": "unexpected EOF"}
    rule = LifecycleFaultRule(
        point=FaultLifecyclePoint.DURING_VERIFICATION,
        category=FaultCategory.MALFORMED_OUTPUT,
        payload=malformed_payload,
        error_message="Output payload failed checksum verification",
    )
    injector = LifecycleFaultInjector(rules=[rule])

    res = injector.evaluate(
        FaultLifecyclePoint.DURING_VERIFICATION,
        {"agent_id": "any-agent"},
    )
    assert res.triggered is True
    assert res.category == FaultCategory.MALFORMED_OUTPUT
    assert res.payload == malformed_payload
    assert "checksum" in res.error_message


def test_stochastic_fault_injection_reproducibility():
    """Verify stochastic fault evaluation is 100% reproducible given identical seed."""
    rule_p = LifecycleFaultRule(
        point=FaultLifecyclePoint.BEFORE_SELECTION,
        category=FaultCategory.PERMANENT_AGENT_FAILURE,
        probability=0.5,
        max_triggers=100,
    )

    inj1 = LifecycleFaultInjector(rules=[rule_p], random_seed=999)
    inj2 = LifecycleFaultInjector(rules=[rule_p], random_seed=999)

    seq1 = [inj1.evaluate(FaultLifecyclePoint.BEFORE_SELECTION).triggered for _ in range(25)]
    seq2 = [inj2.evaluate(FaultLifecyclePoint.BEFORE_SELECTION).triggered for _ in range(25)]

    assert seq1 == seq2
    assert any(seq1)  # At least some triggered
    assert not all(seq1)  # Not all triggered


def test_audit_trail_and_clear_rules():
    """Verify recorded faults audit trail captures context and resets cleanly."""
    injector = LifecycleFaultInjector()
    injector.add_rule(
        LifecycleFaultRule(
            point=FaultLifecyclePoint.DURING_PROVISIONING,
            category=FaultCategory.PROVISIONING_TIMEOUT,
            max_triggers=2,
        )
    )

    injector.evaluate(FaultLifecyclePoint.DURING_PROVISIONING, {"workflow_id": "wf-1", "step_id": "s-1"})
    injector.evaluate(FaultLifecyclePoint.DURING_PROVISIONING, {"workflow_id": "wf-1", "step_id": "s-2"})

    assert len(injector.recorded_faults) == 2
    assert injector.recorded_faults[0]["context"]["step_id"] == "s-1"
    assert injector.recorded_faults[1]["context"]["step_id"] == "s-2"

    injector.clear_rules()
    assert len(injector.recorded_faults) == 0
    assert injector.count_triggered() == 0
