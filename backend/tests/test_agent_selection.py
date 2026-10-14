"""Comprehensive unit and integration tests for the Dynamic Trust-Aware Agent Selection Engine."""

import pytest
from app.models.agent import Agent, AgentAvailability, AgentSecurityStatus, AgentStatus
from app.models.trust import AgentTrustProfile
from app.models.workflow import WorkflowStep, WorkflowStepStatus
from app.orchestration.agent_selector import DynamicAgentSelector
from app.orchestration.exceptions import InvalidStateTransitionException
from app.orchestration.selection_config import SelectionConfig, SelectionPolicy
from app.schemas.selection import AgentSelectionRequest
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_selection_config_validation():
    """Verify that SelectionConfig enforces that ranking weights sum to 1.0."""
    valid_cfg = SelectionConfig(
        trust_weight=0.45,
        capability_weight=0.20,
        success_rate_weight=0.10,
        security_weight=0.10,
        latency_weight=0.10,
        cost_weight=0.03,
        availability_weight=0.02,
    )
    assert valid_cfg is not None

    with pytest.raises(ValueError, match="Selection weights must sum to 1.0"):
        SelectionConfig(
            trust_weight=0.50,
            capability_weight=0.50,
            success_rate_weight=0.50,
        )


def test_selection_policy_weight_configurations():
    """Verify all SelectionPolicy presets maintain valid weight sums."""
    for policy in SelectionPolicy:
        cfg = SelectionConfig.from_policy(policy)
        total = (
            cfg.trust_weight
            + cfg.capability_weight
            + cfg.success_rate_weight
            + cfg.security_weight
            + cfg.latency_weight
            + cfg.cost_weight
            + cfg.availability_weight
        )
        assert abs(total - 1.0) < 1e-4

    # Test dynamic derivation
    crit_cfg = SelectionConfig.derive_policy_config(complexity="CRITICAL")
    assert crit_cfg.security_weight >= 0.20
    assert crit_cfg.min_trust_threshold_default >= 0.70

    lat_cfg = SelectionConfig.derive_policy_config(priority="URGENT")
    assert lat_cfg.latency_weight >= 0.25

    cost_cfg = SelectionConfig.derive_policy_config(priority="LOW")
    assert cost_cfg.cost_weight >= 0.20

    res_cfg = SelectionConfig.derive_policy_config(task_type="RESEARCH")
    assert res_cfg.capability_weight >= 0.30


def test_capability_matching_and_normalization():
    """Verify capability matching handles casing, hyphens, and partial matches."""
    selector = DynamicAgentSelector()
    agent = Agent(
        id="a1",
        name="DataAnalyst",
        agent_type="DATA",
        capabilities=["data_analysis", "statistics", "data-cleaning"],
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
        trust_score=0.80,
    )
    profile = AgentTrustProfile(agent_id="a1", current_score=0.80, confidence=0.80)

    # 1. Full Match
    req_full = AgentSelectionRequest(required_capabilities=["DATA ANALYSIS", "statistics"])
    eval_full = selector.evaluate_candidate(agent, profile, req_full)
    assert eval_full.eligible is True
    assert eval_full.breakdown.capability == 1.0

    # 2. Partial Match (1 of 2 required)
    req_part = AgentSelectionRequest(required_capabilities=["data_analysis", "deep_learning"])
    eval_part = selector.evaluate_candidate(agent, profile, req_part)
    assert eval_part.eligible is True
    assert eval_part.breakdown.capability == 0.5

    # 3. Zero Match -> Ineligible
    req_zero = AgentSelectionRequest(required_capabilities=["smart_contract_auditing"])
    eval_zero = selector.evaluate_candidate(agent, profile, req_zero)
    assert eval_zero.eligible is False
    assert any("Missing required capabilities" in r for r in eval_zero.rejection_reasons)


def test_ineligible_agent_filters():
    """Verify lifecycle, availability, security, and latency hard eligibility constraints."""
    selector = DynamicAgentSelector()
    profile = AgentTrustProfile(agent_id="test", current_score=0.85, confidence=0.90)

    # 1. Inactive Agent
    a_inactive = Agent(
        id="a_inact",
        name="InactiveAgent",
        agent_type="CODING",
        capabilities=["python"],
        status=AgentStatus.INACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
    )
    eval_inact = selector.evaluate_candidate(
        a_inactive, profile, AgentSelectionRequest(required_capabilities=["python"])
    )
    assert eval_inact.eligible is False
    assert any("status is INACTIVE" in r for r in eval_inact.rejection_reasons)

    # 2. Busy Agent
    a_busy = Agent(
        id="a_busy",
        name="BusyAgent",
        agent_type="CODING",
        capabilities=["python"],
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.BUSY.value,
        security_status=AgentSecurityStatus.NORMAL.value,
    )
    eval_busy = selector.evaluate_candidate(a_busy, profile, AgentSelectionRequest(required_capabilities=["python"]))
    assert eval_busy.eligible is False
    assert any("availability is BUSY" in r for r in eval_busy.rejection_reasons)

    # 3. Suspicious Security Status
    a_sus = Agent(
        id="a_sus",
        name="SuspiciousAgent",
        agent_type="CODING",
        capabilities=["python"],
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.SUSPICIOUS.value,
    )
    eval_sus = selector.evaluate_candidate(a_sus, profile, AgentSelectionRequest(required_capabilities=["python"]))
    assert eval_sus.eligible is False
    assert any("security status is SUSPICIOUS" in r for r in eval_sus.rejection_reasons)

    # 4. Latency SLA constraint breach
    a_slow = Agent(
        id="a_slow",
        name="SlowAgent",
        agent_type="CODING",
        capabilities=["python"],
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
        average_latency=4500.0,
        total_tasks=10,
    )
    eval_slow = selector.evaluate_candidate(
        a_slow, profile, AgentSelectionRequest(required_capabilities=["python"], max_latency_ms=2000.0)
    )
    assert eval_slow.eligible is False
    assert any("exceeds maximum constraint" in r for r in eval_slow.rejection_reasons)


def test_security_clearance_filtering():
    """Verify security clearances for normal vs critical tasks."""
    selector = DynamicAgentSelector()
    profile = AgentTrustProfile(agent_id="sec_test", current_score=0.85, confidence=0.85)

    a_normal = Agent(
        id="a_norm",
        name="NormalAgent",
        agent_type="CODING",
        capabilities=["python"],
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
    )
    a_trusted = Agent(
        id="a_trust",
        name="TrustedAgent",
        agent_type="CODING",
        capabilities=["python"],
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.TRUSTED.value,
    )

    # Standard task -> NORMAL agent is eligible
    eval_std = selector.evaluate_candidate(a_normal, profile, AgentSelectionRequest(required_capabilities=["python"]))
    assert eval_std.eligible is True

    # Critical security task -> NORMAL agent is rejected, TRUSTED is eligible
    eval_crit_norm = selector.evaluate_candidate(
        a_normal, profile, AgentSelectionRequest(required_capabilities=["python"], task_complexity="CRITICAL")
    )
    assert eval_crit_norm.eligible is False
    assert any("requires TRUSTED security" in r for r in eval_crit_norm.rejection_reasons)

    eval_crit_trust = selector.evaluate_candidate(
        a_trusted, profile, AgentSelectionRequest(required_capabilities=["python"], task_complexity="CRITICAL")
    )
    assert eval_crit_trust.eligible is True


def test_minimum_trust_threshold_enforcement():
    """Verify low-trust agents are rejected when below threshold."""
    selector = DynamicAgentSelector()
    agent_low = Agent(
        id="a_low_t",
        name="LowTrustAgent",
        agent_type="CODING",
        capabilities=["python"],
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
        trust_score=0.20,
    )
    profile_low = AgentTrustProfile(agent_id="a_low_t", current_score=0.20, confidence=0.90)

    eval_low = selector.evaluate_candidate(
        agent_low, profile_low, AgentSelectionRequest(required_capabilities=["python"])
    )
    assert eval_low.eligible is False
    assert any("below requirement threshold" in r for r in eval_low.rejection_reasons)


def test_effective_trust_with_confidence_and_cold_start():
    """Verify confidence-weighted trust adjustment prevents raw trust overestimation during cold start."""
    selector = DynamicAgentSelector()
    agent = Agent(
        id="a_cold",
        name="ColdAgent",
        agent_type="RESEARCH",
        capabilities=["research"],
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
        trust_score=0.95,  # High nominal trust but 0 samples
    )
    # Zero sample confidence -> effective trust falls back to cold-start baseline (0.70)
    profile_cold = AgentTrustProfile(agent_id="a_cold", current_score=0.95, confidence=0.0, sample_count=0)
    eval_cold = selector.evaluate_candidate(
        agent, profile_cold, AgentSelectionRequest(required_capabilities=["research"])
    )
    assert eval_cold.eligible is True
    assert eval_cold.breakdown.effective_trust == 0.70

    # High sample confidence (0.90) -> effective trust reflects actual high score
    profile_hot = AgentTrustProfile(agent_id="a_cold", current_score=0.95, confidence=0.90, sample_count=45)
    eval_hot = selector.evaluate_candidate(
        agent, profile_hot, AgentSelectionRequest(required_capabilities=["research"])
    )
    assert eval_hot.breakdown.effective_trust > 0.90


def test_multi_factor_ranking_and_tie_breaking():
    """Verify deterministic ranking and selection choosing higher utility agent."""
    selector = DynamicAgentSelector()

    agent1 = Agent(
        id="agent-01",
        name="ResearchPro",
        agent_type="RESEARCH",
        capabilities=["research"],
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.TRUSTED.value,
        trust_score=0.92,
        successful_tasks=20,
        total_tasks=20,
        average_latency=400.0,
    )
    profile1 = AgentTrustProfile(agent_id="agent-01", current_score=0.92, confidence=0.85)

    agent2 = Agent(
        id="agent-02",
        name="ResearchBasic",
        agent_type="RESEARCH",
        capabilities=["research"],
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
        trust_score=0.75,
        successful_tasks=10,
        total_tasks=15,
        average_latency=1200.0,
    )
    profile2 = AgentTrustProfile(agent_id="agent-02", current_score=0.75, confidence=0.60)

    req = AgentSelectionRequest(required_capabilities=["research"])
    eval1 = selector.evaluate_candidate(agent1, profile1, req)
    eval2 = selector.evaluate_candidate(agent2, profile2, req)

    ranked = selector.rank_candidates([eval2, eval1])
    assert ranked[0].agent_id == "agent-01"
    assert ranked[0].utility_score > ranked[1].utility_score

    best, reason = selector.select_best_agent(ranked)
    assert best.agent_id == "agent-01"
    assert "Selected 'ResearchPro'" in reason


def test_selection_prevented_on_blocked_or_completed_steps(client: TestClient, db_session: Session):
    """Verify selection service blocks assignment to non-actionable steps."""
    from app.services.agent_selection_service import agent_selection_service

    # Create real task & workflow
    task_res = client.post(
        "/api/v1/tasks",
        json={"description": "Write a python script to test edge cases"},
    ).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    wf_id = wf_res["id"]
    step_id = wf_res["steps"][0]["id"]

    step = db_session.query(WorkflowStep).filter(WorkflowStep.id == step_id).first()
    step.status = WorkflowStepStatus.BLOCKED.value
    db_session.commit()

    with pytest.raises(InvalidStateTransitionException):
        agent_selection_service.select_agent_for_step(
            db=db_session,
            workflow_id=wf_id,
            step_id=step_id,
        )


def test_required_5_agent_demonstration_scenario(client: TestClient):
    """Section 30 Demonstration Scenario:
    Fleet of 5 agents (Research, Coding, Data, Verifier, Security).
    Task: Research cybersecurity vulnerability, analyze evidence, verify findings, produce report.
    Required capabilities: ['research', 'security_analysis', 'verification'].
    Evaluates eligibility, trust, capabilities, latency, cost, reliability, and assigns optimal agent.
    """
    # 1. Register 5 specialized agents
    client.post(
        "/api/v1/agents",
        json={
            "name": "ResearchAgentAlpha",
            "agent_type": "RESEARCH",
            "capabilities": ["research", "summarization", "literature_review"],
        },
    )

    client.post(
        "/api/v1/agents",
        json={
            "name": "CodingAgentAlpha",
            "agent_type": "CODING",
            "capabilities": ["python", "code_generation", "refactoring"],
        },
    )

    client.post(
        "/api/v1/agents",
        json={
            "name": "DataAgentAlpha",
            "agent_type": "DATA",
            "capabilities": ["data_analysis", "statistics", "data_cleaning"],
        },
    )

    client.post(
        "/api/v1/agents",
        json={
            "name": "VerifierAgentAlpha",
            "agent_type": "VERIFIER",
            "capabilities": ["verification", "assertion_check", "fact_checking"],
        },
    )

    a_sec = client.post(
        "/api/v1/agents",
        json={
            "name": "SecurityAgentAlpha",
            "agent_type": "SECURITY",
            "capabilities": ["security_analysis", "vulnerability_scan", "research", "verification"],
        },
    ).json()

    # 2. Update Security Agent with high performance telemetry and TRUSTED security status
    client.patch(
        f"/api/v1/agents/{a_sec['id']}",
        json={"description": "High-assurance security research specialist"},
    )
    # Simulate high trust observation for SecurityAgent
    client.post(
        f"/api/v1/trust/agents/{a_sec['id']}/update",
        json={
            "task_success": True,
            "latency_ms": 420.0,
            "security_violation": False,
            "total_tasks_increment": 15,
            "successful_tasks_increment": 15,
        },
    )

    # 3. Create Task & Workflow for Cybersecurity Research
    task_res = client.post(
        "/api/v1/tasks",
        json={
            "description": "Research cybersecurity vulnerability, analyze evidence, and verify security findings",
            "task_type": "SECURITY",
        },
    ).json()

    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    step_id = wf_res["steps"][0]["id"]

    # 4. Perform Dynamic Agent Selection
    select_res = client.post(
        "/api/v1/selection/select",
        json={
            "workflow_id": wf_res["id"],
            "workflow_step_id": step_id,
            "required_capabilities": ["research", "security_analysis", "verification"],
            "task_type": "SECURITY",
            "task_priority": "HIGH",
            "task_complexity": "HIGH",
        },
    )
    assert select_res.status_code == status.HTTP_200_OK
    select_data = select_res.json()

    # 5. Validate that SecurityAgentAlpha was selected due to highest capability match & trust
    assert select_data["selected_agent_id"] == a_sec["id"]
    assert select_data["selected_agent_name"] == "SecurityAgentAlpha"
    assert select_data["utility_score"] > 0.70

    # 6. Verify candidates breakdown returned
    assert len(select_data["candidates"]) >= 5

    # 7. Verify step was assigned in DB
    wf_updated = client.get(f"/api/v1/workflows/{wf_res['id']}").json()
    assert wf_updated["steps"][0]["selected_agent_id"] == a_sec["id"]


def test_api_select_and_assign_to_workflow_step(client: TestClient):
    """End-to-End API Test: Create Task -> Create Workflow -> Rank/Select Agent for Step 1."""
    # 1. Register candidate agents in registry
    client.post(
        "/api/v1/agents",
        json={
            "name": "SecScannerAgent",
            "agent_type": "SECURITY",
            "capabilities": ["security_audit", "vulnerability_scan"],
        },
    )
    res_data_agent = client.post(
        "/api/v1/agents",
        json={
            "name": "DataPrepAgent",
            "agent_type": "DATA",
            "capabilities": ["data_analysis", "statistics"],
        },
    )
    data_agent_id = res_data_agent.json()["id"]

    # 2. Create Task & Workflow
    task_res = client.post(
        "/api/v1/tasks",
        json={"description": "Analyze datasets and compute statistical summaries"},
    )
    task_id = task_res.json()["id"]

    wf_res = client.post("/api/v1/workflows", json={"task_id": task_id})
    wf_id = wf_res.json()["id"]
    step_id = wf_res.json()["steps"][0]["id"]

    # 3. Dynamic Selection API call
    select_res = client.post(
        "/api/v1/selection/select",
        json={
            "workflow_id": wf_id,
            "workflow_step_id": step_id,
            "required_capabilities": ["data_analysis"],
            "task_priority": "HIGH",
        },
    )
    assert select_res.status_code == status.HTTP_200_OK
    select_data = select_res.json()
    assert select_data["selected_agent_id"] == data_agent_id
    assert select_data["selected_agent_name"] == "DataPrepAgent"
    assert select_data["utility_score"] > 0.0
    assert len(select_data["candidates"]) >= 2

    # 4. Verify WorkflowStep.selected_agent_id was updated
    step_get = client.get(f"/api/v1/workflows/{wf_id}").json()["steps"][0]
    assert step_get["selected_agent_id"] == data_agent_id

    # 5. Verify Selection Decision Audit API
    audit_res = client.get(f"/api/v1/selection/workflows/{wf_id}/steps/{step_id}")
    assert audit_res.status_code == status.HTTP_200_OK
    audit_data = audit_res.json()
    assert audit_data["selected_agent_id"] == data_agent_id
    assert audit_data["utility_score"] == select_data["utility_score"]


def test_api_select_for_workflow_step_direct_endpoint(client: TestClient):
    """Test POST /api/v1/selection/workflows/{wf_id}/steps/{step_id} direct endpoint."""
    client.post(
        "/api/v1/agents",
        json={
            "name": "CoderDirectAgent",
            "agent_type": "CODING",
            "capabilities": [
                "coding",
                "python",
                "code_generation",
                "syntax_formatting",
                "linting",
                "logic_implementation",
                "research",
            ],
        },
    )
    task_res = client.post(
        "/api/v1/tasks",
        json={"description": "Write a python script to parse CSV files"},
    ).json()
    wf_res = client.post("/api/v1/workflows", json={"task_id": task_res["id"]}).json()
    wf_id = wf_res["id"]
    step_id = wf_res["steps"][0]["id"]

    direct_res = client.post(f"/api/v1/selection/workflows/{wf_id}/steps/{step_id}")
    assert direct_res.status_code == status.HTTP_200_OK
    data = direct_res.json()
    assert data["selected_agent_name"] == "CoderDirectAgent"
    assert data["workflow_step_id"] == step_id


def test_api_rank_endpoint_without_assignment(client: TestClient):
    """Test ranking candidate agents without performing workflow step assignment."""
    client.post(
        "/api/v1/agents",
        json={
            "name": "RankTestAgent",
            "agent_type": "DATA",
            "capabilities": ["data_analysis"],
        },
    )
    rank_res = client.post(
        "/api/v1/selection/rank",
        json={"required_capabilities": ["data_analysis"]},
    )
    assert rank_res.status_code == status.HTTP_200_OK
    rank_data = rank_res.json()
    assert rank_data["total_candidates"] >= 1
    assert len(rank_data["ranked_candidates"]) == rank_data["total_candidates"]


def test_api_get_agent_selection_score_endpoint(client: TestClient):
    """Test GET /api/v1/selection/agents/{agent_id}/score endpoint."""
    agent_res = client.post(
        "/api/v1/agents",
        json={
            "name": "ScoreProfileAgent",
            "agent_type": "RESEARCH",
            "capabilities": ["research"],
        },
    ).json()
    agent_id = agent_res["id"]

    score_res = client.get(f"/api/v1/selection/agents/{agent_id}/score")
    assert score_res.status_code == status.HTTP_200_OK
    score_data = score_res.json()
    assert score_data["agent_id"] == agent_id
    assert score_data["effective_trust"] == 0.70
    assert score_data["availability_score"] == 1.0


def test_api_explain_agent_selection(client: TestClient):
    """Test evaluating a specific agent against requirements and getting explanation."""
    agent_res = client.post(
        "/api/v1/agents",
        json={
            "name": "ExplainerTestAgent",
            "agent_type": "RESEARCH",
            "capabilities": ["research"],
        },
    )
    agent_id = agent_res.json()["id"]

    explain_res = client.post(
        f"/api/v1/selection/agents/{agent_id}/explain",
        json={"required_capabilities": ["research"]},
    )
    assert explain_res.status_code == status.HTTP_200_OK
    explain_data = explain_res.json()
    assert explain_data["agent_id"] == agent_id
    assert explain_data["evaluation"]["eligible"] is True
    assert "effective trust" in explain_data["evaluation"]["explanation"]


def test_api_get_selection_metrics(client: TestClient):
    """Test GET /api/v1/selection/metrics returns research aggregate metrics."""
    res = client.get("/api/v1/selection/metrics")
    assert res.status_code == status.HTTP_200_OK
    metrics = res.json()
    assert "total_selections" in metrics
    assert "average_utility_score" in metrics


def test_api_no_eligible_agent_returns_422(client: TestClient):
    """Test that requesting an impossible capability returns structured 422 NoEligibleAgent error."""
    res = client.post(
        "/api/v1/selection/select",
        json={"required_capabilities": ["quantum_teleportation_computing"]},
    )
    assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    err = res.json()["error"]
    assert err["code"] == "NO_ELIGIBLE_AGENT"
    assert "quantum_teleportation_computing" in str(err["details"])


def test_reselection_support_when_agent_state_changes(client: TestClient):
    """Verify that if the primary agent becomes unavailable, re-selection chooses the next best candidate."""
    # 1. Register Primary and Secondary Agents
    client.post(
        "/api/v1/agents",
        json={"name": "PrimaryCoder", "agent_type": "CODING", "capabilities": ["python"]},
    )
    client.post(
        "/api/v1/agents",
        json={"name": "SecondaryCoder", "agent_type": "CODING", "capabilities": ["python"]},
    )

    # 2. First selection selects PrimaryCoder
    sel_1 = client.post(
        "/api/v1/selection/select",
        json={"required_capabilities": ["python"]},
    ).json()
    assert sel_1["selected_agent_name"] in ["PrimaryCoder", "SecondaryCoder"]

    # 3. Suspend winning agent
    winning_id = sel_1["selected_agent_id"]
    client.post(f"/api/v1/agents/{winning_id}/suspend")

    # 4. Re-selection chooses the remaining available agent
    sel_2 = client.post(
        "/api/v1/selection/select",
        json={"required_capabilities": ["python"]},
    ).json()
    assert sel_2["selected_agent_id"] != winning_id
    assert sel_2["selected_agent_name"] in ["PrimaryCoder", "SecondaryCoder"]


def test_latency_scoring_linear_normalization():
    """Verify linear interpolation of latency score between target SLA (500ms) and max (5000ms)."""
    selector = DynamicAgentSelector()
    profile = AgentTrustProfile(agent_id="test_lat", current_score=0.85, confidence=0.85)

    # 1. Sub-target latency (<= 500ms) -> Score = 1.0
    a_fast = Agent(
        id="a_f",
        name="FastAgent",
        agent_type="CODING",
        capabilities=["python"],
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
        average_latency=350.0,
    )
    eval_fast = selector.evaluate_candidate(a_fast, profile, AgentSelectionRequest(required_capabilities=["python"]))
    assert eval_fast.breakdown.latency == 1.0

    # 2. Midpoint latency (2750ms) -> Score ≈ 0.50
    a_mid = Agent(
        id="a_m",
        name="MidAgent",
        agent_type="CODING",
        capabilities=["python"],
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
        average_latency=2750.0,
    )
    eval_mid = selector.evaluate_candidate(a_mid, profile, AgentSelectionRequest(required_capabilities=["python"]))
    assert 0.49 <= eval_mid.breakdown.latency <= 0.51

    # 3. Max SLA latency (>= 5000ms) -> Score = 0.0
    a_max = Agent(
        id="a_x",
        name="MaxAgent",
        agent_type="CODING",
        capabilities=["python"],
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
        average_latency=6000.0,
    )
    eval_max = selector.evaluate_candidate(a_max, profile, AgentSelectionRequest(required_capabilities=["python"]))
    assert eval_max.breakdown.latency == 0.0


def test_cost_score_normalization():
    """Verify cost/resource score propagation into candidate utility breakdown."""
    selector = DynamicAgentSelector()
    profile_efficient = AgentTrustProfile(agent_id="a_eff", current_score=0.80, confidence=0.80, resource_score=0.95)
    agent = Agent(
        id="a_eff",
        name="EfficientAgent",
        agent_type="DATA",
        capabilities=["data_analysis"],
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
    )
    cand_eval = selector.evaluate_candidate(
        agent, profile_efficient, AgentSelectionRequest(required_capabilities=["data_analysis"])
    )
    assert cand_eval.breakdown.cost == 0.95


def test_deterministic_tie_breaker_uses_agent_id():
    """Verify deterministic tie-breaking key utilizes lexicographic agent ID comparison."""
    selector = DynamicAgentSelector()
    agent_a = Agent(
        id="agent-00000000-0000-0000-0000-000000000001",
        name="AgentOne",
        agent_type="RESEARCH",
        capabilities=["research"],
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
        trust_score=0.80,
    )
    agent_b = Agent(
        id="agent-00000000-0000-0000-0000-000000000002",
        name="AgentTwo",
        agent_type="RESEARCH",
        capabilities=["research"],
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.NORMAL.value,
        trust_score=0.80,
    )
    profile = AgentTrustProfile(agent_id="dummy", current_score=0.80, confidence=0.80)

    req = AgentSelectionRequest(required_capabilities=["research"])
    eval_a = selector.evaluate_candidate(agent_a, profile, req)
    eval_b = selector.evaluate_candidate(agent_b, profile, req)

    ranked = selector.rank_candidates([eval_a, eval_b])
    # Both identical scores -> deterministic tie-break selects higher ID lexicographically
    assert ranked[0].utility_score == ranked[1].utility_score
    assert ranked[0].agent_id == "agent-00000000-0000-0000-0000-000000000002"


def test_explainable_candidate_reasons_generation():
    """Verify human-readable rationale strings generated for eligible and ineligible candidates."""
    selector = DynamicAgentSelector()
    agent_ineligible = Agent(
        id="a_rej",
        name="RejectAgent",
        agent_type="CODING",
        capabilities=["python"],
        status=AgentStatus.INACTIVE.value,
        availability=AgentAvailability.BUSY.value,
        security_status=AgentSecurityStatus.NORMAL.value,
    )
    cand_eval = selector.evaluate_candidate(
        agent_ineligible, None, AgentSelectionRequest(required_capabilities=["rust"])
    )
    assert cand_eval.eligible is False
    assert "Missing required capabilities" in cand_eval.explanation
    assert "status is INACTIVE" in cand_eval.explanation
    assert "availability is BUSY" in cand_eval.explanation
