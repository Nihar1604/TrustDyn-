"""Dedicated integration test suite for CLI-First Hardening & True End-to-End Execution (Day 18).

Tests live engine health probes, non-interactive pipeline execution, candidate extraction,
DAG batch resolution, and real research demonstration scenarios.
"""

import contextlib
import io

import pytest
from app.cli.context import set_cli_session_factory
from app.cli.main import main
from app.models.agent import Agent
from app.schemas.agent import AgentCreate
from app.services.agent_service import AgentService
from sqlalchemy.orm import Session


@pytest.fixture
def cli_db_override(db_session: Session, monkeypatch):
    """Configure CLI context to use test session fixture."""
    set_cli_session_factory(lambda: db_session)
    monkeypatch.setattr("app.cli.context.verify_db_connectivity", lambda: True)
    yield db_session
    set_cli_session_factory(None)


@pytest.fixture
def fleet_agents(db_session: Session) -> list[Agent]:
    """Seed 4 diverse active agents for end-to-end orchestration and consensus."""
    specs = [
        ("FleetAgent-Security", "research", ["research", "security_analysis", "threat_detection", "data_analysis"]),
        ("FleetAgent-Code", "execution", ["coding", "verification", "summarization", "data_analysis"]),
        ("FleetAgent-Audit", "verification", ["verification", "security_analysis", "summarization"]),
        ("FleetAgent-General", "general", ["general", "research", "summarization", "data_analysis"]),
    ]
    agents = []
    for name, a_type, caps in specs:
        a_in = AgentCreate(
            name=name,
            description=f"End-to-end test agent: {name}",
            agent_type=a_type,
            capabilities=caps,
            provider="mock",
            model_name="mock-engine",
            model_version="1.0",
        )
        agents.append(AgentService.register_agent(db=db_session, agent_in=a_in))
    return agents


class TestCliEndToEndExecution:
    """End-to-end execution testing for scriptable and hardened CLI commands."""

    def test_system_status_live_probes(self, cli_db_override):
        """Verify that system status dynamically probes all 11 engines and displays DB diagnostics."""
        f = io.StringIO()
        with contextlib.redirect_stdout(f):
            code = main(["system", "status"])
        assert code == 0
        out = f.getvalue()
        assert "SYSTEM HEALTH & RESEARCH ENGINE STATUS" in out
        assert "Platform Fleet Telemetry & Health" in out
        assert "CONNECTED" in out
        # Verify 11 engines are reported healthy
        assert "Trust Engine (Laplace / Decay / Row-Lock)" in out
        assert "Dynamic Agent Selection Engine (Multi-Factor)" in out
        assert "Risk Engine (Multi-Factor Formula / Heuristics)" in out
        assert "Runtime Security Monitor (Prompt/Tool Inspection)" in out
        assert "Recovery Manager (Taxonomy & Replacement)" in out
        assert "Execution Telemetry Engine (Windowed Metrics)" in out
        assert "Observability & Trace Engine (Lifecycle Timeline)" in out
        assert "Adaptive Intelligence Engine (Historical Efficacy)" in out
        assert "Unified Decision & Policy Engine (Enforcement)" in out
        assert "Consensus & Byzantine Fault Tolerance Engine" in out
        assert "Experimental Evaluation & Benchmark Engine" in out

    def test_execute_run_scriptable_end_to_end(self, cli_db_override, fleet_agents):
        """Verify non-interactive `execute run` completes from prompt to trace."""
        f = io.StringIO()
        with contextlib.redirect_stdout(f):
            code = main(
                [
                    "execute",
                    "run",
                    "--description",
                    "Analyze quarterly security telemetry and report vulnerabilities",
                    "--priority",
                    "HIGH",
                ]
            )
        assert code == 0
        out = f.getvalue()
        assert "END-TO-END ORCHESTRATION PIPELINE" in out
        assert "Task Analysis & Intent Classification" in out
        assert "Kahn's Topological Task Decomposition" in out
        assert "Topological Workflow Plan Generation" in out
        assert "Sandboxed Agent Dispatch" in out
        assert "Closed-Loop Feedback Ingestion" in out
        assert "EXECUTION RESULT" in out
        assert "Selected Agent" in out
        assert "Why was this agent selected?" in out
        assert "Trace ID" in out

    def test_execute_step_with_candidates_and_consensus(self, cli_db_override, fleet_agents):
        """Verify `execute step` reads candidates from selection snapshot and supports consensus."""
        from app.schemas.task import TaskCreateRequest
        from app.services.task_service import TaskService
        from app.services.workflow_service import WorkflowService

        task_in = TaskCreateRequest(
            description="Audit cryptographic certificates across edge servers",
            context={"complexity": "LOW"},
        )
        task = TaskService.create_task_with_decomposition(db=cli_db_override, task_in=task_in)
        wf = WorkflowService.create_workflow(db=cli_db_override, task_id=task.id)
        wf = WorkflowService.start_workflow(db=cli_db_override, workflow_id=wf.id)
        step = wf.steps[0]

        f = io.StringIO()
        with contextlib.redirect_stdout(f):
            code = main(
                [
                    "execute",
                    "step",
                    wf.id,
                    step.id,
                    "--consensus",
                    "--protocol",
                    "TRUST_WEIGHTED",
                ]
            )
        assert code == 0
        out = f.getvalue()
        assert "RUNTIME ORCHESTRATION PIPELINE" in out
        assert "EXECUTION SUMMARY" in out
        assert "Candidate Agents:" in out
        assert "Multi-Agent Consensus:" in out
        assert "Selected Agent:" in out

    def test_execute_workflow_dag_completion(self, cli_db_override, fleet_agents):
        """Verify entire multi-step DAG workflow runs autonomously to completion."""
        from app.schemas.task import TaskCreateRequest
        from app.services.task_service import TaskService
        from app.services.workflow_service import WorkflowService

        task_in = TaskCreateRequest(
            description="Deconstruct threat log archive and extract threat IOCs",
            context={"complexity": "LOW"},
        )
        task = TaskService.create_task_with_decomposition(db=cli_db_override, task_in=task_in)
        wf = WorkflowService.create_workflow(db=cli_db_override, task_id=task.id)

        f = io.StringIO()
        with contextlib.redirect_stdout(f):
            code = main(["execute", "workflow", wf.id])
        assert code == 0
        out = f.getvalue()
        assert "AUTONOMOUS DAG WORKFLOW EXECUTION" in out
        assert "Autonomous Workflow Resolution" in out
        assert "COMPLETED" in out

    def test_failure_recovery_demonstration_scenario(self, cli_db_override, fleet_agents, monkeypatch):
        """Verify Scenario 2 runs real failure classification and recovery strategy."""
        from app.cli.interactive import interactive_demonstrations

        inputs = iter(["2", "0"])
        monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))

        f = io.StringIO()
        with contextlib.redirect_stdout(f):
            interactive_demonstrations()
        out = f.getvalue()
        assert "[EXPERIMENT / DEMONSTRATION MODE]" in out
        assert "SCENARIO 2: AGENT FAILURE & SELF-HEALING RECOVERY" in out
        assert "RECOVERY DECISION & AUDIT TRAIL" in out
        assert "TIMEOUT" in out
        assert "REPLACE_AGENT" in out
        assert "RESOLVED" in out

    def test_high_risk_exclusion_demonstration_scenario(self, cli_db_override, fleet_agents, monkeypatch):
        """Verify Scenario 4 runs real DynamicAgentSelector hard exclusion evaluation."""
        from app.cli.interactive import interactive_demonstrations

        inputs = iter(["4", "0"])
        monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))

        f = io.StringIO()
        with contextlib.redirect_stdout(f):
            interactive_demonstrations()
        out = f.getvalue()
        assert "[EXPERIMENT / DEMONSTRATION MODE]" in out
        assert "SCENARIO 4: HIGH-RISK AGENT HARD EXCLUSION FILTER" in out
        assert "CompromisedDataExtractor" in out
        assert "COMPROMISED" in out
        assert "Deterministic safety gateway ensured compromised agent was excluded" in out

    def test_byzantine_consensus_demonstration_scenario(self, cli_db_override, fleet_agents, monkeypatch):
        """Verify Scenario 6 runs real ConsensusService BFT evaluation and dissenter pruning."""
        from app.cli.interactive import interactive_demonstrations

        inputs = iter(["6", "0"])
        monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))

        f = io.StringIO()
        with contextlib.redirect_stdout(f):
            interactive_demonstrations()
        out = f.getvalue()
        assert "[EXPERIMENT / DEMONSTRATION MODE]" in out
        assert "SCENARIO 6: BYZANTINE FAULT TOLERANT CONSENSUS" in out
        assert "MULTI-AGENT BFT CONSENSUS RESULT" in out
        assert "APPROVE" in out
        assert "Byzantine penalty applied" in out
        assert "Trust reward applied" in out

    def test_adaptive_degradation_demonstration_scenario(self, cli_db_override, fleet_agents, monkeypatch):
        """Verify Scenario 5 calculates real recency decay weights and trajectory trend."""
        from app.cli.interactive import interactive_demonstrations

        inputs = iter(["5", "0"])
        monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))

        f = io.StringIO()
        with contextlib.redirect_stdout(f):
            interactive_demonstrations()
        out = f.getvalue()
        assert "[EXPERIMENT / DEMONSTRATION MODE]" in out
        assert "SCENARIO 5: HISTORICAL AGENT DEGRADATION DETECTION" in out
        assert "Exponential Recency Decay: w(t) = exp(-age_hours / 24.0)" in out
        assert "Trajectory Analysis via HistoricalAdaptiveEngine.detect_trend" in out
        assert "SEVERELY_DEGRADING" in out or "DEGRADING" in out
