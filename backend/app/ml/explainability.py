"""Explainability engine for ML predictions providing feature importance and non-causal narratives."""

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List

from app.ml.features import AgentFeatureVector


@dataclass
class FeatureContribution:
    """Quantitative contribution of an individual feature toward a prediction."""

    feature_name: str
    feature_value: float
    contribution_weight: float
    direction: str  # "INCREASED_RISK", "DECREASED_RISK", "NEUTRAL"
    narrative_detail: str


@dataclass
class MLExplanation:
    """Human-readable explanation of an ML prediction without unsupported causal assertions."""

    model_name: str
    prediction_value: float
    confidence: float
    primary_contributors: List[FeatureContribution] = field(default_factory=list)
    narrative: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class MLExplainabilityEngine:
    """Synthesizes interpretable factor breakdowns and academic-friendly narratives."""

    @classmethod
    def explain_failure_prediction(
        cls,
        feature_vector: AgentFeatureVector,
        predicted_probability: float,
        coefficients: Dict[str, float],
        confidence: float = 0.8,
        top_k: int = 4,
    ) -> MLExplanation:
        """Explain a failure prediction using linear logistic regression coefficients."""
        feat_dict = feature_vector.to_dict()
        contributions: List[FeatureContribution] = []

        for name, val in feat_dict.items():
            coef = coefficients.get(name, 0.0)
            impact = coef * val
            direction = "NEUTRAL"
            if impact > 0.05:
                direction = "INCREASED_RISK"
            elif impact < -0.05:
                direction = "DECREASED_RISK"

            detail = cls._describe_feature_impact(name, val, direction)
            contributions.append(
                FeatureContribution(
                    feature_name=name,
                    feature_value=val,
                    contribution_weight=float(abs(impact)),
                    direction=direction,
                    narrative_detail=detail,
                )
            )

        # Sort by absolute impact weight
        contributions.sort(key=lambda c: c.contribution_weight, reverse=True)
        top_contributors = contributions[:top_k]

        risk_increasing = [c for c in top_contributors if c.direction == "INCREASED_RISK"]
        risk_decreasing = [c for c in top_contributors if c.direction == "DECREASED_RISK"]

        narrative_parts = []
        if predicted_probability >= 0.5:
            narrative_parts.append(f"Predicted failure probability ({predicted_probability:.2%}) is elevated.")
            if risk_increasing:
                narrative_parts.append("Factors that contributed positively to this prediction:")
                for c in risk_increasing:
                    narrative_parts.append(f"  • {c.narrative_detail}")
        else:
            narrative_parts.append(
                f"Predicted failure probability ({predicted_probability:.2%}) remains within normal bounds."
            )
            if risk_decreasing:
                narrative_parts.append("Factors that contributed favorably to stability:")
                for c in risk_decreasing:
                    narrative_parts.append(f"  • {c.narrative_detail}")

        full_narrative = "\n".join(narrative_parts)

        return MLExplanation(
            model_name="agent_failure_predictor",
            prediction_value=float(predicted_probability),
            confidence=float(confidence),
            primary_contributors=top_contributors,
            narrative=full_narrative,
        )

    @classmethod
    def explain_anomaly_detection(
        cls,
        feature_vector: AgentFeatureVector,
        is_anomaly: bool,
        anomaly_score: float,
        confidence: float = 0.8,
    ) -> MLExplanation:
        """Explain an anomaly detection score highlighting extreme feature deviations."""
        feat_dict = feature_vector.to_dict()
        contributors: List[FeatureContribution] = []

        # Heuristic benchmark thresholds for identifying outlier feature values
        thresholds = {
            "average_latency_ms": (250.0, "Elevated execution latency"),
            "risk_score": (0.6, "High evaluated risk score"),
            "security_violation_rate": (0.05, "Observed security violation occurrences"),
            "historical_failure_rate": (0.4, "High historical failure frequency"),
            "trust_score": (0.3, "Severely degraded trust score", True),  # True = lower is anomalous
        }

        for name, rule in thresholds.items():
            val = feat_dict.get(name, 0.0)
            cutoff = rule[0]
            desc = rule[1]
            is_lower = len(rule) > 2 and rule[2]

            violates = (val < cutoff) if is_lower else (val > cutoff)
            if violates:
                contributors.append(
                    FeatureContribution(
                        feature_name=name,
                        feature_value=val,
                        contribution_weight=1.0,
                        direction="INCREASED_RISK",
                        narrative_detail=f"{desc} (observed: {val:.2f})",
                    )
                )

        narrative_parts = []
        if is_anomaly:
            narrative_parts.append(f"Execution candidate flagged as ANOMALOUS (decision score: {anomaly_score:.3f}).")
            if contributors:
                narrative_parts.append("Observed dimension deviations contributing to outlier classification:")
                for c in contributors:
                    narrative_parts.append(f"  • {c.narrative_detail}")
        else:
            narrative_parts.append(
                "Execution candidate profile is consistent with nominal multi-agent "
                f"operations (score: {anomaly_score:.3f})."
            )

        return MLExplanation(
            model_name="agent_anomaly_detector",
            prediction_value=1.0 if is_anomaly else 0.0,
            confidence=float(confidence),
            primary_contributors=contributors,
            narrative="\n".join(narrative_parts),
        )

    @classmethod
    def _describe_feature_impact(cls, feature_name: str, value: float, direction: str) -> str:
        """Format an objective, non-causal statement describing feature impact."""
        if feature_name == "risk_score":
            return f"Evaluated risk score of {value:.2f} contributed to prediction"
        elif feature_name == "trust_score":
            return f"Current Dirichlet trust rating of {value:.2f} contributed to prediction"
        elif feature_name == "historical_failure_rate":
            return f"Historical failure rate of {value:.2%} contributed to prediction"
        elif feature_name == "recent_success_rate":
            return f"Recent execution success rate of {value:.2%} contributed to prediction"
        elif feature_name == "average_latency_ms":
            return f"Average observed latency ({value:.1f}ms) contributed to prediction"
        elif feature_name == "task_complexity":
            return f"Task complexity level ({value:.2f}) contributed to prediction"
        elif feature_name == "security_violation_rate":
            return f"Past security violation frequency ({value:.2f}) contributed to prediction"
        return f"Feature '{feature_name}' (value: {value:.2f}) contributed to prediction"
