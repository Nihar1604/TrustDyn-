"""Integration tests for ExperimentRunner executing benchmark trials and persisting results."""

from app.models.agent import Agent, AgentAvailability, AgentSecurityStatus, AgentStatus
from app.models.experiment import Experiment, ExperimentResult, ExperimentRun, ExperimentStatus
from app.models.trust import AgentTrustProfile
from app.orchestration.experiment_runner import ExperimentRunner


def test_experiment_runner_execution(db_session):
    """End-to-end test: ExperimentRunner executes trials, persists runs and aggregated results."""
    # 1. Setup candidate agents
    agent = Agent(
        name="RunnerBenchAgent",
        agent_type="RESEARCH",
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.TRUSTED.value,
        capabilities=["research"],
        trust_score=0.90,
    )
    db_session.add(agent)
    db_session.commit()
    db_session.refresh(agent)

    profile = AgentTrustProfile(
        agent_id=agent.id,
        current_score=0.90,
        confidence=0.9,
        sample_count=20,
    )
    db_session.add(profile)
    db_session.commit()

    # 2. Define experiment with 2 strategies and 2 runs
    exp = Experiment(
        name="RunnerIntegrationTest",
        scenario_config={"required_capabilities": ["research"], "task_complexity": "LOW"},
        strategies=["CAPABILITY_ONLY", "PROPOSED"],
        random_seed=42,
        number_of_runs=2,
        status=ExperimentStatus.PENDING.value,
    )
    db_session.add(exp)
    db_session.commit()
    db_session.refresh(exp)

    # 3. Execute
    runner = ExperimentRunner(db=db_session, experiment=exp)
    summary = runner.execute_experiment()

    # 4. Verify Experiment entity
    assert exp.status == ExperimentStatus.COMPLETED.value
    assert exp.completed_at is not None
    assert "strategies_evaluated" in summary
    assert "winners" in summary
    assert "hypotheses" in summary

    # 5. Verify ExperimentRun records
    runs = db_session.query(ExperimentRun).filter(ExperimentRun.experiment_id == exp.id).all()
    assert len(runs) == 4  # 2 strategies * 2 runs
    for r in runs:
        assert r.status in ["SUCCESS", "FAILED"]
        assert r.duration_ms > 0.0

    # 6. Verify ExperimentResult records
    results = db_session.query(ExperimentResult).filter(ExperimentResult.experiment_id == exp.id).all()
    assert len(results) == 2
    strat_names = [r.strategy_name for r in results]
    assert "CAPABILITY_ONLY" in strat_names
    assert "PROPOSED" in strat_names

    for res in results:
        assert res.total_trials == 2
        assert 0.0 <= res.success_rate <= 1.0
        assert 0.0 <= res.wilson_ci_lower <= res.wilson_ci_upper <= 1.0
        assert 0.0 <= res.resilience_score <= 1.0


def test_experiment_reproducibility(db_session):
    """Verify that running with the same seed and setup produces reproducible results."""
    # Define experiment 1
    exp1 = Experiment(
        name="ReproExp1",
        scenario_config={"required_capabilities": ["research"]},
        strategies=["RANDOM"],
        random_seed=999,
        number_of_runs=3,
        status=ExperimentStatus.PENDING.value,
    )
    db_session.add(exp1)
    db_session.commit()

    runner1 = ExperimentRunner(db=db_session, experiment=exp1)
    summary1 = runner1.execute_experiment()

    # Define experiment 2 with identical seed
    exp2 = Experiment(
        name="ReproExp2",
        scenario_config={"required_capabilities": ["research"]},
        strategies=["RANDOM"],
        random_seed=999,
        number_of_runs=3,
        status=ExperimentStatus.PENDING.value,
    )
    db_session.add(exp2)
    db_session.commit()

    runner2 = ExperimentRunner(db=db_session, experiment=exp2)
    summary2 = runner2.execute_experiment()

    # Verify identical success rate and trial count
    m1 = summary1["metrics"]["RANDOM"]
    m2 = summary2["metrics"]["RANDOM"]
    assert m1["total_trials"] == m2["total_trials"] == 3
    assert m1["success_rate"] == m2["success_rate"]
