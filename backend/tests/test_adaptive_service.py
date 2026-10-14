"""Unit tests for AdaptiveService profiling, category breakdowns, recommendations, and leaderboards."""

from datetime import datetime, timedelta, timezone

from app.models.adaptive import AgentPerformanceProfile
from app.models.agent import Agent
from app.models.task import SubTask, Task, TaskType
from app.models.telemetry import ExecutionTelemetry
from app.schemas.adaptive import AdaptiveRecommendationRequest
from app.services.adaptive_service import AdaptiveService
from sqlalchemy.orm import Session


def test_adaptive_service_update_agent_performance(db_session: Session):
    """Test telemetry ingestion and multi-dimensional profile generation."""
    # 1. Create Agent
    agent = Agent(name="AdaptWorker", agent_type="research", capabilities=["research", "analysis"])
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)

    # 2. Create Tasks & Subtasks of different categories
    task_res = Task(description="Research task", task_type=TaskType.RESEARCH.value)
    task_code = Task(description="Coding task", task_type=TaskType.CODING.value)
    db_session.add_all([task_res, task_code])
    db_session.commit()

    sub_res = SubTask(task_id=task_res.id, title="Research subtask", required_capabilities=["research"])
    sub_code = SubTask(task_id=task_code.id, title="Coding subtask", required_capabilities=["analysis"])
    db_session.add_all([sub_res, sub_code])
    db_session.commit()

    # 3. Add Telemetries: 3 research successes, 1 coding failure
    for i in range(3):
        t = ExecutionTelemetry(
            agent_id=agent.id,
            task_id=task_res.id,
            subtask_id=sub_res.id,
            status="SUCCESS",
            outcome="SUCCESS",
            duration_ms=110.0,
            started_at=datetime.now(timezone.utc) - timedelta(minutes=10 * i),
        )
        db_session.add(t)

    t_fail = ExecutionTelemetry(
        agent_id=agent.id,
        task_id=task_code.id,
        subtask_id=sub_code.id,
        status="FAILED",
        outcome="FAILURE",
        duration_ms=450.0,
        started_at=datetime.now(timezone.utc),
    )
    db_session.add(t_fail)
    db_session.commit()

    # 4. Trigger Adaptive Update
    profiles = AdaptiveService.update_agent_performance(db=db_session, agent_id=agent.id)
    assert len(profiles) >= 2  # OVERALL, RESEARCH, CODING, research, analysis

    # Check OVERALL profile
    overall = AdaptiveService.get_agent_performance(db=db_session, agent_id=agent.id, task_category="OVERALL")
    assert overall is not None
    assert overall.total_executions == 4
    assert overall.successful_executions == 3
    assert overall.failed_executions == 1
    assert overall.historical_success_rate == 0.75

    # Check RESEARCH category profile
    res_prof = AdaptiveService.get_agent_performance(db=db_session, agent_id=agent.id, task_category="RESEARCH")
    assert res_prof is not None
    assert res_prof.total_executions == 3
    assert res_prof.successful_executions == 3
    assert res_prof.historical_success_rate == 1.0


def test_adaptive_service_get_trend(db_session: Session):
    """Test retrieving trajectory trend and degradation diagnosis via service layer."""
    agent = Agent(name="TrendAgent", agent_type="coding", capabilities=["coding"])
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)

    for i in range(5):
        t = ExecutionTelemetry(
            agent_id=agent.id,
            status="SUCCESS",
            outcome="SUCCESS",
            duration_ms=100.0,
            started_at=datetime.now(timezone.utc) - timedelta(minutes=5 * i),
        )
        db_session.add(t)
    db_session.commit()

    trend = AdaptiveService.get_agent_trend(db=db_session, agent_id=agent.id)
    assert trend.agent_id == agent.id
    assert trend.recent_executions_count == 5
    assert trend.trend_status == "STABLE"


def test_adaptive_service_get_task_specific_performance(db_session: Session):
    """Test task category performance breakdown."""
    agent = Agent(name="DomainAgent", agent_type="research", capabilities=["research"])
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)

    p1 = AgentPerformanceProfile(
        agent_id=agent.id,
        task_category="RESEARCH",
        capability="OVERALL",
        total_executions=5,
        successful_executions=5,
        historical_success_rate=1.0,
        performance_score=0.92,
    )
    p2 = AgentPerformanceProfile(
        agent_id=agent.id,
        task_category="CODING",
        capability="OVERALL",
        total_executions=2,
        successful_executions=1,
        historical_success_rate=0.5,
        performance_score=0.60,
    )
    db_session.add_all([p1, p2])
    db_session.commit()

    task_perf = AdaptiveService.get_task_specific_performance(db=db_session, agent_id=agent.id)
    assert task_perf.agent_id == agent.id
    assert len(task_perf.categories) == 2
    cats = [c.task_category for c in task_perf.categories]
    assert "RESEARCH" in cats
    assert "CODING" in cats


def test_adaptive_service_recommend_agents(db_session: Session):
    """Test agent recommendation ranking based on domain performance."""
    a1 = Agent(name="AlphaSpecialist", agent_type="research", capabilities=["research"], trust_score=0.90)
    a2 = Agent(name="BetaGeneralist", agent_type="research", capabilities=["research"], trust_score=0.85)
    db_session.add_all([a1, a2])
    db_session.commit()

    # Alpha has strong research performance profile
    p1 = AgentPerformanceProfile(
        agent_id=a1.id,
        task_category="RESEARCH",
        capability="OVERALL",
        total_executions=10,
        successful_executions=10,
        historical_success_rate=1.0,
        performance_score=0.95,
        confidence=0.80,
    )
    # Beta has modest research profile
    p2 = AgentPerformanceProfile(
        agent_id=a2.id,
        task_category="RESEARCH",
        capability="OVERALL",
        total_executions=5,
        successful_executions=3,
        historical_success_rate=0.60,
        performance_score=0.65,
        confidence=0.40,
    )
    db_session.add_all([p1, p2])
    db_session.commit()

    req = AdaptiveRecommendationRequest(
        task_category="RESEARCH",
        required_capabilities=["research"],
        limit=5,
    )
    res = AdaptiveService.recommend_agents(db=db_session, request=req)

    assert len(res.recommendations) >= 2
    # Alpha must rank first due to higher tier and category score
    assert res.recommendations[0].agent_id == a1.id
    assert res.recommendations[0].recommendation_tier == "HIGHLY_RECOMMENDED"


def test_adaptive_service_leaderboard(db_session: Session):
    """Test domain leaderboard ranking."""
    a1 = Agent(name="TopLeader", agent_type="coding", capabilities=["coding"])
    a2 = Agent(name="MidLeader", agent_type="coding", capabilities=["coding"])
    db_session.add_all([a1, a2])
    db_session.commit()

    p1 = AgentPerformanceProfile(
        agent_id=a1.id,
        task_category="CODING",
        capability="OVERALL",
        total_executions=10,
        performance_score=0.94,
    )
    p2 = AgentPerformanceProfile(
        agent_id=a2.id,
        task_category="CODING",
        capability="OVERALL",
        total_executions=5,
        performance_score=0.72,
    )
    db_session.add_all([p1, p2])
    db_session.commit()

    lb = AdaptiveService.get_leaderboard(db=db_session, task_category="CODING", limit=10)
    assert lb.total_agents >= 2
    assert lb.entries[0].agent_id == a1.id
    assert lb.entries[0].rank == 1
    assert lb.entries[0].performance_score == 0.94
