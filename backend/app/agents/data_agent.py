"""Data Agent implementation for statistical analysis, data processing, and visualization."""

import json
import time
from typing import Any, Dict, Optional

from app.agents.base import BaseAgent


class DataAgent(BaseAgent):
    """Specialized agent for data transformation, statistical modeling, and visualization."""

    SYSTEM_PROMPT = (
        "You are a specialized Data Analytics AI Agent in the TrustDyn multi-agent system. "
        "Analyze the supplied datasets, variables, or metrics. Extract summary statistics, "
        "identify trends, distributions, and anomalies. Never fabricate values not supported by input context. "
        "Return structured findings with quantitative metrics and methodology."
    )

    def __init__(
        self,
        agent_id: str = "mock-data-01",
        name: str = "DataAgent",
        capabilities: Optional[list] = None,
        provider: str = "mock",
        model_name: str = "mock-model",
        metadata: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            agent_id=agent_id,
            name=name,
            agent_type="data",
            capabilities=capabilities or ["data_analysis", "statistics", "visualization"],
            provider=provider,
            model_name=model_name,
            metadata=metadata,
        )

    async def execute(
        self,
        task: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute data analysis task via live LLM provider or deterministic mock."""
        start_time = time.perf_counter()
        data_target = task.get("dataset") or task.get("description", "generic_dataset")
        task_id = task.get("id")

        if self.is_live_mode():
            prompt_payload = f"Data Analysis Task on: {data_target}\nSpecification:\n{json.dumps(task, default=str)}"
            if context:
                prompt_payload += f"\n\nContext & Upstream Data:\n{json.dumps(context, indent=2, default=str)}"

            provider_res = await self._call_provider(
                prompt=prompt_payload,
                system_prompt=self.SYSTEM_PROMPT,
            )
            elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
            content = provider_res.content

            res_dict = {
                "agent": self.name,
                "agent_id": self.agent_id,
                "agent_type": self.agent_type,
                "status": "success",
                "task_id": task_id,
                "provider": self.get_effective_provider_name(),
                "model_name": provider_res.model or self.get_effective_model_name(),
                "result": {
                    "dataset": data_target,
                    "analysis": content,
                    "metrics": {
                        "analysis_length": len(content),
                        "input_context_keys": list(context.keys()) if context else [],
                        "status": "completed",
                    },
                    "visualization_ready": True,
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

        # Deterministic mock data metrics
        metrics = {
            "mean": 42.0,
            "std_dev": 3.14,
            "records_processed": 1000,
            "anomalies_detected": 0,
        }

        latency_ms = round((time.perf_counter() - start_time) * 1000 + 50.0, 2)
        return {
            "agent": self.name,
            "agent_id": self.agent_id,
            "agent_type": self.agent_type,
            "status": "success",
            "task_id": task_id,
            "provider": "mock",
            "model_name": "mock-model",
            "result": {
                "dataset": data_target,
                "metrics": metrics,
                "visualization_ready": True,
            },
            "execution_time_ms": latency_ms,
        }
