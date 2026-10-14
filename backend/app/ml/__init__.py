"""Machine Learning Predictive Intelligence & Baseline Learning Engine package."""

from app.ml.dataset_builder import DatasetBuilder, DatasetStatistics, MLDataset
from app.ml.explainability import (
    FeatureContribution,
    MLExplainabilityEngine,
    MLExplanation,
)
from app.ml.features import (
    FEATURE_NAMES,
    AgentFeatureVector,
    encode_task_complexity,
    extract_features_from_telemetry,
)
from app.ml.model_registry import (
    MLModelRegistry,
    ModelMetadata,
    default_model_registry,
)
from app.ml.models import (
    AgentAnomalyDetector,
    AgentFailurePredictor,
    AgentPerformancePredictor,
)
from app.ml.prediction_service import (
    MLPredictionResponse,
    MLPredictionService,
    default_prediction_service,
)
from app.ml.training import MLTrainingService, TrainingResult

__all__ = [
    "AgentFeatureVector",
    "FEATURE_NAMES",
    "encode_task_complexity",
    "extract_features_from_telemetry",
    "DatasetStatistics",
    "MLDataset",
    "DatasetBuilder",
    "AgentFailurePredictor",
    "AgentAnomalyDetector",
    "AgentPerformancePredictor",
    "ModelMetadata",
    "MLModelRegistry",
    "default_model_registry",
    "TrainingResult",
    "MLTrainingService",
    "MLPredictionResponse",
    "MLPredictionService",
    "default_prediction_service",
    "FeatureContribution",
    "MLExplanation",
    "MLExplainabilityEngine",
]
