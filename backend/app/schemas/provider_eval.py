"""Pydantic schemas for standardized provider evaluation and cost/latency benchmarking."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ProviderEvalRequest(BaseModel):
    """Configuration options for initiating a real or mock provider evaluation trial."""

    provider: str = Field(default="mock", description="Provider ID: mock, groq, openai, ollama, anthropic")
    model_name: Optional[str] = Field(default=None, description="Optional target model override")
    prompts: Optional[List[str]] = Field(
        default=None,
        description="Optional list of test prompts to evaluate. Defaults to a standard 5-task benchmark battery.",
    )
    max_calls: int = Field(default=5, ge=1, le=50, description="Maximum number of calls to execute")
    max_cost_budget_usd: float = Field(
        default=0.50,
        ge=0.0,
        le=10.0,
        description="Budget ceiling in USD; execution halts early if cumulative cost reaches this limit",
    )
    timeout_seconds: float = Field(default=15.0, ge=1.0, le=60.0, description="Per-request timeout limit")
    temperature: float = Field(default=0.2, ge=0.0, le=1.0, description="Model sampling temperature")
    api_key_override: Optional[str] = Field(
        default=None,
        description="Optional one-time API key override (never stored or logged)",
    )


class ProviderEvalCallRecord(BaseModel):
    """Raw telemetry record for an individual provider execution trial."""

    call_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    provider: str
    model: str = Field(default="mock-model", description="Model identifier")
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    latency_ms: float
    time_to_first_token_ms: Optional[float] = None
    cost_estimate_usd: Optional[float] = None
    success: bool
    status_code: Optional[int] = None
    error_message: Optional[str] = None
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ProviderEvalSummary(BaseModel):
    """Synthesized results and distribution statistics from a provider evaluation suite."""

    eval_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    provider: str
    model: str = Field(default="mock-model", description="Model identifier")
    total_calls: int
    successful_calls: int
    failed_calls: int
    success_rate: float
    mean_latency_ms: float
    median_latency_ms: float
    p95_latency_ms: float
    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int
    total_estimated_cost_usd: float
    budget_exceeded: bool
    is_mock: bool
    configured: bool
    raw_records: List[ProviderEvalCallRecord]
    notes: str
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    model_config = ConfigDict(populate_by_name=True)
