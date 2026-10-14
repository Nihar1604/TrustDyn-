"""Deterministic offline mock agent provisioner for local development and resilience tests."""

import logging
import time
import uuid
from typing import Optional

from app.models.agent import Agent, AgentSecurityStatus, AgentStatus
from app.models.trust import AgentTrustProfile
from app.orchestration.provisioning.base import (
    BaseAgentProvisioner,
    ProvisioningRequest,
    ProvisioningResult,
    ProvisioningStatus,
)
from app.orchestration.provisioning.provisioning_policy import (
    ProvisioningPolicy,
    default_provisioning_policy,
)
from sqlalchemy.orm import Session

logger = logging.getLogger("trust_orchestrator.provisioning.mock")


class MockAgentProvisioner(BaseAgentProvisioner):
    """Offline, deterministic agent provisioner simulating success, failures, timeouts, and health checks."""

    def __init__(
        self,
        policy: Optional[ProvisioningPolicy] = None,
        simulate_failure: bool = False,
        simulate_timeout: bool = False,
        simulate_unhealthy: bool = False,
        simulate_unavailable_backend: bool = False,
    ):
        self.policy = policy or default_provisioning_policy
        self.simulate_failure = simulate_failure
        self.simulate_timeout = simulate_timeout
        self.simulate_unhealthy = simulate_unhealthy
        self.simulate_unavailable_backend = simulate_unavailable_backend
        self._active_instances = {}

    def is_available(self) -> bool:
        """Return True unless simulating an unavailable backend."""
        return not self.simulate_unavailable_backend

    def health_check(self, agent_id: str) -> bool:
        """Check instance health: fails if simulate_unhealthy is True."""
        if self.simulate_unhealthy:
            return False
        return agent_id in self._active_instances or True

    def provision_agent(
        self,
        db: Session,
        request: ProvisioningRequest,
    ) -> ProvisioningResult:
        """Provision, health-check, and register a synthetic agent satisfying request capabilities."""
        start_time = time.perf_counter()

        # Check backend availability
        if not self.is_available():
            return ProvisioningResult(
                success=False,
                status=ProvisioningStatus.UNAVAILABLE,
                error_message="Mock provisioning backend is currently unavailable",
                backend_type="mock",
                provisioning_time_ms=(time.perf_counter() - start_time) * 1000.0,
            )

        # Check timeout simulation
        if self.simulate_timeout:
            return ProvisioningResult(
                success=False,
                status=ProvisioningStatus.FAILED,
                error_message=f"Provisioning timed out after {request.max_timeout_seconds:.1f}s",
                backend_type="mock",
                provisioning_time_ms=(time.perf_counter() - start_time) * 1000.0,
            )

        # Check general failure simulation
        if self.simulate_failure:
            return ProvisioningResult(
                success=False,
                status=ProvisioningStatus.FAILED,
                error_message="Simulated mock provisioning failure",
                backend_type="mock",
                provisioning_time_ms=(time.perf_counter() - start_time) * 1000.0,
            )

        # Capability validation
        if not request.required_capabilities:
            return ProvisioningResult(
                success=False,
                status=ProvisioningStatus.FAILED,
                error_message="Missing required capabilities for provisioning request",
                backend_type="mock",
                provisioning_time_ms=(time.perf_counter() - start_time) * 1000.0,
            )

        agent_id = f"prov-agent-{uuid.uuid4().hex[:8]}"
        primary_cap = request.required_capabilities[0]
        agent_name = f"Dynamic-{primary_cap.title().replace('_', '')}-{agent_id[-4:]}"

        # Register instance in DB with cold-start trust
        cold_trust = self.policy.cold_start_trust_score
        cold_conf = self.policy.cold_start_confidence

        new_agent = Agent(
            id=agent_id,
            name=agent_name,
            description=f"Dynamically provisioned agent specialized in {request.required_capabilities}",
            agent_type="dynamic_worker",
            capabilities=request.required_capabilities,
            status=AgentStatus.ACTIVE.value,
            security_status=AgentSecurityStatus.NORMAL.value,
            trust_score=cold_trust,
        )
        db.add(new_agent)

        # Create corresponding initial trust profile
        new_profile = AgentTrustProfile(
            agent_id=agent_id,
            current_score=cold_trust,
            confidence=cold_conf,
            task_success_score=cold_trust,
            reliability_score=cold_trust,
            consistency_score=cold_trust,
            latency_score=cold_trust,
            security_score=cold_trust,
            resource_score=cold_trust,
        )
        db.add(new_profile)
        db.commit()
        db.refresh(new_agent)

        self._active_instances[agent_id] = {
            "name": agent_name,
            "capabilities": request.required_capabilities,
            "created_at": time.time(),
        }

        # Step: Health Check
        if not self.health_check(agent_id):
            logger.warning(f"Provisioned agent '{agent_id}' failed initial health check. Cleaning up.")
            self.deprovision_agent(db, agent_id)
            return ProvisioningResult(
                success=False,
                agent_id=agent_id,
                agent_name=agent_name,
                status=ProvisioningStatus.HEALTH_CHECK_FAILED,
                error_message="Health check failed for freshly provisioned agent",
                backend_type="mock",
                provisioning_time_ms=(time.perf_counter() - start_time) * 1000.0,
            )

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        logger.info(
            f"Successfully provisioned agent '{agent_name}' ({agent_id}) "
            f"with capabilities={request.required_capabilities} in {elapsed_ms:.1f}ms"
        )

        return ProvisioningResult(
            success=True,
            agent_id=agent_id,
            agent_name=agent_name,
            status=ProvisioningStatus.READY,
            initial_trust_score=cold_trust,
            capabilities=request.required_capabilities,
            backend_type="mock",
            provisioning_time_ms=elapsed_ms,
            metadata={"cold_start_confidence": cold_conf},
        )

    def deprovision_agent(self, db: Session, agent_id: str) -> bool:
        """Safely clean up and deactivate a provisioned instance."""
        try:
            agent = db.query(Agent).filter(Agent.id == agent_id).first()
            if agent:
                agent.status = AgentStatus.INACTIVE.value
                db.commit()
            self._active_instances.pop(agent_id, None)
            return True
        except Exception as exc:
            logger.error(f"Error deprovisioning agent '{agent_id}': {exc}")
            return False
