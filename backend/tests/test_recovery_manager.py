"""Unit tests for Recovery Manager failure classification, strategy selection, and recovery events."""

from app.models.agent import Agent, AgentSecurityStatus, AgentStatus
from app.models.recovery import FailureType, RecoveryStatus, RecoveryStrategy
from app.models.workflow import Workflow, WorkflowStep
from app.orchestration.recovery_config import RecoveryConfig
from app.orchestration.recovery_manager import RecoveryManager
from sqlalchemy.orm import Session


def test_failure_classification_categories():
    """Verify deterministic classification of execution failures into categorical FailureTypes."""
    rm = RecoveryManager()

    # 1. Security Violation
    assert (
        rm.classify_failure(error="Pre-execution security check failed: Prompt injection attempt")
        == FailureType.SECURITY_VIOLATION
    )
    assert rm.classify_failure(status="SECURITY_VIOLATION") == FailureType.SECURITY_VIOLATION
    assert rm.classify_failure(error="Data exfiltration attempt detected") == FailureType.SECURITY_VIOLATION

    # 2. Timeout
    assert rm.classify_failure(latency_ms=12000.0) == FailureType.TIMEOUT
    assert rm.classify_failure(error="Execution timed out after 10000ms") == FailureType.TIMEOUT

    # 3. Agent Lifecycle / Availability
    inactive_agent = Agent(id="a1", name="OfflineAgent", agent_type="research", status=AgentStatus.INACTIVE.value)
    assert rm.classify_failure(agent=inactive_agent) == FailureType.AGENT_UNAVAILABLE

    blocked_agent = Agent(
        id="a2", name="BlockedAgent", agent_type="research", security_status=AgentSecurityStatus.BLOCKED.value
    )
    assert rm.classify_failure(agent=blocked_agent) == FailureType.SECURITY_VIOLATION

    # 4. Tool & External Resource Failures
    assert rm.classify_failure(error="Tool invocation failed: WebSearch API unreachable") == FailureType.TOOL_FAILURE

    # 5. Resource & Memory Exhaustion
    assert rm.classify_failure(error="Resource quota exceeded: Rate limit 429") == FailureType.RESOURCE_EXHAUSTION

    # 6. Infrastructure & Network
    assert rm.classify_failure(error="Socket connection reset by peer") == FailureType.INFRASTRUCTURE_FAILURE

    # 7. General Agent Failure
    assert rm.classify_failure(error="ValueError: Invalid input schema") == FailureType.AGENT_FAILURE


def test_recovery_strategy_transient_retry():
    """Verify that a transient error within the retry limit triggers RETRY_SAME_AGENT."""
    cfg = RecoveryConfig(max_retries_per_agent=1, max_replacements_per_step=2)
    rm = RecoveryManager(config=cfg)

    # First attempt failure (count=1 <= max_retries=1): retry allowed
    decision = rm.decide_strategy(
        failure_type=FailureType.AGENT_FAILURE,
        agent_attempt_count=1,
        total_replacements=0,
    )
    assert decision.strategy == RecoveryStrategy.RETRY_SAME_AGENT
    assert decision.should_retry is True
    assert decision.should_replace is False
    assert decision.is_terminal is False


def test_recovery_strategy_exceeded_retries_replaces():
    """Verify that exceeding the agent retry limit forces agent replacement."""
    cfg = RecoveryConfig(max_retries_per_agent=1, max_replacements_per_step=2)
    rm = RecoveryManager(config=cfg)

    # Second attempt failure for the same agent (count=2 > max_retries=1): forces replacement
    decision = rm.decide_strategy(
        failure_type=FailureType.AGENT_FAILURE,
        agent_attempt_count=2,
        total_replacements=0,
    )
    assert decision.strategy == RecoveryStrategy.REPLACE_AGENT
    assert decision.should_retry is False
    assert decision.should_replace is True
    assert decision.is_terminal is False


def test_recovery_strategy_security_violation_never_retries_same_agent():
    """Security Invariant: Security breach must NEVER retry the same offending agent."""
    cfg = RecoveryConfig(max_retries_per_agent=2, max_replacements_per_step=2)
    rm = RecoveryManager(config=cfg)

    # Security violation on attempt 0: must replace immediately, not retry
    decision = rm.decide_strategy(
        failure_type=FailureType.SECURITY_VIOLATION,
        agent_attempt_count=0,
        total_replacements=0,
    )
    assert decision.strategy == RecoveryStrategy.REPLACE_AGENT
    assert decision.should_retry is False
    assert decision.should_replace is True
    assert "Security violation" in decision.reason


def test_recovery_strategy_critical_risk_replaces_candidate():
    """Verify that a candidate with critical risk score is replaced."""
    cfg = RecoveryConfig(critical_risk_threshold=0.75, max_replacements_per_step=2)
    rm = RecoveryManager(config=cfg)

    decision = rm.decide_strategy(
        failure_type=FailureType.AGENT_FAILURE,
        agent_attempt_count=0,
        total_replacements=0,
        current_risk_score=0.85,
    )
    assert decision.strategy == RecoveryStrategy.REPLACE_AGENT
    assert decision.should_replace is True


def test_recovery_exhaustion_fails_workflow():
    """Verify that exhausting all replacements terminates recovery safely."""
    cfg = RecoveryConfig(max_retries_per_agent=1, max_replacements_per_step=2)
    rm = RecoveryManager(config=cfg)

    decision = rm.decide_strategy(
        failure_type=FailureType.AGENT_FAILURE,
        agent_attempt_count=2,
        total_replacements=2,
    )
    assert decision.strategy == RecoveryStrategy.FAIL_WORKFLOW
    assert decision.is_terminal is True


def test_recovery_event_lifecycle_in_db(db_session: Session):
    """Verify persistence and resolution of RecoveryEvent audit entities in database."""
    from app.models.task import SubTask, Task

    rm = RecoveryManager()

    # Create dummy task, subtask, workflow and step
    task = Task(description="Recovery test task", task_type="RESEARCH")
    db_session.add(task)
    db_session.flush()

    subtask = SubTask(
        task_id=task.id,
        title="Subtask 1",
        description="Subtask desc",
        required_capabilities=["research"],
    )
    db_session.add(subtask)
    db_session.flush()

    wf = Workflow(task_id=task.id, status="RUNNING", current_batch=1, total_batches=1)
    db_session.add(wf)
    db_session.flush()

    step = WorkflowStep(
        workflow_id=wf.id,
        subtask_id=subtask.id,
        subtask_alias="S1",
        batch_number=1,
        status="RUNNING",
    )
    db_session.add(step)

    agent_a = Agent(name="FailedAgent", agent_type="research")
    agent_b = Agent(name="ReplacementAgent", agent_type="research")
    db_session.add_all([agent_a, agent_b])
    db_session.commit()

    # 1. Create Recovery Event
    event = rm.create_recovery_event(
        db=db_session,
        workflow_id=wf.id,
        workflow_step_id=step.id,
        failed_agent_id=agent_a.id,
        failure_type=FailureType.AGENT_FAILURE,
        strategy=RecoveryStrategy.REPLACE_AGENT,
        attempt_number=1,
        reason="Agent encountered runtime exception",
        context_snapshot={"key": "val"},
        metadata={"replacement": 1},
        status=RecoveryStatus.IN_PROGRESS,
    )
    assert event.id is not None
    assert event.status == RecoveryStatus.IN_PROGRESS.value

    # 2. Resolve Recovery Event
    resolved = rm.resolve_recovery_event(
        db=db_session,
        event=event,
        status=RecoveryStatus.SUCCESS,
        replacement_agent_id=agent_b.id,
        reason="Replacement agent executed successfully",
    )
    assert resolved.status == RecoveryStatus.SUCCESS.value
    assert resolved.replacement_agent_id == agent_b.id
    assert resolved.completed_at is not None
