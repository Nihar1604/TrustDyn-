"""Scikit-learn baseline model wrappers for failure prediction, anomaly detection, and performance estimation."""

import os
from typing import Dict, List, Optional

import numpy as np

try:
    import joblib
    from sklearn.ensemble import IsolationForest, RandomForestRegressor
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False


class AgentFailurePredictor:
    """Predicts execution failure probability P(failure | agent, task, context) using Logistic Regression."""

    def __init__(self, random_state: int = 42):
        self.random_state = random_state
        self.scaler = StandardScaler() if SKLEARN_AVAILABLE else None
        self.model = (
            LogisticRegression(
                max_iter=1000,
                random_state=random_state,
                class_weight="balanced",
                solver="lbfgs",
            )
            if SKLEARN_AVAILABLE
            else None
        )
        self.is_fitted = False
        self.feature_names: List[str] = []

    def fit(self, X: np.ndarray, y: np.ndarray, feature_names: Optional[List[str]] = None) -> "AgentFailurePredictor":
        if not SKLEARN_AVAILABLE:
            raise RuntimeError("scikit-learn is not installed in the environment.")
        if feature_names:
            self.feature_names = list(feature_names)
        X_scaled = self.scaler.fit_transform(X)
        self.model.fit(X_scaled, y)
        self.is_fitted = True
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        """Return failure probability P(y=1) for each sample."""
        if not self.is_fitted:
            # Fallback heuristic: uniform 0.5 failure probability
            return np.full((len(X),), 0.5, dtype=np.float32)
        X_scaled = self.scaler.transform(X)
        probs = self.model.predict_proba(X_scaled)
        # If model only learned 1 class during degenerate fit
        if probs.shape[1] == 1:
            cls = self.model.classes_[0]
            return np.full((len(X),), 1.0 if cls == 1 else 0.0, dtype=np.float32)
        return probs[:, 1]

    def predict(self, X: np.ndarray, threshold: float = 0.5) -> np.ndarray:
        """Return binary prediction (0 = success, 1 = failure)."""
        probs = self.predict_proba(X)
        return (probs >= threshold).astype(np.int32)

    def get_coefficients(self) -> Dict[str, float]:
        """Return model feature coefficients indicating relative contribution to failure probability."""
        if not self.is_fitted or not self.feature_names:
            return {}
        coefs = self.model.coef_[0]
        return {name: float(coef) for name, coef in zip(self.feature_names, coefs)}

    def save(self, filepath: str) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        joblib.dump(self, filepath)

    @classmethod
    def load(cls, filepath: str) -> "AgentFailurePredictor":
        return joblib.load(filepath)


class AgentAnomalyDetector:
    """Unsupervised anomaly detector identifying outlier execution profiles using Isolation Forest."""

    def __init__(self, contamination: float = 0.1, random_state: int = 42):
        self.contamination = contamination
        self.random_state = random_state
        self.scaler = StandardScaler() if SKLEARN_AVAILABLE else None
        self.model = (
            IsolationForest(
                contamination=contamination,
                random_state=random_state,
                n_estimators=100,
            )
            if SKLEARN_AVAILABLE
            else None
        )
        self.is_fitted = False
        self.feature_names: List[str] = []

    def fit(self, X: np.ndarray, feature_names: Optional[List[str]] = None) -> "AgentAnomalyDetector":
        if not SKLEARN_AVAILABLE:
            raise RuntimeError("scikit-learn is not installed in the environment.")
        if feature_names:
            self.feature_names = list(feature_names)
        X_scaled = self.scaler.fit_transform(X)
        self.model.fit(X_scaled)
        self.is_fitted = True
        return self

    def score_samples(self, X: np.ndarray) -> np.ndarray:
        """Return raw anomaly score. Lower scores indicate more anomalous profiles."""
        if not self.is_fitted:
            return np.zeros((len(X),), dtype=np.float32)
        X_scaled = self.scaler.transform(X)
        return self.model.decision_function(X_scaled)

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Return binary anomaly verdict (1 = anomaly / outlier, 0 = normal / inlier)."""
        if not self.is_fitted:
            return np.zeros((len(X),), dtype=np.int32)
        X_scaled = self.scaler.transform(X)
        preds = self.model.predict(X_scaled)
        # IsolationForest returns -1 for anomaly, 1 for inlier
        return np.where(preds == -1, 1, 0).astype(np.int32)

    def save(self, filepath: str) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        joblib.dump(self, filepath)

    @classmethod
    def load(cls, filepath: str) -> "AgentAnomalyDetector":
        return joblib.load(filepath)


class AgentPerformancePredictor:
    """Predicts continuous execution quality/performance score using Random Forest Regression."""

    def __init__(self, n_estimators: int = 50, max_depth: int = 6, random_state: int = 42):
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.random_state = random_state
        self.scaler = StandardScaler() if SKLEARN_AVAILABLE else None
        self.model = (
            RandomForestRegressor(
                n_estimators=n_estimators,
                max_depth=max_depth,
                random_state=random_state,
            )
            if SKLEARN_AVAILABLE
            else None
        )
        self.is_fitted = False
        self.feature_names: List[str] = []

    def fit(
        self, X: np.ndarray, y: np.ndarray, feature_names: Optional[List[str]] = None
    ) -> "AgentPerformancePredictor":
        if not SKLEARN_AVAILABLE:
            raise RuntimeError("scikit-learn is not installed in the environment.")
        if feature_names:
            self.feature_names = list(feature_names)
        X_scaled = self.scaler.fit_transform(X)
        self.model.fit(X_scaled, y)
        self.is_fitted = True
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Return predicted continuous performance score in [0.0, 1.0]."""
        if not self.is_fitted:
            return np.full((len(X),), 0.5, dtype=np.float32)
        X_scaled = self.scaler.transform(X)
        preds = self.model.predict(X_scaled)
        return np.clip(preds, 0.0, 1.0)

    def get_feature_importances(self) -> Dict[str, float]:
        """Return Gini feature importances across trees."""
        if not self.is_fitted or not self.feature_names:
            return {}
        importances = self.model.feature_importances_
        return {name: float(imp) for name, imp in zip(self.feature_names, importances)}

    def save(self, filepath: str) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        joblib.dump(self, filepath)

    @classmethod
    def load(cls, filepath: str) -> "AgentPerformancePredictor":
        return joblib.load(filepath)
