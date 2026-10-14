"""Unit tests for MetricsService calculations, aggregations, and time-window filtering."""

from datetime import datetime, timedelta, timezone

from app.models.agent import Agent
from app.models.recovery import RecoveryEvent
from app.models.security import AgentRiskAssessment
from app.models.telemetry import ExecutionTelemetry
from app.models.trust import AgentTrustProfile
from app.services.metrics_service import MetricsService
from app.services.telemetry_service import TelemetryService
from sqlalchemy.orm import Session


def test_system_metrics_calculation(db_session: Session):
    """Test comprehensive system-wide metrics calculation."""
    # 1. Populate mixed telemetry records
    for i in range(10):
        is_success = i < 7
        is_retry = i in [1, 3]
        is_replacement = i == 8
        is_sec = i == 9
        duration = 100.0 + (i * 10)

        tele = TelemetryService.start_execution(
            db=db_session,
            workflow_id=f"wf-{i}",
            workflow_step_id=f"step-{i}",
            task_id="task-sys",
            subtask_id=f"sub-{i}",
            agent_id="agent-sys",
            attempt_number=2 if is_retry else 1,
            was_retry=is_retry,
            was_replacement=is_replacement,
        )

        if is_sec:
            TelemetryService.fail_execution(
                db=db_session,
                telemetry_id=tele.id,
                duration_ms=duration,
                status="SECURITY_VIOLATION",
                outcome="SECURITY_VIOLATION",
                security_violation_detected=True,
            )
        elif is_success:
            TelemetryService.complete_execution(
                db=db_session,
                telemetry_id=tele.id,
                duration_ms=duration,
            )
        else:
            TelemetryService.fail_execution(
                db=db_session,
                telemetry_id=tele.id,
                duration_ms=duration,
                status="FAILED",
                outcome="FAILURE",
            )

    # 2. Add recovery events
    rec1 = RecoveryEvent(
        workflow_id="wf-1",
        workflow_step_id="step-1",
        failure_type="AGENT_FAILURE",
        recovery_strategy="RETRY_SAME_AGENT",
        status="SUCCESS",
    )
    rec2 = RecoveryEvent(
        workflow_id="wf-2",
        workflow_step_id="step-2",
        failure_type="TIMEOUT",
        recovery_strategy="FAIL_WORKFLOW",
        status="EXHAUSTED",
    )
    db_session.add_all([rec1, rec2])
    db_session.commit()

    # 3. Compute metrics
    metrics = MetricsService.get_system_metrics(db=db_session)

    assert metrics.total_executions == 10
    assert metrics.successful_executions == 7
    assert metrics.failed_executions == 3
    assert metrics.success_rate == 0.70
    assert metrics.failure_rate == 0.30
    assert metrics.retry_count == 2
    assert metrics.retry_rate == 0.20
    assert metrics.replacement_count == 1
    assert metrics.replacement_rate == 0.10
    assert metrics.security_violation_count == 1
    assert metrics.security_violation_rate == 0.10
    assert metrics.average_latency_ms == 145.0
    assert metrics.recovery_attempts == 2
    assert metrics.successful_recoveries == 1
    assert metrics.recovery_success_rate == 0.50


def test_system_metrics_time_window_filtering(db_session: Session):
    """Test system metrics calculation within specified time bounds."""
    now = datetime.now(timezone.utc)
    old_time = now - timedelta(days=5)

    # Old execution
    t1 = ExecutionTelemetry(
        workflow_id="wf-old",
        started_at=old_time,
        status="SUCCESS",
        outcome="SUCCESS",
        duration_ms=200.0,
    )
    # Recent execution
    t2 = ExecutionTelemetry(
        workflow_id="wf-recent",
        started_at=now,
        status="SUCCESS",
        outcome="SUCCESS",
        duration_ms=100.0,
    )
    db_session.add_all([t1, t2])
    db_session.commit()

    # Query only recent window
    recent_metrics = MetricsService.get_system_metrics(
        db=db_session,
        start_time=now - timedelta(hours=1),
        end_time=now + timedelta(hours=1),
    )
    assert recent_metrics.total_executions == 1
    assert recent_metrics.successful_executions == 1
    assert recent_metrics.average_latency_ms == 100.0


def test_agent_metrics_calculation(db_session: Session):
    """Test granular agent performance and reliability metrics."""
    agent = Agent(
        name="MetricsAgent",
        agent_type="coding",
        capabilities=["coding"],
        trust_score=0.85,
    )
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)

    # Add trust profile
    prof = AgentTrustProfile(agent_id=agent.id, current_score=0.88, confidence=0.95)
    db_session.add(prof)

    # Add risk assessment
    risk = AgentRiskAssessment(
        agent_id=agent.id,
        risk_score=0.12,
        risk_level="LOW",
    )
    db_session.add(risk)
    db_session.commit()

    # Add 4 executions (3 success, 1 failure)
    for i in range(4):
        t = TelemetryService.start_execution(
            db=db_session,
            workflow_id="wf-agent-test",
            workflow_step_id=f"step-{i}",
            task_id="task-agent-test",
            subtask_id=f"sub-{i}",
            agent_id=agent.id,
            attempt_number=1,
            was_retry=(i == 1),
        )
        if i == 0:
            TelemetryService.fail_execution(db=db_session, telemetry_id=t.id, duration_ms=60.0)
        else:
            TelemetryService.complete_execution(db=db_session, telemetry_id=t.id, duration_ms=120.0)

    # Compute agent metrics
    a_metrics = MetricsService.get_agent_metrics(db=db_session, agent_id=agent.id)

    assert a_metrics.agent_id == agent.id
    assert a_metrics.agent_name == "MetricsAgent"
    assert a_metrics.execution_count == 4
    assert a_metrics.success_count == 3
    assert a_metrics.failure_count == 1
    assert a_metrics.success_rate == 0.75
    assert a_metrics.average_latency_ms == 105.0
    assert a_metrics.retry_count == 1
    assert a_metrics.current_trust_score == 0.88
    assert a_metrics.current_risk_score == 0.12


def test_all_agents_metrics(db_session: Session):
    """Test computing performance metrics across all agents in registry."""
    a1 = Agent(name="WorkerA", agent_type="research", capabilities=["research"])
    a2 = Agent(name="WorkerB", agent_type="coding", capabilities=["coding"])
    db_session.add_all([a1, a2])
    db_session.commit()

    all_metrics = MetricsService.get_all_agents_metrics(db=db_session)
    assert len(all_metrics) >= 2
    agent_ids = [m.agent_id for m in all_metrics]
    assert a1.id in agent_ids
    assert a2.id in agent_ids
