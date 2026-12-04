"""Research Agent implementation for information discovery, synthesis, and search."""

import json
import time
from typing import Any, Dict, Optional

from app.agents.base import BaseAgent


class ResearchAgent(BaseAgent):
    """Specialized agent for academic/web search, summarization, and domain research."""

    SYSTEM_PROMPT = (
        "You are a specialized Research AI Agent in the TrustDyn multi-agent system. "
        "Synthesize objective, accurate, structured academic and technical research findings based on "
        "the user task specification. "
        "Do not fabricate citations or claim live search tools were run if unavailable. "
        "Clearly distinguish inferred knowledge from empirical facts. "
        "Provide your response in structured format with clear summary and bulleted findings."
    )

    def __init__(
        self,
        agent_id: str = "mock-research-01",
        name: str = "ResearchAgent",
        capabilities: Optional[list] = None,
        provider: str = "mock",
        model_name: str = "mock-model",
        metadata: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            agent_id=agent_id,
            name=name,
            agent_type="research",
            capabilities=capabilities or ["research", "web_search", "summarization"],
            provider=provider,
            model_name=model_name,
            metadata=metadata,
        )

    async def execute(
        self,
        task: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute research task via live LLM provider or deterministic mock."""
        start_time = time.perf_counter()
        query = task.get("query") or task.get("prompt") or task.get("description", "")
        task_id = task.get("id")

        if self.is_live_mode():
            prompt_payload = f"Research Specification:\n{query}"
            if context:
                prompt_payload += f"\n\nContext Inputs:\n{json.dumps(context, indent=2, default=str)}"

            provider_res = await self._call_provider(
                prompt=prompt_payload,
                system_prompt=self.SYSTEM_PROMPT,
            )
            elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
            content = provider_res.content

            # Extract bullet findings from content
            raw_lines = [
                line.strip().lstrip("-*•123456789. ")
                for line in content.split("\n")
                if line.strip().startswith(("-", "*", "•", "1.", "2.", "3.", "4.", "5."))
            ]
            findings = [f for f in raw_lines if f][:5]
            if not findings:
                findings = [content[:250] + ("..." if len(content) > 250 else "")]

            res_dict = {
                "agent": self.name,
                "agent_id": self.agent_id,
                "agent_type": self.agent_type,
                "status": "success",
                "task_id": task_id,
                "provider": self.get_effective_provider_name(),
                "model_name": provider_res.model or self.get_effective_model_name(),
                "result": {
                    "summary": content,
                    "findings": findings,
                    "limitations": "Model-synthesized research; external web verification recommended.",
                    "sources_analyzed": len(findings),
                },
                "execution_time_ms": elapsed_ms,
            }
            if provider_res.token_usage:
                res_dict["token_usage"] = provider_res.token_usage.to_dict()
            return res_dict

        # Deterministic mock research response
        findings = [
            f"Synthesized comprehensive research finding on: '{query}'",
            "Identified 3 key architectural paradigms for multi-agent reliability.",
            "Cross-referenced academic trust models with dynamic scoring literature.",
        ]

        latency_ms = round((time.perf_counter() - start_time) * 1000 + 45.0, 2)
        return {
            "agent": self.name,
            "agent_id": self.agent_id,
            "agent_type": self.agent_type,
            "status": "success",
            "task_id": task_id,
            "provider": "mock",
            "model_name": "mock-model",
            "result": {
                "summary": f"Research synthesis successfully generated for topic: '{query}'",
                "findings": findings,
                "sources_analyzed": 5,
            },
            "execution_time_ms": latency_ms,
        }
