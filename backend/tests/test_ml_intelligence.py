"""Comprehensive automated test suite for Day 21 ML-Ready Predictive Intelligence.

Validates:
1. Feature extraction, vectorization, and strict zero-leakage enforcement.
2. Dataset pipeline, statistics, insufficient sample handling, and synthetic bootstrap.
3. Model training, evaluation metrics, and joblib serialization for:
   - AgentFailurePredictor (LogisticRegression)
   - AgentAnomalyDetector (IsolationForest)
   - AgentPerformancePredictor (RandomForestRegressor)
4. Model registry versioning and manifest persistence.
5. Explainability engine non-causal narratives.
6. Prediction service, in-memory caching, and resilient fallbacks (disabled ML, missing models, errors).
7. Decision service advisory enrichment without altering deterministic authority.
8. ML-assisted orchestration experiment strategy.
9. Performance profiler cold vs. warm decoupling.
10. CLI ML commands (text and JSON outputs).
"""

import contextlib
import io
import json
import os
import shutil
import tempfile
from typing import Generator
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from app.cli.context import set_cli_session_factory
from app.cli.main import main
from app.core.config import get_settings
from app.ml.dataset_builder import DatasetBuilder, MLDataset
from app.ml.explainability import MLExplainabilityEngine, MLExplanation
from app.ml.features import (
    FEATURE_NAMES,
    AgentFeatureVector,
    encode_task_complexity,
    extract_features_from_telemetry,
)
from app.ml.model_registry import MLModelRegistry, ModelMetadata
from app.ml.models import (
    AgentAnomalyDetector,
    AgentFailurePredictor,
    AgentPerformancePredictor,
)
from app.ml.prediction_service import MLPredictionResponse, MLPredictionService
from app.ml.training import MLTrainingService
from app.models.agent import Agent
from app.models.experiment import ExperimentStrategyType
from app.models.task import Task
from app.orchestration.decision_engine import DecisionEvaluationRequest
from app.orchestration.experiment_strategies import (
    MLAssistedOrchestrationStrategy,
    create_strategy,
)
from app.orchestration.performance_profiler import PerformanceProfiler, ProfilingReport
from app.schemas.agent import AgentCreate
from app.schemas.selection import AgentSelectionRequest
from app.services.agent_service import AgentService
from app.services.decision_service import DecisionService
from sqlalchemy.orm import Session


@pytest.fixture
def temp_model_dir() -> Generator[str, None, None]:
    """Provide an isolated temporary directory for model serialization tests."""
    temp_dir = tempfile.mkdtemp(prefix="test_ml_models_")
    yield temp_dir
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def synthetic_dataset() -> MLDataset:
    """Generate a reproducible synthetic dataset for model tests."""
    builder = DatasetBuilder(min_samples=10)
    return builder.generate_synthetic_dataset(num_samples=60, random_seed=42)


@pytest.fixture
def trained_models(temp_model_dir: str, synthetic_dataset: MLDataset):
    """Train and register a full suite of models in a temporary registry."""
    registry = MLModelRegistry(registry_dir=temp_model_dir)
    trainer = MLTrainingService(
        registry=registry,
        min_samples=10,
        random_seed=42,
    )
    result = trainer.train_all(
        db=None,
        force_synthetic=True,
        version="1.0.0-test",
        num_synthetic_samples=60,
    )
    return {
        "dir": temp_model_dir,
        "registry": registry,
        "trainer": trainer,
        "result": result,
    }


# =====================================================================
# 1. Feature Engineering & Zero-Leakage Tests
# =====================================================================
class TestFeatureEngineering:
    """Validate 21-feature pre-execution vectorization and leakage prevention."""

    def test_feature_vector_dimension_and_serialization(self):
        """Feature vector must produce exactly 21 floats matching FEATURE_NAMES."""
        vec = AgentFeatureVector(
            trust_score=0.85,
            trust_confidence=0.90,
            risk_score=0.15,
            historical_success_rate=0.95,
            historical_failure_rate=0.05,
            recent_success_rate=0.92,
            average_latency_ms=120.0,
            latency_variance=15.0,
            security_violation_rate=0.0,
            replacement_rate=0.02,
            recovery_rate=0.98,
            task_complexity=0.5,
            capability_match=1.0,
            resource_efficiency=0.88,
            token_efficiency=0.85,
            availability=1.0,
            trend_score=0.1,
            attempt_number=1.0,
            was_retry=0.0,
            was_replacement=0.0,
            selection_utility=0.82,
        )
        arr = vec.to_numpy()
        lst = vec.to_list()
        d = vec.to_dict()

        assert len(FEATURE_NAMES) == 21
        assert arr.shape == (21,)
        assert len(lst) == 21
        assert len(d) == 21
        assert d["trust_score"] == 0.85
        assert d["task_complexity"] == 0.5
        assert d["average_latency_ms"] == 120.0

    def test_feature_extraction_safe_defaults_with_missing_profiles(self):
        """Feature extraction gracefully handles None for trust/performance profiles."""
        agent = Agent(
            id="agent-test-defaults",
            name="Default Agent",
            agent_type="research",
            capabilities=["research"],
            status="active",
        )
        task = Task(
            id="task-test-defaults",
            description="Test Task",
            task_type="research",
            priority="medium",
        )

        mock_telemetry = MagicMock()
        mock_telemetry.trust_score_at_execution = None
        mock_telemetry.trust_confidence_at_execution = None
        mock_telemetry.risk_score_at_execution = None
        mock_telemetry.attempt_number = 1
        mock_telemetry.was_retry = False
        mock_telemetry.was_replacement = False
        mock_telemetry.selection_utility = None

        vec = extract_features_from_telemetry(
            telemetry=mock_telemetry,
            performance_profile=None,
            task=task,
            agent=agent,
        )

        arr = vec.to_numpy()
        assert arr.shape == (21,)
        assert not np.isnan(arr).any()
        assert vec.trust_score == 0.5  # Neutral default
        assert vec.historical_success_rate == 0.5
        assert vec.risk_score == 0.2
        assert vec.capability_match == 1.0

    def test_zero_data_leakage_enforcement(self):
        """Zero post-execution runtime outcomes exist in input feature space."""
        forbidden_leakage_terms = [
            "execution_duration",
            "runtime_latency",
            "post_execution",
            "execution_error",
            "execution_success",
            "outcome",
            "recovery_result",
            "actual_cost",
        ]
        for name in FEATURE_NAMES:
            for term in forbidden_leakage_terms:
                assert term not in name, f"Data leakage detected: {name} contains {term}"

    def test_encode_task_complexity(self):
        """Complexity encodings map standard and fallback priorities accurately."""
        assert encode_task_complexity("low") == 0.25
        assert encode_task_complexity("medium") == 0.50
        assert encode_task_complexity("high") == 0.75
        assert encode_task_complexity("critical") == 1.00
        assert encode_task_complexity("unknown") == 0.50
        assert encode_task_complexity(None) == 0.50


# =====================================================================
# 2. Dataset Pipeline & Synthetic Bootstrap Tests
# =====================================================================
class TestDatasetPipeline:
    """Validate dataset building, quality checks, and synthetic generation."""

    def test_dataset_insufficient_samples_flag(self, db_session: Session):
        """Empty or sparse database returns is_sufficient = False."""
        builder = DatasetBuilder(min_samples=25)
        dataset = builder.build_from_db(db=db_session, allow_synthetic_fallback=False)

        assert not dataset.statistics.is_sufficient
        assert dataset.statistics.total_rows == 0
        assert dataset.X.shape[1] == 21
        assert "Insufficient" in dataset.statistics.status_message

    def test_generate_synthetic_dataset_reproducibility(self):
        """Synthetic dataset generates expected dimensions and reproducible distributions."""
        builder = DatasetBuilder(min_samples=10)
        ds1 = builder.generate_synthetic_dataset(num_samples=50, random_seed=42)
        ds2 = builder.generate_synthetic_dataset(num_samples=50, random_seed=42)

        assert ds1.statistics.is_sufficient
        assert ds1.statistics.total_rows == 50
        assert ds1.X.shape == (50, 21)
        assert len(ds1.y_failure) == 50
        assert len(ds1.y_anomaly) == 50
        assert len(ds1.y_performance) == 50
        # Deterministic generation verification
        np.testing.assert_allclose(ds1.X, ds2.X)
        np.testing.assert_array_equal(ds1.y_failure, ds2.y_failure)

    def test_dataset_statistics_calculations(self, synthetic_dataset: MLDataset):
        """DatasetStatistics produces accurate distributions and boundary checks."""
        stats = synthetic_dataset.statistics
        assert stats is not None
        assert stats.total_rows == 60
        assert stats.successful_rows + stats.failed_rows == 60
        assert stats.anomaly_rows >= 0
        assert stats.is_sufficient
        assert stats.is_synthetic


# =====================================================================
# 3. Model Implementations & Serialization Tests
# =====================================================================
class TestMLModels:
    """Validate model training, predictions, metrics, and joblib persistence."""

    def test_agent_failure_predictor(self, temp_model_dir: str, synthetic_dataset: MLDataset):
        """LogisticRegression failure predictor outputs calibrated probabilities."""
        model = AgentFailurePredictor(random_state=42)
        model.fit(synthetic_dataset.X, synthetic_dataset.y_failure, feature_names=FEATURE_NAMES)

        # Batch prediction
        probs = model.predict_proba(synthetic_dataset.X[:5])
        preds = model.predict(synthetic_dataset.X[:5])

        assert len(probs) == 5
        assert all(0.0 <= p <= 1.0 for p in probs)
        assert all(p in (0, 1) for p in preds)

        # Coefficients dictionary
        coefs = model.get_coefficients()
        assert len(coefs) == 21
        assert "risk_score" in coefs
        assert "trust_score" in coefs

        # Persistence test
        path = os.path.join(temp_model_dir, "failure_model.joblib")
        model.save(path)
        assert os.path.exists(path)

        loaded = AgentFailurePredictor.load(path)
        prob_loaded = loaded.predict_proba(synthetic_dataset.X[:5])
        np.testing.assert_allclose(probs, prob_loaded, rtol=1e-5)

    def test_agent_anomaly_detector(self, temp_model_dir: str, synthetic_dataset: MLDataset):
        """IsolationForest anomaly detector produces anomaly flags and normalized scores."""
        model = AgentAnomalyDetector(contamination=0.1, random_state=42)
        model.fit(synthetic_dataset.X, feature_names=FEATURE_NAMES)

        sample = synthetic_dataset.X[:5]
        preds = model.predict(sample)
        scores = model.score_samples(sample)

        assert len(preds) == 5
        assert all(p in (0, 1) for p in preds)
        assert len(scores) == 5

        # Persistence test
        path = os.path.join(temp_model_dir, "anomaly_model.joblib")
        model.save(path)
        assert os.path.exists(path)

        loaded = AgentAnomalyDetector.load(path)
        np.testing.assert_array_equal(loaded.predict(sample), preds)

    def test_agent_performance_predictor(self, temp_model_dir: str, synthetic_dataset: MLDataset):
        """RandomForestRegressor outputs bounded performance predictions."""
        model = AgentPerformancePredictor(n_estimators=20, max_depth=4, random_state=42)
        model.fit(synthetic_dataset.X, synthetic_dataset.y_performance, feature_names=FEATURE_NAMES)

        sample = synthetic_dataset.X[:5]
        pred_perf = model.predict(sample)
        assert len(pred_perf) == 5
        assert all(0.0 <= p <= 1.0 for p in pred_perf)

        importances = model.get_feature_importances()
        assert len(importances) == 21
        assert pytest.approx(sum(importances.values()), abs=1e-2) == 1.0

        # Persistence test
        path = os.path.join(temp_model_dir, "perf_model.joblib")
        model.save(path)
        loaded = AgentPerformancePredictor.load(path)
        np.testing.assert_allclose(pred_perf, loaded.predict(sample), rtol=1e-5)


# =====================================================================
# 4. Model Registry & Metadata Tests
# =====================================================================
class TestModelRegistry:
    """Validate model registration, manifest persistence, and metadata query."""

    def test_registry_registration_and_manifest(self, temp_model_dir: str):
        registry = MLModelRegistry(registry_dir=temp_model_dir)
        meta = ModelMetadata(
            model_name="agent_failure_predictor",
            model_type="LogisticRegression",
            version="1.0.0",
            training_timestamp="2026-09-28T00:00:00Z",
            training_samples=100,
            feature_count=21,
            feature_names=FEATURE_NAMES,
            metrics={"accuracy": 0.88, "f1": 0.82},
            status="ACTIVE",
            model_path=os.path.join(temp_model_dir, "test.joblib"),
        )
        registry.register_model(meta)

        # Reload registry from manifest on disk
        reloaded_registry = MLModelRegistry(registry_dir=temp_model_dir)
        fetched = reloaded_registry.get_metadata("agent_failure_predictor")
        assert fetched is not None
        assert fetched.version == "1.0.0"
        assert fetched.metrics["accuracy"] == 0.88

        all_models = reloaded_registry.list_models()
        assert len(all_models) == 1


# =====================================================================
# 5. Training Service Pipeline Tests
# =====================================================================
class TestTrainingService:
    """Validate end-to-end training pipeline producing metrics and artifacts."""

    def test_full_training_pipeline(self, temp_model_dir: str, synthetic_dataset: MLDataset):
        registry = MLModelRegistry(registry_dir=temp_model_dir)
        trainer = MLTrainingService(
            registry=registry,
            min_samples=10,
            random_seed=42,
        )

        res = trainer.train_all(
            db=None,
            force_synthetic=True,
            version="2.0.0-test",
            num_synthetic_samples=50,
        )
        assert res.status == "SUCCESS"
        assert "agent_failure_predictor" in res.models_trained
        assert "agent_anomaly_detector" in res.models_trained
        assert "agent_performance_predictor" in res.models_trained

        assert "accuracy" in res.failure_predictor_metrics
        assert "f1" in res.failure_predictor_metrics
        assert "confusion_matrix" in res.failure_predictor_metrics

        assert "rmse" in res.performance_predictor_metrics
        assert "r2" in res.performance_predictor_metrics


# =====================================================================
# 6. Explainability Engine Tests
# =====================================================================
class TestMLExplainabilityEngine:
    """Validate non-causal explanation generation and feature ranking."""

    def test_failure_explanation_uses_strictly_non_causal_language(self, synthetic_dataset: MLDataset):
        model = AgentFailurePredictor(random_state=42)
        model.fit(synthetic_dataset.X, synthetic_dataset.y_failure, feature_names=FEATURE_NAMES)

        vec = AgentFeatureVector(
            trust_score=0.3,
            risk_score=0.8,
            average_latency_ms=300.0,
        )
        prob = float(model.predict_proba(synthetic_dataset.X[:1])[0])
        coefs = model.get_coefficients()

        explanation = MLExplainabilityEngine.explain_failure_prediction(
            feature_vector=vec,
            predicted_probability=prob,
            coefficients=coefs,
            top_k=4,
        )

        assert isinstance(explanation, MLExplanation)
        assert len(explanation.primary_contributors) <= 4

        # Non-causal terminology assertions
        narrative = explanation.narrative.lower()
        forbidden_causal_words = ["caused by", "guarantees", "will fail", "causes"]
        for word in forbidden_causal_words:
            assert word not in narrative, f"Causal language detected: {word}"

        # Expected advisory terms
        assert any(term in narrative for term in ["associated", "contributed", "elevated", "favorable", "normal"])

    def test_anomaly_and_performance_explanations(self):
        vec = AgentFeatureVector(
            average_latency_ms=450.0,
            risk_score=0.85,
            security_violation_rate=0.2,
        )
        explanation = MLExplainabilityEngine.explain_anomaly_detection(
            feature_vector=vec,
            is_anomaly=True,
            anomaly_score=-0.25,
            confidence=0.80,
        )
        assert "anomalous" in explanation.narrative.lower()
        assert len(explanation.primary_contributors) > 0


# =====================================================================
# 7. Prediction Service & Resilient Fallback Tests
# =====================================================================
class TestPredictionServiceAndFallbacks:
    """Validate prediction execution, in-memory caching, and fail-safe fallbacks."""

    def test_prediction_caching_and_inference(self, trained_models):
        """Active models infer and utilize in-memory cache."""
        service = MLPredictionService(
            registry=trained_models["registry"],
        )
        vec = AgentFeatureVector(
            trust_score=0.8,
            trust_confidence=0.8,
            risk_score=0.2,
            historical_success_rate=0.9,
            historical_failure_rate=0.1,
            recent_success_rate=0.9,
            average_latency_ms=100.0,
            latency_variance=10.0,
            security_violation_rate=0.0,
            replacement_rate=0.0,
            recovery_rate=1.0,
            task_complexity=0.5,
            capability_match=1.0,
            resource_efficiency=0.9,
            token_efficiency=0.9,
            availability=1.0,
            trend_score=0.1,
            attempt_number=1.0,
            was_retry=0.0,
            was_replacement=0.0,
            selection_utility=0.85,
        )

        resp = service.predict_failure(agent_id="test-agent", precomputed_features=vec)
        assert resp.status == "SUCCESS"
        assert resp.prediction is not None
        assert 0.0 <= resp.prediction <= 1.0
        assert resp.explanation is not None
        assert "agent_failure_predictor" in service._model_cache

        # Anomaly and performance predictions
        resp_anom = service.predict_anomaly(precomputed_features=vec)
        assert resp_anom.status == "SUCCESS"

        resp_perf = service.predict_performance(agent_id="test-agent", precomputed_features=vec)
        assert resp_perf.status == "SUCCESS"
        assert resp_perf.prediction is not None
        assert 0.0 <= resp_perf.prediction <= 1.0

    def test_fallback_when_ml_disabled(self, trained_models, monkeypatch):
        """When ml_enabled is False, returns fallback without throwing exceptions."""
        settings = get_settings()
        monkeypatch.setattr(settings, "ml_enabled", False)
        service = MLPredictionService(
            registry=trained_models["registry"],
        )
        vec = AgentFeatureVector()
        resp = service.predict_failure(agent_id="test-agent", precomputed_features=vec)

        assert resp.status == "FALLBACK"
        assert "disabled" in resp.fallback_reason.lower()
        assert resp.prediction is None

    def test_fallback_when_model_missing(self, temp_model_dir: str):
        """When model artifact is missing, returns safe advisory fallback."""
        empty_registry = MLModelRegistry(registry_dir=temp_model_dir)
        service = MLPredictionService(
            registry=empty_registry,
        )
        vec = AgentFeatureVector()
        resp = service.predict_failure(agent_id="test-agent", precomputed_features=vec)

        assert resp.status == "FALLBACK"
        assert "not trained or registered" in resp.fallback_reason.lower()

    def test_fallback_on_corrupted_model_or_exception(self, trained_models):
        """Uncaught exceptions during inference return safe fallback instead of crashing."""
        service = MLPredictionService(
            registry=trained_models["registry"],
        )
        # Mock model predict to raise RuntimeError
        mock_model = MagicMock()
        mock_model.predict_proba.side_effect = RuntimeError("Simulated crash")
        service._model_cache["agent_failure_predictor"] = mock_model

        vec = AgentFeatureVector()
        resp = service.predict_failure(agent_id="test-agent", precomputed_features=vec)

        assert resp.status == "FALLBACK"
        assert "Simulated crash" in resp.fallback_reason


# =====================================================================
# 8. Decision Service Integration & Advisory Governance
# =====================================================================
class TestDecisionIntegration:
    """Validate decision engine integrates ML advisory without replacing deterministic rules."""

    def test_candidate_decision_contains_ml_advisory(self, db_session: Session):
        """Decision evaluation enriches candidate with advisory payload."""
        a1 = AgentService.register_agent(
            db=db_session,
            agent_in=AgentCreate(
                name="ML Candidate Agent 1",
                agent_type="research",
                capabilities=["research"],
                provider="mock",
                model_name="mock-model",
                model_version="1.0",
            ),
        )
        a2 = AgentService.register_agent(
            db=db_session,
            agent_in=AgentCreate(
                name="ML Candidate Agent 2",
                agent_type="research",
                capabilities=["research"],
                provider="mock",
                model_name="mock-model",
                model_version="1.0",
            ),
        )

        eval_request = DecisionEvaluationRequest(
            task_type="research",
            task_complexity="HIGH",
            security_required=False,
            persist_trace=False,
        )
        mock_pred = MLPredictionResponse(
            status="SUCCESS",
            model_name="agent_failure_predictor",
            model_version="1.0.0",
            prediction=0.15,
            is_positive=False,
            confidence=0.85,
        )
        with patch(
            "app.ml.prediction_service.default_prediction_service.predict_failure",
            return_value=mock_pred,
        ):
            response = DecisionService.evaluate_decision(db=db_session, request=eval_request)

        assert response is not None
        assert response.decision in ("APPROVE", "APPROVE_WITH_WARNING")
        assert response.selected_agent_id in (a1.id, a2.id)
        # Check alternatives contain evaluated candidates with advisory
        assert len(response.alternatives) > 0
        candidate_with_advisory = next((c for c in response.alternatives if c.ml_advisory is not None), None)
        assert candidate_with_advisory is not None
        assert candidate_with_advisory.ml_advisory["predicted_failure_probability"] == 0.15

    def test_deterministic_security_boundary_untouched_by_ml(self, db_session: Session):
        """A revoked agent remains rejected regardless of ML predictions."""
        agent_in = AgentCreate(
            name="Revoked Agent",
            agent_type="research",
            capabilities=["research"],
            provider="mock",
            model_name="mock-model",
            model_version="1.0",
        )
        agent = AgentService.register_agent(db=db_session, agent_in=agent_in)
        agent.status = "REVOKED"
        agent.security_status = "BLOCKED"
        db_session.commit()

        eval_request = DecisionEvaluationRequest(
            task_type="research",
            task_complexity="LOW",
            security_required=True,
            persist_trace=False,
        )
        response = DecisionService.evaluate_decision(db=db_session, request=eval_request)
        revoked_eval = next((c for c in response.rejected_candidates if c.agent_id == agent.id), None)
        assert revoked_eval is not None
        assert not revoked_eval.eligible


# =====================================================================
# 9. Experiment Strategy: ML-Assisted
# =====================================================================
class TestExperimentMLStrategy:
    """Validate ML_ASSISTED orchestration experiment strategy."""

    def test_ml_assisted_strategy_factory_and_evaluation(self, db_session: Session):
        strategy = create_strategy(ExperimentStrategyType.ML_ASSISTED)
        assert isinstance(strategy, MLAssistedOrchestrationStrategy)

        a1 = AgentService.register_agent(
            db=db_session,
            agent_in=AgentCreate(
                name="Agent High Score",
                agent_type="research",
                capabilities=["research"],
                provider="mock",
                model_name="mock",
                model_version="1.0",
            ),
        )

        request = AgentSelectionRequest(
            task_type="research",
            task_complexity="HIGH",
            required_capabilities=["research"],
        )

        candidate = strategy.evaluate_candidate(
            agent=a1,
            profile=None,
            request=request,
        )
        assert candidate.eligible
        assert candidate.utility_score is not None

        ranked = strategy.rank_candidates([candidate])
        assert len(ranked) == 1

        best, reason = strategy.select_best_agent(ranked)
        assert best.agent_id == a1.id
        assert "MLAssistedOrchestrationStrategy" in reason


# =====================================================================
# 10. Performance Profiler Tests
# =====================================================================
class TestPerformanceProfiler:
    """Validate PerformanceProfiler cold vs warm decoupling and reporting."""

    def test_performance_profiler_warmup_and_percentiles(self, db_session: Session):
        profiler = PerformanceProfiler(db=db_session)
        report = profiler.profile_all(num_warm_trials=3)

        assert isinstance(report, ProfilingReport)
        assert report.warm_avg_latency_ms >= 0.0
        assert report.db_query_overhead_ms >= 0.0
        assert report.pure_decision_computation_ms >= 0.0
        assert "Database" in report.bottleneck_analysis or "N+1" in report.optimization_recommendation

        d = report.to_dict()
        assert "cold_start_latency_ms" in d
        assert "warm_avg_latency_ms" in d


# =====================================================================
# 11. CLI ML Subsystem Tests
# =====================================================================
class TestCliMLSubsystem:
    """Validate CLI ML commands in human and JSON modes."""

    @pytest.fixture(autouse=True)
    def setup_cli_context(self, db_session: Session, monkeypatch):
        set_cli_session_factory(lambda: db_session)
        monkeypatch.setattr("app.cli.context.verify_db_connectivity", lambda: True)
        yield
        set_cli_session_factory(None)

    def test_cli_ml_status(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = main(["ml", "status"])
        assert code == 0
        out = buf.getvalue()
        assert "MACHINE LEARNING PREDICTIVE INTELLIGENCE" in out

    def test_cli_ml_status_json(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = main(["ml", "status", "--json"])
        assert code == 0
        data = json.loads(buf.getvalue())
        assert "ml_enabled" in data
        assert "model_dir" in data

    def test_cli_ml_dataset_json(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = main(["ml", "dataset", "--json"])
        assert code == 0
        data = json.loads(buf.getvalue())
        assert "total_rows" in data
        assert "is_sufficient" in data

    def test_cli_ml_models_json(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = main(["ml", "models", "--json"])
        assert code == 0
        data = json.loads(buf.getvalue())
        assert isinstance(data, list)

    def test_cli_ml_predict_fallback_json(self, db_session: Session):
        agent = AgentService.register_agent(
            db=db_session,
            agent_in=AgentCreate(
                name="Predict CLI Agent",
                agent_type="research",
                capabilities=["research"],
                provider="mock",
                model_name="mock",
                model_version="1.0",
            ),
        )
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = main(["ml", "predict", "--agent", agent.id, "--json"])
        assert code == 0
        data = json.loads(buf.getvalue())
        assert "agent_id" in data
        assert "failure_prediction" in data
