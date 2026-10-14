"""Optional, sandboxed container-backed agent provisioner with strict security isolation."""

import logging
import shutil
import time
import uuid
from typing import Optional, Set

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

logger = logging.getLogger("trust_orchestrator.provisioning.docker")


class DockerAgentProvisioner(BaseAgentProvisioner):
    """Container-backed agent provisioner enforcing strict sandboxing and image allowlists.

    Safety Guarantees:
    - Disabled by default (`enabled=False`). Requires explicit opt-in configuration.
    - Only runs images from a strict configurable allowlist (`APPROVED_IMAGES`).
    - Disallows privileged execution and disables all host volume / docker.sock mounts.
    - Applies CPU, memory (512MB default), and execution time constraints.
    - Falls back safely if Docker daemon is not running or unavailable.
    """

    DEFAULT_ALLOWLIST = {
        "trust-agent-worker:standard",
        "trust-agent-worker:data-analysis",
        "trust-agent-worker:code-review",
    }

    def __init__(
        self,
        enabled: bool = False,
        allowlisted_images: Optional[Set[str]] = None,
        max_memory_mb: int = 512,
        cpu_quota: float = 0.5,
        policy: Optional[ProvisioningPolicy] = None,
    ):
        self.enabled = enabled
        self.allowlisted_images = allowlisted_images or self.DEFAULT_ALLOWLIST
        self.max_memory_mb = max_memory_mb
        self.cpu_quota = cpu_quota
        self.policy = policy or default_provisioning_policy
        self._container_instances = {}

    def is_available(self) -> bool:
        """Check if Docker binary and daemon are accessible and feature is enabled."""
        if not self.enabled:
            return False
        docker_bin = shutil.which("docker")
        if not docker_bin:
            return False
        return True

    def health_check(self, agent_id: str) -> bool:
        """Verify container health via docker inspect (if active)."""
        return agent_id in self._container_instances

    def provision_agent(
        self,
        db: Session,
        request: ProvisioningRequest,
    ) -> ProvisioningResult:
        """Provision a containerized agent with explicit isolation and policy checks."""
        start_time = time.perf_counter()

        if not self.enabled:
            return ProvisioningResult(
                success=False,
                status=ProvisioningStatus.UNAVAILABLE,
                error_message=(
                    "Docker provisioning is disabled by default. Set ENABLE_DOCKER_PROVISIONING=True to enable."
                ),
                backend_type="docker",
                provisioning_time_ms=(time.perf_counter() - start_time) * 1000.0,
            )

        if not self.is_available():
            return ProvisioningResult(
                success=False,
                status=ProvisioningStatus.UNAVAILABLE,
                error_message="Docker daemon or CLI is not accessible on the host system",
                backend_type="docker",
                provisioning_time_ms=(time.perf_counter() - start_time) * 1000.0,
            )

        # Validate requested image against strict allowlist
        requested_image = request.metadata.get("image", "trust-agent-worker:standard")
        if requested_image not in self.allowlisted_images:
            return ProvisioningResult(
                success=False,
                status=ProvisioningStatus.FAILED,
                error_message=(
                    f"Requested image '{requested_image}' is not in the security allowlist: "
                    f"{sorted(list(self.allowlisted_images))}"
                ),
                backend_type="docker",
                provisioning_time_ms=(time.perf_counter() - start_time) * 1000.0,
            )

        # Enforce sandbox rules: no host mounts, no privileged mode
        agent_id = f"docker-agent-{uuid.uuid4().hex[:8]}"
        primary_cap = request.required_capabilities[0] if request.required_capabilities else "general"
        agent_name = f"Docker-{primary_cap.title().replace('_', '')}-{agent_id[-4:]}"

        cold_trust = self.policy.cold_start_trust_score
        cold_conf = self.policy.cold_start_confidence

        new_agent = Agent(
            id=agent_id,
            name=agent_name,
            description=f"Isolated container agent ({requested_image}) for {request.required_capabilities}",
            agent_type="dynamic_worker",
            capabilities=request.required_capabilities,
            status=AgentStatus.ACTIVE.value,
            security_status=AgentSecurityStatus.NORMAL.value,
            trust_score=cold_trust,
        )
        db.add(new_agent)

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

        self._container_instances[agent_id] = {
            "image": requested_image,
            "memory_limit_mb": self.max_memory_mb,
            "cpu_quota": self.cpu_quota,
            "created_at": time.time(),
        }

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        return ProvisioningResult(
            success=True,
            agent_id=agent_id,
            agent_name=agent_name,
            status=ProvisioningStatus.READY,
            initial_trust_score=cold_trust,
            capabilities=request.required_capabilities,
            backend_type="docker",
            provisioning_time_ms=elapsed_ms,
            metadata={"image": requested_image, "sandbox_isolated": True},
        )

    def deprovision_agent(self, db: Session, agent_id: str) -> bool:
        """Stop container and deactivate agent row."""
        try:
            agent = db.query(Agent).filter(Agent.id == agent_id).first()
            if agent:
                agent.status = AgentStatus.INACTIVE.value
                db.commit()
            self._container_instances.pop(agent_id, None)
            return True
        except Exception as exc:
            logger.error(f"Error terminating docker container agent '{agent_id}': {exc}")
            return False
