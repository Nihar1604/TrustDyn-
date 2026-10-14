"""Model training service orchestrating dataset splitting, model fitting,
metric evaluation, and artifact registration.
"""

import os
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np
from app.core.config import get_settings
from app.ml.dataset_builder import DatasetBuilder, DatasetStatistics
from app.ml.features import FEATURE_NAMES
from app.ml.model_registry import MLModelRegistry, ModelMetadata, default_model_registry
from app.ml.models import (
    AgentAnomalyDetector,
    AgentFailurePredictor,
    AgentPerformancePredictor,
)
from sqlalchemy.orm import Session

try:
    from sklearn.metrics import (
        accuracy_score,
        confusion_matrix,
        f1_score,
        mean_absolute_error,
        mean_squared_error,
        precision_score,
        r2_score,
        recall_score,
        roc_auc_score,
    )
    from sklearn.model_selection import train_test_split

    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False


@dataclass
class TrainingResult:
    """Summary of training execution across all three baseline ML models."""

    status: str
    message: str
    dataset_statistics: DatasetStatistics
    version: str
    models_trained: List[str] = field(default_factory=list)
    failure_predictor_metrics: Dict[str, Any] = field(default_factory=dict)
    anomaly_detector_metrics: Dict[str, Any] = field(default_factory=dict)
    performance_predictor_metrics: Dict[str, Any] = field(default_factory=dict)
    training_duration_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class MLTrainingService:
    """End-to-end training and evaluation pipeline for orchestration predictive intelligence."""

    def __init__(
        self,
        registry: Optional[MLModelRegistry] = None,
        min_samples: int = 10,
        random_seed: int = 42,
    ):
        settings = get_settings()
        self.registry = registry or default_model_registry
        self.min_samples = min_samples or settings.ml_min_training_samples
        self.random_seed = random_seed or settings.ml_random_seed
        self.dataset_builder = DatasetBuilder(min_samples=self.min_samples)

    def train_all(
        self,
        db: Optional[Session] = None,
        force_synthetic: bool = False,
        version: str = "1.0.0",
        num_synthetic_samples: int = 100,
    ) -> TrainingResult:
        """Build dataset, train all three models, compute rigorous metrics, and register artifacts."""
        import time

        start_time = time.perf_counter()

        if not SKLEARN_AVAILABLE:
            return TrainingResult(
                status="FAILED",
                message="scikit-learn is not available in the current environment",
                dataset_statistics=DatasetStatistics(),
                version=version,
            )

        # 1. Dataset Extraction
        if force_synthetic or db is None:
            dataset = self.dataset_builder.generate_synthetic_dataset(
                num_samples=num_synthetic_samples,
                random_seed=self.random_seed,
            )
        else:
            dataset = self.dataset_builder.build_from_db(
                db=db,
                allow_synthetic_fallback=force_synthetic,
            )

        if not dataset.statistics.is_sufficient:
            dur_ms = (time.perf_counter() - start_time) * 1000
            return TrainingResult(
                status="INSUFFICIENT_DATA",
                message=dataset.statistics.status_message,
                dataset_statistics=dataset.statistics,
                version=version,
                training_duration_ms=dur_ms,
            )

        X = dataset.X
        y_fail = dataset.y_failure
        y_anom = dataset.y_anomaly
        y_perf = dataset.y_performance

        # 2. Train / Test Split (Stratified if both classes have sufficient samples)
        stratify_target = None
        unique, counts = np.unique(y_fail, return_counts=True)
        if len(unique) >= 2 and np.min(counts) >= 2:
            stratify_target = y_fail

        indices = np.arange(len(X))
        train_idx, test_idx = train_test_split(
            indices,
            test_size=0.25,
            random_state=self.random_seed,
            stratify=stratify_target,
        )

        X_train, X_test = X[train_idx], X[test_idx]
        y_fail_train, y_fail_test = y_fail[train_idx], y_fail[test_idx]
        _, y_anom_test = y_anom[train_idx], y_anom[test_idx]
        y_perf_train, y_perf_test = y_perf[train_idx], y_perf[test_idx]

        models_dir = self.registry.registry_dir
        os.makedirs(models_dir, exist_ok=True)
        trained_models = []

        # 3. Model A: Failure Predictor (Logistic Regression)
        fail_model = AgentFailurePredictor(random_state=self.random_seed)
        fail_model.fit(X_train, y_fail_train, feature_names=FEATURE_NAMES)
        fail_preds = fail_model.predict(X_test)
        fail_probs = fail_model.predict_proba(X_test)

        fail_acc = float(accuracy_score(y_fail_test, fail_preds))
        fail_prec = float(precision_score(y_fail_test, fail_preds, zero_division=0))
        fail_rec = float(recall_score(y_fail_test, fail_preds, zero_division=0))
        fail_f1 = float(f1_score(y_fail_test, fail_preds, zero_division=0))

        roc_auc = None
        if len(np.unique(y_fail_test)) >= 2:
            try:
                roc_auc = float(roc_auc_score(y_fail_test, fail_probs))
            except Exception:
                roc_auc = None

        cm = confusion_matrix(y_fail_test, fail_preds).tolist()
        fail_metrics = {
            "accuracy": fail_acc,
            "precision": fail_prec,
            "recall": fail_rec,
            "f1": fail_f1,
            "roc_auc": roc_auc,
            "confusion_matrix": cm,
            "coefficients": fail_model.get_coefficients(),
        }

        fail_path = os.path.join(models_dir, f"agent_failure_predictor_{version}.joblib")
        fail_model.save(fail_path)
        self.registry.register_model(
            ModelMetadata(
                model_name="agent_failure_predictor",
                model_type="LOGISTIC_REGRESSION",
                version=version,
                training_timestamp=datetime.now(timezone.utc).isoformat(),
                training_samples=len(X_train),
                feature_count=len(FEATURE_NAMES),
                feature_names=FEATURE_NAMES,
                metrics=fail_metrics,
                status="ACTIVE",
                model_path=fail_path,
            )
        )
        trained_models.append("agent_failure_predictor")

        # 4. Model B: Anomaly Detector (Isolation Forest)
        anom_model = AgentAnomalyDetector(random_state=self.random_seed)
        anom_model.fit(X_train, feature_names=FEATURE_NAMES)
        anom_preds = anom_model.predict(X_test)
        anom_scores = anom_model.score_samples(X_test)

        anom_count = int(np.sum(anom_preds == 1))
        anom_ratio = float(anom_count / max(len(anom_preds), 1))
        anom_prec = float(precision_score(y_anom_test, anom_preds, zero_division=0))
        anom_rec = float(recall_score(y_anom_test, anom_preds, zero_division=0))
        anom_f1 = float(f1_score(y_anom_test, anom_preds, zero_division=0))

        anom_metrics = {
            "anomaly_count": anom_count,
            "anomaly_ratio": anom_ratio,
            "score_min": float(np.min(anom_scores)),
            "score_max": float(np.max(anom_scores)),
            "score_mean": float(np.mean(anom_scores)),
            "precision_vs_pseudo_ground_truth": anom_prec,
            "recall_vs_pseudo_ground_truth": anom_rec,
            "f1_vs_pseudo_ground_truth": anom_f1,
        }

        anom_path = os.path.join(models_dir, f"agent_anomaly_detector_{version}.joblib")
        anom_model.save(anom_path)
        self.registry.register_model(
            ModelMetadata(
                model_name="agent_anomaly_detector",
                model_type="ISOLATION_FOREST",
                version=version,
                training_timestamp=datetime.now(timezone.utc).isoformat(),
                training_samples=len(X_train),
                feature_count=len(FEATURE_NAMES),
                feature_names=FEATURE_NAMES,
                metrics=anom_metrics,
                status="ACTIVE",
                model_path=anom_path,
            )
        )
        trained_models.append("agent_anomaly_detector")

        # 5. Model C: Performance Predictor (Random Forest Regressor)
        perf_model = AgentPerformancePredictor(random_state=self.random_seed)
        perf_model.fit(X_train, y_perf_train, feature_names=FEATURE_NAMES)
        perf_preds = perf_model.predict(X_test)

        mae = float(mean_absolute_error(y_perf_test, perf_preds))
        mse = float(mean_squared_error(y_perf_test, perf_preds))
        rmse = float(np.sqrt(mse))
        r2 = None
        if len(y_perf_test) > 1 and np.var(y_perf_test) > 1e-6:
            r2 = float(r2_score(y_perf_test, perf_preds))

        perf_metrics = {
            "mae": mae,
            "rmse": rmse,
            "r2": r2,
            "feature_importances": perf_model.get_feature_importances(),
        }

        perf_path = os.path.join(models_dir, f"agent_performance_predictor_{version}.joblib")
        perf_model.save(perf_path)
        self.registry.register_model(
            ModelMetadata(
                model_name="agent_performance_predictor",
                model_type="RANDOM_FOREST_REGRESSOR",
                version=version,
                training_timestamp=datetime.now(timezone.utc).isoformat(),
                training_samples=len(X_train),
                feature_count=len(FEATURE_NAMES),
                feature_names=FEATURE_NAMES,
                metrics=perf_metrics,
                status="ACTIVE",
                model_path=perf_path,
            )
        )
        trained_models.append("agent_performance_predictor")

        dur_ms = (time.perf_counter() - start_time) * 1000

        return TrainingResult(
            status="SUCCESS",
            message=f"Trained and registered {len(trained_models)} baseline ML models (v{version})",
            dataset_statistics=dataset.statistics,
            version=version,
            models_trained=trained_models,
            failure_predictor_metrics=fail_metrics,
            anomaly_detector_metrics=anom_metrics,
            performance_predictor_metrics=perf_metrics,
            training_duration_ms=dur_ms,
        )
