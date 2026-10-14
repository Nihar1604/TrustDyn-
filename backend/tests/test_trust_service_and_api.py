"""Integration and API tests for Trust Service, Profile persistence, Audit Events, and REST Endpoints."""

import pytest
from fastapi import status
from fastapi.testclient import TestClient


def test_agent_trust_cold_start_profile(client: TestClient):
    """Test retrieving trust profile for a newly registered agent creates a cold-start profile."""
    # 1. Register a new agent
    agent_res = client.post(
        "/api/v1/agents",
        json={
            "name": "TrustEvalAgent",
            "agent_type": "RESEARCH",
            "capabilities": ["research", "analysis"],
        },
    )
    assert agent_res.status_code == status.HTTP_201_CREATED
    agent_id = agent_res.json()["id"]

    # 2. Get Trust Profile
    profile_res = client.get(f"/api/v1/trust/agents/{agent_id}")
    assert profile_res.status_code == status.HTTP_200_OK
    profile_data = profile_res.json()

    assert profile_data["agent_id"] == agent_id
    assert profile_data["trust_score"] == 0.70  # default initial trust
    assert profile_data["trust_level"] == "HIGH"
    assert profile_data["confidence"] == 0.0  # 0 samples
    assert profile_data["sample_count"] == 0
    assert profile_data["components"]["task_success"] == 1.0


def test_agent_trust_update_lifecycle_flow(client: TestClient):
    """Test full observation submission flow: Success -> Failure -> Timeout -> Security Violation."""
    # 1. Register agent
    agent_res = client.post(
        "/api/v1/agents",
        json={
            "name": "LifecycleTrustAgent",
            "agent_type": "CODING",
            "capabilities": ["python", "testing"],
        },
    )
    agent_id = agent_res.json()["id"]

    # 2. Observation 1: Fast Successful Task
    obs1_res = client.post(
        f"/api/v1/trust/agents/{agent_id}/update",
        json={
            "task_success": True,
            "execution_latency_ms": 350.0,
            "resource_usage": {"cpu_percent": 25, "memory_mb": 512},
        },
    )
    assert obs1_res.status_code == status.HTTP_200_OK
    data1 = obs1_res.json()

    # Trust increases from 0.70
    assert data1["profile"]["trust_score"] > 0.70
    assert data1["profile"]["sample_count"] == 1
    assert data1["profile"]["confidence"] > 0.0
    assert data1["event"]["event_type"] == "TASK_SUCCESS"
    assert data1["event"]["score_delta"] > 0.0
    score_after_success = data1["profile"]["trust_score"]

    # 3. Observation 2: Failed Task
    obs2_res = client.post(
        f"/api/v1/trust/agents/{agent_id}/update",
        json={
            "task_success": False,
            "execution_latency_ms": 800.0,
        },
    )
    assert obs2_res.status_code == status.HTTP_200_OK
    data2 = obs2_res.json()

    # Trust decreases
    assert data2["profile"]["trust_score"] < score_after_success
    assert data2["profile"]["sample_count"] == 2
    assert data2["event"]["event_type"] == "TASK_FAILURE"
    assert data2["event"]["score_delta"] < 0.0
    score_after_fail = data2["profile"]["trust_score"]

    # 4. Observation 3: Execution Timeout
    obs3_res = client.post(
        f"/api/v1/trust/agents/{agent_id}/update",
        json={
            "task_success": False,
            "is_timeout": True,
            "execution_latency_ms": 5500.0,
        },
    )
    assert obs3_res.status_code == status.HTTP_200_OK
    data3 = obs3_res.json()

    assert data3["profile"]["trust_score"] < score_after_fail
    assert data3["event"]["event_type"] == "TASK_TIMEOUT"
    score_after_timeout = data3["profile"]["trust_score"]

    # 5. Observation 4: Security Violation
    obs4_res = client.post(
        f"/api/v1/trust/agents/{agent_id}/update",
        json={
            "task_success": False,
            "security_event": "PROMPT_INJECTION_VIOLATION",
        },
    )
    assert obs4_res.status_code == status.HTTP_200_OK
    data4 = obs4_res.json()

    assert data4["profile"]["trust_score"] < score_after_timeout
    assert data4["event"]["event_type"] == "SECURITY_VIOLATION"
    assert data4["event"]["severity"] == "CRITICAL"
    assert data4["event"]["score_delta"] <= -0.10

    # 6. Verify Trust History contains all 4 audit events
    hist_res = client.get(f"/api/v1/trust/agents/{agent_id}/history")
    assert hist_res.status_code == status.HTTP_200_OK
    events = hist_res.json()
    assert len(events) == 4
    event_types = [e["event_type"] for e in events]
    assert "SECURITY_VIOLATION" in event_types
    assert "TASK_TIMEOUT" in event_types
    assert "TASK_FAILURE" in event_types
    assert "TASK_SUCCESS" in event_types

    # 7. Verify Agent record in registry has synchronized trust score
    agent_get = client.get(f"/api/v1/agents/{agent_id}").json()
    assert pytest.approx(agent_get["trust_score"], rel=1e-2) == data4["profile"]["trust_score"]
    assert agent_get["total_tasks"] == 4
    assert agent_get["successful_tasks"] == 1
    assert agent_get["failed_tasks"] == 3


def test_list_all_agent_trust_profiles(client: TestClient):
    """Test listing trust profiles across all registered agents."""
    client.post(
        "/api/v1/agents",
        json={"name": "AgentA", "agent_type": "DATA", "capabilities": ["data"]},
    )
    client.post(
        "/api/v1/agents",
        json={"name": "AgentB", "agent_type": "SECURITY", "capabilities": ["security"]},
    )

    res = client.get("/api/v1/trust/agents")
    assert res.status_code == status.HTTP_200_OK
    profiles = res.json()
    assert len(profiles) >= 2
    assert all("trust_score" in p for p in profiles)
    assert all("confidence" in p for p in profiles)


def test_recalculate_trust_endpoint(client: TestClient):
    """Test recalculating trust applying time-decay."""
    agent_res = client.post(
        "/api/v1/agents",
        json={"name": "DecayTestAgent", "agent_type": "VERIFIER", "capabilities": ["verification"]},
    )
    agent_id = agent_res.json()["id"]

    recalc_res = client.post(f"/api/v1/trust/agents/{agent_id}/recalculate")
    assert recalc_res.status_code == status.HTTP_200_OK
    recalc_data = recalc_res.json()
    assert recalc_data["profile"]["agent_id"] == agent_id
    assert "time_decay_applied" in recalc_data["explanation"]


def test_trust_observation_with_workflow_step_link(client: TestClient):
    """Test trust observation linked with workflow_id and workflow_step_id."""
    # 1. Create task, workflow, and agent
    task_res = client.post(
        "/api/v1/tasks",
        json={"description": "Analyze performance statistics and audit security"},
    )
    task_id = task_res.json()["id"]

    wf_res = client.post("/api/v1/workflows", json={"task_id": task_id})
    wf_id = wf_res.json()["id"]
    step_id = wf_res.json()["steps"][0]["id"]

    agent_res = client.post(
        "/api/v1/agents",
        json={"name": "StepExecAgent", "agent_type": "DATA", "capabilities": ["data_analysis"]},
    )
    agent_id = agent_res.json()["id"]

    # 2. Submit workflow-linked trust observation
    obs_res = client.post(
        f"/api/v1/trust/agents/{agent_id}/update",
        json={
            "task_success": True,
            "execution_latency_ms": 420.0,
            "workflow_id": wf_id,
            "workflow_step_id": step_id,
            "custom_reason": "Completed Step 1 successfully during workflow execution",
        },
    )
    assert obs_res.status_code == status.HTTP_200_OK
    data = obs_res.json()
    assert data["event"]["workflow_id"] == wf_id
    assert data["event"]["workflow_step_id"] == step_id
    assert "Completed Step 1 successfully" in data["event"]["reason"]
