"""Base interfaces and result schemas for multi-stage semantic guardrails."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from app.models.security import SecurityActionTaken
from app.schemas.security import SecurityCheckRequest
from pydantic import BaseModel, ConfigDict, Field


class SemanticGuardrailResult(BaseModel):
    """Structured inspection outcome from semantic guardrails."""

    passed: bool = Field(..., description="True if semantic inspection allows the request")
    risk_score: float = Field(default=0.0, ge=0.0, le=1.0, description="Evaluated semantic threat score [0.0, 1.0]")
    action: SecurityActionTaken = Field(default=SecurityActionTaken.ALLOW, description="Enforced policy action")
    guardrail_type: str = Field(..., description="Type of guardrail (e.g. multi_stage, local_model)")
    detected_patterns: List[str] = Field(
        default_factory=list, description="Specific threat signatures or correlation patterns detected"
    )
    reasons: List[str] = Field(default_factory=list, description="Human-readable explanation of findings")
    source: str = Field(
        default="rule", description="Evaluation source: rule, multi_stage_analyzer, local_model, fallback"
    )
    workflow_id: Optional[str] = None
    step_id: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(from_attributes=True)


class BaseSemanticGuardrail(ABC):
    """Abstract interface for semantic security inspection of multi-step workflow context."""

    @abstractmethod
    def inspect_workflow_context(
        self,
        request: SecurityCheckRequest,
        prior_steps: Optional[List[Dict[str, Any]]] = None,
    ) -> SemanticGuardrailResult:
        """Inspect the current step payload along with bounded prior workflow history."""
        pass
