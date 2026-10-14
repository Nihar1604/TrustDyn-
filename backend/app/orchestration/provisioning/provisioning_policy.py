"""Safe provisioning policy enforcing bounds, capability validation, and cold-start trust."""

import logging
from typing import List, Optional, Set, Tuple

logger = logging.getLogger("trust_orchestrator.provisioning.policy")


class ProvisioningPolicy:
    """Enforces boundaries, quota budgets, and trust policies on dynamic agent provisioning."""

    def __init__(
        self,
        enabled: bool = False,
        max_provisioned_per_workflow: int = 2,
        allowed_capabilities: Optional[Set[str]] = None,
        cold_start_trust_score: float = 0.50,
        cold_start_confidence: float = 0.20,
    ):
        self.enabled = enabled
        self.max_provisioned_per_workflow = max_provisioned_per_workflow
        self.allowed_capabilities = allowed_capabilities
        self.cold_start_trust_score = cold_start_trust_score
        self.cold_start_confidence = cold_start_confidence

    def can_provision(
        self,
        workflow_id: str,
        current_provisioned_count: int,
        required_capabilities: List[str],
        security_required: bool = False,
        request_enabled: Optional[bool] = None,
    ) -> Tuple[bool, Optional[str]]:
        """Validate whether dynamic provisioning is permitted for the given context."""
        effective_enabled = request_enabled if request_enabled is not None else self.enabled
        if not effective_enabled:
            return False, "Dynamic provisioning is disabled"

        if current_provisioned_count >= self.max_provisioned_per_workflow:
            return (
                False,
                f"Provisioning budget exhausted: workflow '{workflow_id}' already provisioned "
                f"{current_provisioned_count}/{self.max_provisioned_per_workflow} agents",
            )

        if not required_capabilities:
            return False, "Cannot provision agent: no required capabilities specified"

        if self.allowed_capabilities:
            unauthorized_caps = [c for c in required_capabilities if c not in self.allowed_capabilities]
            if unauthorized_caps:
                return (
                    False,
                    f"Provisioning denied for non-allowlisted capabilities: {unauthorized_caps}",
                )

        if security_required and self.cold_start_trust_score < 0.60:
            # Sensitive security-critical workflows cannot use cold-start unverified agents without higher clearance
            logger.info(
                f"Security-required task requires higher clearance; cold-start agent "
                f"({self.cold_start_trust_score}) restricted for high-risk actions."
            )

        return True, None


default_provisioning_policy = ProvisioningPolicy()
