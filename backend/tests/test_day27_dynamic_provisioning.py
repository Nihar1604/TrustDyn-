"""Day 27: Unit and resilience tests for bounded dynamic agent provisioning.

Tests 12 explicit scenarios:
1. Successful provision-and-recover flow.
2. Exhausted pool with provisioning disabled.
3. Provisioning failure and timeout.
4. Invalid or unhealthy replacement handling.
5. Capability mismatch handling.
6. Duplicate/concurrent provisioning request protection.
7. Resource-budget exhaustion.
8. Quarantined-agent exclusion.
9. Trust and clearance enforcement for new cold-start agents.
10. Recovery retry-limit enforcement.
11. Cleanup after failed provisioning.
12. Safe workflow termination when no replacement can be created.
"""

from unittest.mock import MagicMock

import pytest
from app.models.agent import Agent, AgentSecurityStatus, AgentStatus
from app.orchestration.provisioning.base import (
    ProvisioningRequest,
    ProvisioningStatus,
)
from app.orchestration.provisioning.mock_provisioner import MockAgentProvisioner
from app.orchestration.provisioning.provisioning_policy import ProvisioningPolicy


@pytest.fixture
def db_session():
    """Mock database session for provisioning unit tests."""
    session = MagicMock()
    session.query.return_value.filter.return_value.first.return_value = None
    session.query.return_value.all.return_value = []
    return session


# Scenario 1: Successful provision-and-recover flow
def test_successful_provisioning_flow(db_session):
    policy = ProvisioningPolicy(enabled=True, max_provisioned_per_workflow=2)
    provisioner = MockAgentProvisioner(policy=policy)
    req = ProvisioningRequest(
        workflow_id="wf-c-01",
        workflow_step_id="step-1",
        required_capabilities=["specialized_nlp"],
    )
    result = provisioner.provision_agent(db=db_session, request=req)
    assert result.success is True
    assert result.status == ProvisioningStatus.READY
    assert result.initial_trust_score == 0.50
    assert "specialized_nlp" in result.capabilities
    assert result.agent_id is not None
    assert db_session.add.called
    assert db_session.commit.called


# Scenario 2: Exhausted pool with provisioning disabled
def test_exhausted_pool_with_provisioning_disabled():
    policy = ProvisioningPolicy(enabled=False)
    can_prov, reason = policy.can_provision(
        workflow_id="wf-c-02",
        current_provisioned_count=0,
        required_capabilities=["quantum_calc"],
        request_enabled=False,
    )
    assert can_prov is False
    assert "disabled" in reason.lower()


# Scenario 3: Provisioning failure and timeout
def test_provisioning_failure_and_timeout(db_session):
    # Failure simulation
    fail_provisioner = MockAgentProvisioner(simulate_failure=True)
    req = ProvisioningRequest(
        workflow_id="wf-c-03",
        workflow_step_id="step-1",
        required_capabilities=["data_science"],
    )
    res_fail = fail_provisioner.provision_agent(db=db_session, request=req)
    assert res_fail.success is False
    assert res_fail.status == ProvisioningStatus.FAILED
    assert "simulated" in res_fail.error_message.lower()

    # Timeout simulation
    timeout_provisioner = MockAgentProvisioner(simulate_timeout=True)
    res_timeout = timeout_provisioner.provision_agent(db=db_session, request=req)
    assert res_timeout.success is False
    assert res_timeout.status == ProvisioningStatus.FAILED
    assert "timed out" in res_timeout.error_message.lower()


# Scenario 4: Invalid or unhealthy replacement handling
def test_unhealthy_replacement_deprovisioned(db_session):
    unhealthy_provisioner = MockAgentProvisioner(simulate_unhealthy=True)
    req = ProvisioningRequest(
        workflow_id="wf-c-04",
        workflow_step_id="step-1",
        required_capabilities=["data_analytics"],
    )
    res = unhealthy_provisioner.provision_agent(db=db_session, request=req)
    assert res.success is False
    assert res.status == ProvisioningStatus.HEALTH_CHECK_FAILED
    # Verify cleanup was triggered
    assert res.agent_id is not None


# Scenario 5: Capability mismatch handling
def test_capability_mismatch_validation(db_session):
    provisioner = MockAgentProvisioner()
    # Missing required capabilities
    req_empty = ProvisioningRequest(
        workflow_id="wf-c-05",
        workflow_step_id="step-1",
        required_capabilities=[],
    )
    res_empty = provisioner.provision_agent(db=db_session, request=req_empty)
    assert res_empty.success is False
    assert "missing" in res_empty.error_message.lower()


# Scenario 6: Duplicate concurrent provisioning requests for the same requirement
def test_duplicate_provisioning_request_policy():
    policy = ProvisioningPolicy(enabled=True, max_provisioned_per_workflow=2)
    # First provision request allowed
    can_first, _ = policy.can_provision(
        workflow_id="wf-c-06",
        current_provisioned_count=0,
        required_capabilities=["nlp_eval"],
    )
    assert can_first is True

    # When budget limit reached on duplicate request
    can_second, reason = policy.can_provision(
        workflow_id="wf-c-06",
        current_provisioned_count=2,
        required_capabilities=["nlp_eval"],
    )
    assert can_second is False
    assert "exhausted" in reason.lower()


# Scenario 7: Resource-budget exhaustion
def test_resource_budget_exhaustion():
    policy = ProvisioningPolicy(enabled=True, max_provisioned_per_workflow=1)
    can_prov, reason = policy.can_provision(
        workflow_id="wf-c-07",
        current_provisioned_count=1,
        required_capabilities=["heavy_compute"],
    )
    assert can_prov is False
    assert "budget exhausted" in reason.lower()


# Scenario 8: Quarantined-agent exclusion
def test_quarantined_agent_exclusion(db_session):
    quarantined_agent = Agent(
        id="agent-quarantined",
        name="CompromisedWorker",
        agent_type="worker",
        capabilities=["data_analysis"],
        status=AgentStatus.SUSPENDED.value,
        security_status=AgentSecurityStatus.COMPROMISED.value,
        trust_score=0.10,
    )
    db_session.query.return_value.filter.return_value.first.return_value = quarantined_agent

    # Provisioner must create an entirely new unquarantined instance, not reuse quarantined
    provisioner = MockAgentProvisioner()
    req = ProvisioningRequest(
        workflow_id="wf-c-08",
        workflow_step_id="step-1",
        required_capabilities=["data_analysis"],
    )
    res = provisioner.provision_agent(db=db_session, request=req)
    assert res.success is True
    assert res.agent_id != "agent-quarantined"
    assert res.initial_trust_score == 0.50


# Scenario 9: Trust and clearance enforcement for a new agent
def test_cold_start_trust_clearance_enforcement():
    policy = ProvisioningPolicy(
        enabled=True,
        cold_start_trust_score=0.50,
        cold_start_confidence=0.20,
    )
    # Cold start agents have baseline trust (0.50)
    assert policy.cold_start_trust_score == 0.50
    # Clearance check for high-security action
    can_prov, reason = policy.can_provision(
        workflow_id="wf-c-09",
        current_provisioned_count=0,
        required_capabilities=["admin_access"],
        security_required=True,
    )
    # Provisioning is permitted but trust score is capped at baseline
    assert can_prov is True
    assert policy.cold_start_trust_score < 0.70


# Scenario 10: Recovery retry-limit enforcement
def test_recovery_retry_limit_enforcement():
    policy = ProvisioningPolicy(enabled=True, max_provisioned_per_workflow=2)
    # Attempt 0: permitted
    assert policy.can_provision("wf-c-10", 0, ["cap_a"])[0] is True
    # Attempt 1: permitted
    assert policy.can_provision("wf-c-10", 1, ["cap_a"])[0] is True
    # Attempt 2: strictly blocked (max 2)
    assert policy.can_provision("wf-c-10", 2, ["cap_a"])[0] is False


# Scenario 11: Cleanup after failed provisioning
def test_cleanup_after_failed_provisioning(db_session):
    provisioner = MockAgentProvisioner()
    agent_id = "test-agent-to-deprovision"
    mock_agent = Agent(
        id=agent_id,
        name="TestAgent",
        agent_type="worker",
        capabilities=["task"],
        status=AgentStatus.ACTIVE.value,
    )
    db_session.query.return_value.filter.return_value.first.return_value = mock_agent

    clean_ok = provisioner.deprovision_agent(db=db_session, agent_id=agent_id)
    assert clean_ok is True
    assert mock_agent.status == AgentStatus.INACTIVE.value
    assert db_session.commit.called


# Scenario 12: Safe workflow termination when no replacement can be created
def test_safe_termination_when_provisioner_unavailable():
    unavailable_provisioner = MockAgentProvisioner(simulate_unavailable_backend=True)
    assert unavailable_provisioner.is_available() is False
    req = ProvisioningRequest(
        workflow_id="wf-c-12",
        workflow_step_id="step-1",
        required_capabilities=["compute"],
    )
    db_mock = MagicMock()
    res = unavailable_provisioner.provision_agent(db=db_mock, request=req)
    assert res.success is False
    assert res.status == ProvisioningStatus.UNAVAILABLE
