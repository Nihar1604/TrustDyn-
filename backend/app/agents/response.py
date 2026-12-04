"""Standardized, normalized response structure for all agent executions."""

from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class TokenUsage:
    """Token consumption telemetry for LLM-backed agent executions."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    cached_tokens: int = 0
    reasoning_tokens: int = 0

    def to_dict(self, include_details: bool = False) -> Dict[str, int]:
        d = {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
        }
        if include_details or self.cached_tokens > 0 or self.reasoning_tokens > 0:
            d["cached_tokens"] = self.cached_tokens
            d["reasoning_tokens"] = self.reasoning_tokens
        return d


@dataclass
class AgentExecutionResponse:
    """Provider-independent normalized agent execution response.

    Standardizes output format across mock agents, local LLMs, and cloud API providers,
    ensuring downstream orchestration, telemetry, trust, and risk engines receive
    consistent data structures without provider-specific leakage.
    """

    status: str  # "success", "failed", "error", "timeout"
    output: Any  # Synthesized result, code snippet, analysis dict, or text
    execution_time_ms: float
    agent_id: str
    agent_name: str
    agent_type: str
    provider: str
    model_name: str
    task_id: Optional[str] = None
    token_usage: Optional[TokenUsage] = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary matching the existing orchestrator expected schema."""
        d: Dict[str, Any] = {
            "status": self.status,
            "agent": self.agent_name,
            "agent_id": self.agent_id,
            "agent_type": self.agent_type,
            "provider": self.provider,
            "model_name": self.model_name,
            "execution_time_ms": round(self.execution_time_ms, 2),
            "result": self.output,
            "error": self.error,
            "metadata": self.metadata,
        }
        if self.task_id:
            d["task_id"] = self.task_id
        if self.token_usage:
            d["token_usage"] = self.token_usage.to_dict()
        return d
