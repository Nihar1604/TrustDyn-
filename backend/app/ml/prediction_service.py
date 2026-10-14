"""Prediction service providing safe, structured, and fallback-resilient model inference."""

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Optional, Tuple

import numpy as np
from app.core.config import get_settings
from app.core.logging import logger
from app.ml.explainability import MLExplainabilityEngine
from app.ml.features import (
    AgentFeatureVector,
    encode_task_complexity,
)
from app.ml.model_registry import MLModelRegistry, default_model_registry
from app.models.adaptive import AgentPerformanceProfile
from app.models.agent import Agent
from app.models.trust import AgentTrustProfile
from sqlalchemy.orm import Session


@dataclass
class MLPredictionResponse:
    """Structured response container for an ML inference result."""

    status: str  # "SUCCESS" or "FALLBACK"
    model_name: str
    model_version: str
    prediction: Optional[float]
    is_positive: Optional[bool]
    confidence: float
    features_used: Dict[str, float] = field(default_factory=dict)
    explanation: Optional[Dict[str, Any]] = None
    fallback_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class MLPredictionService:
    """Unified service exposing failure, anomaly, and performance predictions with zero-crash fallbacks."""

    def __init__(self, registry: Optional[MLModelRegistry] = None):
        self.registry = registry or default_model_registry
        self._model_cache: Dict[str, Any] = {}

    def _get_model(self, model_name: str) -> Tuple[Optional[Any], Optional[str]]:
        """Retrieve model artifact from memory cache or load from disk registry."""
        if model_name in self._model_cache:
            meta = self.registry.get_metadata(model_name)
            ver = meta.version if meta else "1.0.0"
            return self._model_cache[model_name], ver

        meta = self.registry.get_metadata(model_name)
        if not meta or not meta.model_path:
            return None, None

        model = self.registry.load_model(model_name=model_name, version=meta.version)
        if model is not None:
            self._model_cache[model_name] = model
            return model, meta.version
        return None, None

    def predict_failure(
        self,
        agent_id: str,
        task_context: Optional[Dict[str, Any]] = None,
        db: Optional[Session] = None,
        precomputed_features: Optional[AgentFeatureVector] = None,
    ) -> MLPredictionResponse:
        """Predict execution failure probability P(failure | agent, task, context)."""
        settings = get_settings()
        if not settings.ml_enabled:
            return MLPredictionResponse(
                status="FALLBACK",
                model_name="agent_failure_predictor",
                model_version="none",
                prediction=None,
                is_positive=None,
                confidence=0.0,
                fallback_reason="Machine Learning engine is disabled in system configuration",
            )

        try:
            model, version = self._get_model("agent_failure_predictor")
            if model is None:
                return MLPredictionResponse(
                    status="FALLBACK",
                    model_name="agent_failure_predictor",
                    model_version="none",
                    prediction=None,
                    is_positive=None,
                    confidence=0.0,
                    fallback_reason="Failure predictor model artifact is not trained or registered",
                )

            fv = precomputed_features or self._build_candidate_feature_vector(
                agent_id=agent_id,
                task_context=task_context,
                db=db,
            )
            X = np.array([fv.to_list()], dtype=np.float32)
            prob_fail = float(model.predict_proba(X)[0])
            is_fail = bool(prob_fail >= 0.5)

            # Generate explainability
            coefs = getattr(model, "get_coefficients", lambda: {})()
            explanation = MLExplainabilityEngine.explain_failure_prediction(
                feature_vector=fv,
                predicted_probability=prob_fail,
                coefficients=coefs,
                confidence=0.85,
            )

            return MLPredictionResponse(
                status="SUCCESS",
                model_name="agent_failure_predictor",
                model_version=version or "1.0.0",
                prediction=prob_fail,
                is_positive=is_fail,
                confidence=0.85,
                features_used=fv.to_dict(),
                explanation=explanation.to_dict(),
            )
        except Exception as exc:
            logger.warning("ML failure prediction fallback triggered: %s", str(exc))
            return MLPredictionResponse(
                status="FALLBACK",
                model_name="agent_failure_predictor",
                model_version="error",
                prediction=None,
                is_positive=None,
                confidence=0.0,
                fallback_reason=f"Prediction exception: {str(exc)}",
            )

    def predict_anomaly(
        self,
        execution_context: Optional[Dict[str, Any]] = None,
        db: Optional[Session] = None,
        precomputed_features: Optional[AgentFeatureVector] = None,
    ) -> MLPredictionResponse:
        """Evaluate whether an execution context profile exhibits anomalous behavioral deviation."""
        settings = get_settings()
        if not settings.ml_enabled:
            return MLPredictionResponse(
                status="FALLBACK",
                model_name="agent_anomaly_detector",
                model_version="none",
                prediction=None,
                is_positive=None,
                confidence=0.0,
                fallback_reason="Machine Learning engine is disabled in system configuration",
            )

        try:
            model, version = self._get_model("agent_anomaly_detector")
            if model is None:
                return MLPredictionResponse(
                    status="FALLBACK",
                    model_name="agent_anomaly_detector",
                    model_version="none",
                    prediction=None,
                    is_positive=None,
                    confidence=0.0,
                    fallback_reason="Anomaly detector model artifact is not trained or registered",
                )

            ctx = execution_context or {}
            agent_id = ctx.get("agent_id", "")
            fv = precomputed_features or self._build_candidate_feature_vector(
                agent_id=agent_id,
                task_context=ctx,
                db=db,
            )

            X = np.array([fv.to_list()], dtype=np.float32)
            preds = model.predict(X)
            scores = model.score_samples(X)
            is_anomaly = bool(preds[0] == 1)
            raw_score = float(scores[0])

            explanation = MLExplainabilityEngine.explain_anomaly_detection(
                feature_vector=fv,
                is_anomaly=is_anomaly,
                anomaly_score=raw_score,
                confidence=0.80,
            )

            return MLPredictionResponse(
                status="SUCCESS",
                model_name="agent_anomaly_detector",
                model_version=version or "1.0.0",
                prediction=raw_score,
                is_positive=is_anomaly,
                confidence=0.80,
                features_used=fv.to_dict(),
                explanation=explanation.to_dict(),
            )
        except Exception as exc:
            logger.warning("ML anomaly prediction fallback triggered: %s", str(exc))
            return MLPredictionResponse(
                status="FALLBACK",
                model_name="agent_anomaly_detector",
                model_version="error",
                prediction=None,
                is_positive=None,
                confidence=0.0,
                fallback_reason=f"Prediction exception: {str(exc)}",
            )

    def predict_performance(
        self,
        agent_id: str,
        task_context: Optional[Dict[str, Any]] = None,
        db: Optional[Session] = None,
        precomputed_features: Optional[AgentFeatureVector] = None,
    ) -> MLPredictionResponse:
        """Predict expected execution quality / performance score for an agent-task candidate."""
        settings = get_settings()
        if not settings.ml_enabled:
            return MLPredictionResponse(
                status="FALLBACK",
                model_name="agent_performance_predictor",
                model_version="none",
                prediction=None,
                is_positive=None,
                confidence=0.0,
                fallback_reason="Machine Learning engine is disabled in system configuration",
            )

        try:
            model, version = self._get_model("agent_performance_predictor")
            if model is None:
                return MLPredictionResponse(
                    status="FALLBACK",
                    model_name="agent_performance_predictor",
                    model_version="none",
                    prediction=None,
                    is_positive=None,
                    confidence=0.0,
                    fallback_reason="Performance predictor model artifact is not trained or registered",
                )

            fv = precomputed_features or self._build_candidate_feature_vector(
                agent_id=agent_id,
                task_context=task_context,
                db=db,
            )

            X = np.array([fv.to_list()], dtype=np.float32)
            perf_score = float(model.predict(X)[0])

            return MLPredictionResponse(
                status="SUCCESS",
                model_name="agent_performance_predictor",
                model_version=version or "1.0.0",
                prediction=perf_score,
                is_positive=bool(perf_score >= 0.70),
                confidence=0.85,
                features_used=fv.to_dict(),
                explanation={
                    "model": "agent_performance_predictor",
                    "predicted_score": perf_score,
                    "interpretation": (
                        "High execution quality expected"
                        if perf_score >= 0.7
                        else "Moderate/lower execution quality predicted"
                    ),
                },
            )
        except Exception as exc:
            logger.warning("ML performance prediction fallback triggered: %s", str(exc))
            return MLPredictionResponse(
                status="FALLBACK",
                model_name="agent_performance_predictor",
                model_version="error",
                prediction=None,
                is_positive=None,
                confidence=0.0,
                fallback_reason=f"Prediction exception: {str(exc)}",
            )

    def _build_candidate_feature_vector(
        self,
        agent_id: str,
        task_context: Optional[Dict[str, Any]] = None,
        db: Optional[Session] = None,
    ) -> AgentFeatureVector:
        """Assemble a pre-execution feature vector from database state or provided context."""
        ctx = task_context or {}
        complexity_str = ctx.get("complexity", "MEDIUM")
        complexity_val = encode_task_complexity(complexity_str)

        trust_score = 0.5
        trust_conf = 0.0
        risk_score = 0.2
        hist_succ = 0.5
        hist_fail = 0.5
        avg_lat = 100.0
        lat_var = 10.0
        sec_rate = 0.0
        rep_rate = 0.0
        recov_rate = 0.0
        res_eff = 0.5
        avail_val = 1.0
        trend_val = 0.0

        if db and agent_id:
            try:
                agent = db.query(Agent).filter(Agent.id == agent_id).first()
                if agent:
                    avail_str = str(getattr(agent, "availability", "AVAILABLE")).upper()
                    if "UNAVAILABLE" in avail_str:
                        avail_val = 0.0
                    elif "BUSY" in avail_str:
                        avail_val = 0.5

                trust = db.query(AgentTrustProfile).filter(AgentTrustProfile.agent_id == agent_id).first()
                if trust:
                    trust_score = getattr(trust, "trust_score", 0.5)
                    trust_conf = getattr(trust, "confidence_score", 0.0)

                perf = (
                    db.query(AgentPerformanceProfile)
                    .filter(
                        AgentPerformanceProfile.agent_id == agent_id,
                        AgentPerformanceProfile.capability == "OVERALL",
                    )
                    .first()
                )
                if perf:
                    hist_succ = getattr(perf, "historical_success_rate", 0.5)
                    hist_fail = getattr(perf, "historical_failure_rate", 0.5)
                    avg_lat = getattr(perf, "average_latency_ms", 100.0)
                    sec_rate = getattr(perf, "historical_security_rate", 0.0)
                    recov_rate = getattr(perf, "historical_recovery_rate", 0.0)
                    res_eff = getattr(perf, "historical_efficiency_score", 0.5)
                    trend_val = getattr(perf, "trend_score", 0.0)
            except Exception:
                pass

        # Allow explicit context overrides
        if "trust_score" in ctx:
            trust_score = float(ctx["trust_score"])
        if "risk_score" in ctx:
            risk_score = float(ctx["risk_score"])

        return AgentFeatureVector(
            trust_score=float(trust_score),
            trust_confidence=float(trust_conf),
            risk_score=float(risk_score),
            historical_success_rate=float(hist_succ),
            historical_failure_rate=float(hist_fail),
            recent_success_rate=float(hist_succ),
            average_latency_ms=float(avg_lat),
            latency_variance=float(lat_var),
            security_violation_rate=float(sec_rate),
            replacement_rate=float(rep_rate),
            recovery_rate=float(recov_rate),
            task_complexity=float(complexity_val),
            capability_match=1.0,
            resource_efficiency=float(res_eff),
            token_efficiency=0.5,
            availability=float(avail_val),
            trend_score=float(trend_val),
            attempt_number=1.0,
            was_retry=0.0,
            was_replacement=0.0,
            selection_utility=float(ctx.get("selection_utility", 0.5)),
        )


# Global singleton prediction service
default_prediction_service = MLPredictionService()
