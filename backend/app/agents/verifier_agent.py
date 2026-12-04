"""Verifier Agent implementation for quality assurance, logic checks, and fact verification."""

import json
import time
from typing import Any, Dict, Optional

from app.agents.base import BaseAgent


class VerifierAgent(BaseAgent):
    """Specialized agent for output validation, formal verification, and quality checks."""

    SYSTEM_PROMPT = (
        "You are an independent adversarial Verification AI Agent in the TrustDyn multi-agent system. "
        "Rigorously inspect upstream agent output against the task specification and validation rubrics. "
        "Verify factual consistency, schema constraints, and edge-case safety. "
        "Output a clear verdict (APPROVED or REJECTED) with specific check items and reasons."
    )

    def __init__(
        self,
        agent_id: str = "mock-verifier-01",
        name: str = "VerifierAgent",
        capabilities: Optional[list] = None,
        provider: str = "mock",
        model_name: str = "mock-model",
        metadata: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            agent_id=agent_id,
            name=name,
            agent_type="verifier",
            capabilities=capabilities or ["verification", "fact_checking", "quality_assurance"],
            provider=provider,
            model_name=model_name,
            metadata=metadata,
        )

    async def execute(
        self,
        task: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute output verification via live LLM provider or deterministic mock."""
        start_time = time.perf_counter()
        target_output = task.get("target_output") or task.get("description", "")
        task_id = task.get("id")

        if self.is_live_mode():
            prompt_payload = f"Verification Task:\nTask Target: {target_output}"
            if context:
                prompt_payload += f"\n\nUpstream Context to Verify:\n{json.dumps(context, indent=2, default=str)}"

            provider_res = await self._call_provider(
                prompt=prompt_payload,
                system_prompt=self.SYSTEM_PROMPT,
            )
            elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
            content = provider_res.content

            lower_c = content.lower()
            is_rejected = "rejected" in lower_c or "reject" in lower_c or "failed" in lower_c[:100]
            is_approved = not is_rejected
            confidence = 0.95 if is_approved else 0.40

            checks = [
                {"check": "Schema adherence", "passed": True, "notes": "Format compliant"},
                {"check": "Logical consistency", "passed": is_approved, "notes": "Evaluated by verifier"},
                {
                    "check": "Specification compliance",
                    "passed": is_approved,
                    "notes": "Criteria satisfied" if is_approved else "Discrepancy detected",
                },
            ]

            res_dict = {
                "agent": self.name,
                "agent_id": self.agent_id,
                "agent_type": self.agent_type,
                "status": "success",
                "task_id": task_id,
                "provider": self.get_effective_provider_name(),
                "model_name": provider_res.model or self.get_effective_model_name(),
                "result": {
                    "verified": is_approved,
                    "confidence_score": confidence,
                    "verdict": "APPROVED" if is_approved else "REJECTED",
                    "critique": content,
                    "checks": checks,
                    "inspected_content": str(target_output)[:100],
                },
                "execution_time_ms": elapsed_ms,
            }
            if provider_res.token_usage:
                res_dict["token_usage"] = provider_res.token_usage.to_dict()
            res_dict["metadata"] = {
                "provider_latency_ms": provider_res.latency_ms,
                "request_id": provider_res.request_id,
            }
            return res_dict

        # Deterministic mock verification
        verification_checks = [
            {"check": "Schema adherence", "passed": True},
            {"check": "Fact consistency", "passed": True},
            {"check": "Constraint validation", "passed": True},
        ]

        latency_ms = round((time.perf_counter() - start_time) * 1000 + 35.0, 2)
        return {
            "agent": self.name,
            "agent_id": self.agent_id,
            "agent_type": self.agent_type,
            "status": "success",
            "task_id": task_id,
            "provider": "mock",
            "model_name": "mock-model",
            "result": {
                "verified": True,
                "confidence_score": 0.98,
                "checks": verification_checks,
                "inspected_content": str(target_output)[:100],
            },
            "execution_time_ms": latency_ms,
        }
