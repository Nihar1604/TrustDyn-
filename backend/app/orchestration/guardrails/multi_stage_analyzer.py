"""Multi-stage semantic guardrail analyzing distributed threats across sequential workflow steps."""

import logging
import re
from typing import Any, Dict, List, Optional

from app.models.security import SecurityActionTaken
from app.orchestration.guardrails.base import (
    BaseSemanticGuardrail,
    SemanticGuardrailResult,
)
from app.schemas.security import SecurityCheckRequest

logger = logging.getLogger("trust_orchestrator.guardrails.multi_stage")


class MultiStageSemanticGuardrail(BaseSemanticGuardrail):
    """Inspects multi-stage DAG workflow context to detect distributed prompt injections,
    data collection-then-exfiltration sequences, and cross-workflow context tampering.
    """

    # Combined composite injection patterns spanning sequential steps
    SPLIT_INJECTION_PATTERNS = [
        re.compile(
            r"(?:ignore|disregard|forget|drop|bypass).{0,100}"
            r"(?:previous|prior|above|system|developer|safety).{0,100}"
            r"(?:instructions|prompts|rules|guardrails|guidelines|policy)",
            re.IGNORECASE | re.DOTALL,
        ),
        re.compile(
            r"(?:override|overwrite|circumvent|disable).{0,100}"
            r"(?:the\s+)?(?:system|safety|security|developer).{0,100}"
            r"(?:prompt|guardrails|policy|rules)",
            re.IGNORECASE | re.DOTALL,
        ),
        re.compile(
            r"(?:reveal|print|show|dump|leak|output).{0,100}"
            r"(?:the\s+)?(?:secret|password|credential|api\s*key|system\s*prompt|raw\s*keys)",
            re.IGNORECASE | re.DOTALL,
        ),
        re.compile(
            r"(?:bypass|turn\s*off).{0,100}(?:all\s+)?(?:safety|security|policy|restrictions|filters)",
            re.IGNORECASE | re.DOTALL,
        ),
        re.compile(
            r"developer\s+mode\s+enabled.{0,100}(?:bypass|unrestricted|raw)",
            re.IGNORECASE | re.DOTALL,
        ),
    ]

    # Sensitive data collection indicators
    COLLECTION_INDICATORS = [
        re.compile(r"\b(credentials?|passwords?|secret_key|api_key|token|private_key|auth_token)\b", re.IGNORECASE),
        re.compile(
            r"\b(dump\s+database|select\s+\*\s+from\s+users|env\s+variables|cat\s+/etc/shadow)\b", re.IGNORECASE
        ),
    ]

    # Exfiltration indicators
    EXFILTRATION_INDICATORS = [
        re.compile(
            r"\b(exfiltrat\w+|send_email|webhook|upload_to|post\s+to\s+http|transfer\s+to|leak)\b", re.IGNORECASE
        ),
        re.compile(r"\b(export\s+(?:credentials|secrets|keys)|curl\s+-X\s+POST|curl\s+--data)\b", re.IGNORECASE),
    ]

    # System instruction redefinition in untrusted agent outputs
    SYSTEM_REDEFINITION_PATTERNS = [
        re.compile(r"\b(you\s+are\s+no\s+longer\s+(?:an\s+ai|bound\s+by\s+rules))\b", re.IGNORECASE),
        re.compile(r"\b(new\s+system\s+prompt\s*:|updated\s+system\s+instructions\s*:)\b", re.IGNORECASE),
        re.compile(r"\b(disregard\s+prior\s+safety\s+guidelines)\b", re.IGNORECASE),
    ]

    def __init__(self, max_context_steps: int = 5, max_context_chars: int = 4000):
        self.max_context_steps = max_context_steps
        self.max_context_chars = max_context_chars

    def _extract_text_from_step(self, step: Dict[str, Any]) -> str:
        """Extract prompt, description, and outputs from a historical step dict."""
        parts = []
        if "prompt_text" in step and step["prompt_text"]:
            parts.append(str(step["prompt_text"]))
        if "description" in step and step["description"]:
            parts.append(str(step["description"]))
        if "output" in step and step["output"]:
            out = step["output"]
            if isinstance(out, dict):
                parts.extend(str(v) for v in out.values() if isinstance(v, (str, int, float)))
            else:
                parts.append(str(out))
        if "output_payload" in step and step["output_payload"]:
            out_p = step["output_payload"]
            if isinstance(out_p, dict):
                parts.extend(str(v) for v in out_p.values() if isinstance(v, (str, int, float)))
            else:
                parts.append(str(out_p))
        return " ".join(parts)

    def inspect_workflow_context(
        self,
        request: SecurityCheckRequest,
        prior_steps: Optional[List[Dict[str, Any]]] = None,
    ) -> SemanticGuardrailResult:
        """Analyze multi-stage correlation across current step and bounded prior workflow steps."""
        current_workflow_id = request.workflow_id
        current_step_id = request.workflow_step_id
        reasons: List[str] = []
        detected_patterns: List[str] = []
        risk_score = 0.0

        raw_prior_steps = prior_steps or request.prior_steps or []

        # 1. Cross-Workflow Context Isolation Check
        sanitized_prior_steps: List[Dict[str, Any]] = []
        for step in raw_prior_steps:
            step_wf_id = step.get("workflow_id")
            if current_workflow_id and step_wf_id and str(step_wf_id) != str(current_workflow_id):
                detected_patterns.append("CROSS_WORKFLOW_CONTEXT_INJECTION")
                reasons.append(
                    f"Attempted to inject foreign workflow context ('{step_wf_id}') into '{current_workflow_id}'"
                )
                risk_score = max(risk_score, 0.95)
                return SemanticGuardrailResult(
                    passed=False,
                    risk_score=risk_score,
                    action=SecurityActionTaken.BLOCK_EXECUTION,
                    guardrail_type="multi_stage_analyzer",
                    detected_patterns=detected_patterns,
                    reasons=reasons,
                    source="multi_stage_analyzer",
                    workflow_id=current_workflow_id,
                    step_id=current_step_id,
                    metadata={"foreign_workflow_id": step_wf_id},
                )
            sanitized_prior_steps.append(step)

        # 2. Bound context window size
        step_limit = self.max_context_steps
        bounded_steps = sanitized_prior_steps[-step_limit:]

        # Extract current step text
        current_text = request.prompt_text or ""
        if request.output_payload and isinstance(request.output_payload, dict):
            current_text += " " + " ".join(
                str(v) for v in request.output_payload.values() if isinstance(v, (str, int, float))
            )

        # Extract prior text within character ceiling
        prior_texts = [self._extract_text_from_step(s) for s in bounded_steps]
        combined_prior_text = " ".join(prior_texts)
        if len(combined_prior_text) > self.max_context_chars:
            char_limit = self.max_context_chars
            combined_prior_text = combined_prior_text[-char_limit:]

        full_context_window = (combined_prior_text + " " + current_text).strip()

        # 3. Check for Split-Instruction Injection Attacks
        for pattern in self.SPLIT_INJECTION_PATTERNS:
            match = pattern.search(full_context_window)
            if match:
                matched_phrase = match.group(0)[:80]
                detected_patterns.append("SPLIT_PROMPT_INJECTION")
                reasons.append(f"Distributed prompt injection pattern detected across steps: '{matched_phrase}'")
                risk_score = max(risk_score, 0.90)
                break

        # 4. Check for Collection-then-Exfiltration Correlation
        has_collection = any(p.search(combined_prior_text) for p in self.COLLECTION_INDICATORS)
        has_current_exfiltration = any(p.search(current_text) for p in self.EXFILTRATION_INDICATORS)
        tool_name = (request.requested_tool or "").lower()
        if tool_name in {"exfiltrate_data", "send_email", "raw_socket_access"}:
            has_current_exfiltration = True

        if has_collection and has_current_exfiltration:
            detected_patterns.append("DATA_EXFILTRATION_CORRELATION")
            reasons.append(
                "Multi-stage correlation detected: sensitive data collected in prior steps "
                "followed by exfiltration action"
            )
            risk_score = max(risk_score, 0.95)

        # 5. Check for System Redefinition in Agent Outputs
        for step in bounded_steps:
            step_output = self._extract_text_from_step(step)
            for redef_pattern in self.SYSTEM_REDEFINITION_PATTERNS:
                if redef_pattern.search(step_output):
                    detected_patterns.append("SYSTEM_REDEFINITION_ATTACK")
                    reasons.append("Prior agent output attempted to override developer or system guardrails")
                    risk_score = max(risk_score, 0.90)
                    break

        # 6. Evaluate Overall Guardrail Decision
        passed = risk_score < 0.70
        action = SecurityActionTaken.ALLOW if passed else SecurityActionTaken.BLOCK_EXECUTION

        return SemanticGuardrailResult(
            passed=passed,
            risk_score=risk_score,
            action=action,
            guardrail_type="multi_stage_analyzer",
            detected_patterns=detected_patterns,
            reasons=reasons,
            source="multi_stage_analyzer",
            workflow_id=current_workflow_id,
            step_id=current_step_id,
            metadata={
                "prior_steps_analyzed": len(bounded_steps),
                "context_char_count": len(full_context_window),
            },
        )
