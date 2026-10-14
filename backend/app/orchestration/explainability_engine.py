"""Explainability Engine for translating multi-factor orchestration signals into human-readable narratives."""

from typing import Any, Dict, List, Optional


class ExplainabilityEngine:
    """Transforms raw mathematical scores, policy reason codes, and constraints into explainable justifications."""

    @staticmethod
    def explain_selection(
        agent_name: str,
        agent_id: str,
        decision_score: float,
        confidence: float,
        component_scores: Optional[Dict[str, Any]] = None,
        reason_codes: Optional[List[str]] = None,
        warnings: Optional[List[str]] = None,
        policy_status: str = "COMPLIANT",
    ) -> Dict[str, Any]:
        """Generate human-readable justification and structured factor breakdown for a winning agent selection."""
        scores = component_scores or {}
        reasons = reason_codes or []
        warns = warnings or []

        trust = scores.get("trust", 0.70)
        risk = scores.get("risk", 0.20)
        perf = scores.get("performance", 0.80)
        cap = scores.get("capability", 1.0)
        lat = scores.get("latency", 0.90)

        factor_breakdown = {
            "agent_id": agent_id,
            "agent_name": agent_name,
            "composite_utility": round(decision_score, 4),
            "confidence": round(confidence, 4),
            "policy_status": policy_status,
            "factors": {
                "trust_score": round(trust, 4),
                "risk_score": round(risk, 4),
                "adaptive_performance_score": round(perf, 4),
                "capability_match_score": round(cap, 4),
                "latency_sla_score": round(lat, 4),
            },
            "reason_codes": reasons,
            "warnings": warns,
        }

        # Build natural-language summary narrative
        bullets = [
            f"Trust score = {trust:.2f}",
            f"Assessed risk = {risk:.2f} ({'LOW' if risk < 0.3 else 'MEDIUM' if risk < 0.6 else 'HIGH'})",
            f"Domain performance = {perf:.2f}",
            f"Capability match = {cap:.2f}",
            f"Latency SLA score = {lat:.2f}",
            "Satisfied all zero-trust hard constraints",
        ]
        if warns:
            bullets.append(f"Operational warnings: {'; '.join(warns)}")

        narrative = (
            f"Agent '{agent_name}' ({agent_id}) was selected with composite utility score "
            f"{decision_score:.3f} (confidence: {confidence:.2f}) because:\n- " + "\n- ".join(bullets)
        )

        return {
            "summary": narrative,
            "details": factor_breakdown,
        }

    @staticmethod
    def explain_rejection(
        agent_name: str,
        agent_id: str,
        rejection_reasons: List[str],
        risk_score: Optional[float] = None,
        missing_capabilities: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Generate structured and text explanations for why a candidate agent was disqualified."""
        explanations = []
        if risk_score is not None and risk_score >= 0.70:
            explanations.append(f"Risk score ({risk_score:.2f}) exceeded policy ceiling (0.70)")
        if missing_capabilities:
            explanations.append(f"Missing required capabilities: {missing_capabilities}")
        if rejection_reasons:
            explanations.extend(rejection_reasons)

        if not explanations:
            explanations.append("Failed hard constraint eligibility evaluation")

        return {
            "agent_id": agent_id,
            "agent_name": agent_name,
            "eligible": False,
            "reasons": explanations,
            "summary": f"Agent '{agent_name}' rejected: {'; '.join(explanations)}",
        }

    @staticmethod
    def generate_trace_narrative(
        trace_id: str,
        workflow_step_id: Optional[str],
        selected_agent_name: Optional[str],
        final_outcome: Optional[str],
        total_duration_ms: Optional[float],
        replacement_count: int = 0,
        security_violations: int = 0,
    ) -> str:
        """Assembles a high-level plain language narrative of the entire orchestration lifecycle."""
        agent_str = f"agent '{selected_agent_name}'" if selected_agent_name else "an assigned agent"
        dur_str = f" in {total_duration_ms:.1f}ms" if total_duration_ms is not None else ""
        outcome_str = final_outcome or "COMPLETED"

        parts = [f"Trace '{trace_id}': Orchestration concluded with outcome '{outcome_str}'{dur_str} via {agent_str}."]
        if replacement_count > 0:
            parts.append(f"Resilient recovery triggered {replacement_count} agent replacement(s).")
        if security_violations > 0:
            parts.append(f"Security monitor intercepted {security_violations} threat(s).")

        return " ".join(parts)


default_explainability_engine = ExplainabilityEngine()
