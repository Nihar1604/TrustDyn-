"""Explicit feature definitions and vector extraction for machine learning models.

Strict Zero-Leakage Guarantee:
Every feature in AgentFeatureVector represents information strictly available BEFORE
the execution of a task. Post-execution telemetry outcomes (such as execution duration,
actual completion status, final recovery results, or post-task trust updates) are
categorically excluded from feature inputs and used solely as target labels.
"""

from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional

import numpy as np


@dataclass
class AgentFeatureVector:
    """Pre-execution feature vector describing an agent-task execution candidate."""

    # 1. Trust Engine Metrics (Pre-execution snapshot)
    trust_score: float = 0.5
    trust_confidence: float = 0.0

    # 2. Risk Engine Metrics (Pre-execution snapshot)
    risk_score: float = 0.2

    # 3. Adaptive Historical Intelligence (Pre-execution historical profile)
    historical_success_rate: float = 0.5
    historical_failure_rate: float = 0.5
    recent_success_rate: float = 0.5
    average_latency_ms: float = 100.0
    latency_variance: float = 10.0
    security_violation_rate: float = 0.0
    replacement_rate: float = 0.0
    recovery_rate: float = 0.0
    resource_efficiency: float = 0.5
    token_efficiency: float = 0.5
    trend_score: float = 0.0

    # 4. Task Context & Alignment (Pre-execution specification)
    task_complexity: float = 0.5  # LOW=0.25, MEDIUM=0.5, HIGH=0.75, CRITICAL=1.0
    capability_match: float = 1.0  # 1.0 = exact match, fractional if partial

    # 5. Agent Operational Status
    availability: float = 1.0  # AVAILABLE=1.0, BUSY=0.5, UNAVAILABLE=0.0

    # 6. Orchestration Context
    attempt_number: float = 1.0
    was_retry: float = 0.0
    was_replacement: float = 0.0
    selection_utility: float = 0.5

    def to_list(self) -> List[float]:
        """Convert feature vector to an ordered float array for model consumption."""
        return [
            float(self.trust_score),
            float(self.trust_confidence),
            float(self.risk_score),
            float(self.historical_success_rate),
            float(self.historical_failure_rate),
            float(self.recent_success_rate),
            float(self.average_latency_ms),
            float(self.latency_variance),
            float(self.security_violation_rate),
            float(self.replacement_rate),
            float(self.recovery_rate),
            float(self.task_complexity),
            float(self.capability_match),
            float(self.resource_efficiency),
            float(self.token_efficiency),
            float(self.availability),
            float(self.trend_score),
            float(self.attempt_number),
            float(self.was_retry),
            float(self.was_replacement),
            float(self.selection_utility),
        ]

    def to_dict(self) -> Dict[str, float]:
        """Convert feature vector to dictionary mapping feature name to value."""
        return asdict(self)

    def to_numpy(self) -> np.ndarray:
        """Convert feature vector to 1D numpy array."""
        return np.array(self.to_list(), dtype=np.float64)


# Explicit list of ordered feature names matching AgentFeatureVector.to_list()
FEATURE_NAMES: List[str] = [
    "trust_score",
    "trust_confidence",
    "risk_score",
    "historical_success_rate",
    "historical_failure_rate",
    "recent_success_rate",
    "average_latency_ms",
    "latency_variance",
    "security_violation_rate",
    "replacement_rate",
    "recovery_rate",
    "task_complexity",
    "capability_match",
    "resource_efficiency",
    "token_efficiency",
    "availability",
    "trend_score",
    "attempt_number",
    "was_retry",
    "was_replacement",
    "selection_utility",
]


COMPLEXITY_MAP: Dict[str, float] = {
    "LOW": 0.25,
    "MEDIUM": 0.50,
    "HIGH": 0.75,
    "CRITICAL": 1.00,
}


def encode_task_complexity(complexity: Optional[str]) -> float:
    """Normalize categorical complexity strings into numerical values."""
    if not complexity:
        return 0.50
    return COMPLEXITY_MAP.get(complexity.upper(), 0.50)


def extract_features_from_telemetry(
    telemetry: Any,
    performance_profile: Optional[Any] = None,
    task: Optional[Any] = None,
    agent: Optional[Any] = None,
) -> AgentFeatureVector:
    """Extract a pre-execution feature vector from an ExecutionTelemetry record.

    Ensures zero data leakage: uses telemetry attributes recorded BEFORE or AT execution dispatch.
    """
    # 1. Trust & Confidence snapshot
    trust_score = getattr(telemetry, "trust_score_at_execution", None)
    if trust_score is None:
        trust_score = 0.5
    trust_confidence = getattr(telemetry, "trust_confidence_at_execution", None)
    if trust_confidence is None:
        trust_confidence = 0.0

    # 2. Risk snapshot
    risk_score = getattr(telemetry, "risk_score_at_execution", None)
    if risk_score is None:
        risk_score = 0.2

    # 3. Performance Profile values
    hist_succ = 0.5
    hist_fail = 0.5
    rec_succ = 0.5
    avg_lat = 100.0
    lat_var = 10.0
    sec_rate = 0.0
    rep_rate = 0.0
    recov_rate = 0.0
    res_eff = 0.5
    trend = 0.0

    if performance_profile:
        hist_succ = getattr(performance_profile, "historical_success_rate", 0.5)
        hist_fail = getattr(performance_profile, "historical_failure_rate", 0.5)
        rec_succ = hist_succ
        avg_lat = getattr(performance_profile, "average_latency_ms", 100.0)
        sec_rate = getattr(performance_profile, "historical_security_rate", 0.0)
        rep_rate = getattr(performance_profile, "replacement_count", 0) / max(
            getattr(performance_profile, "total_executions", 1), 1
        )
        recov_rate = getattr(performance_profile, "historical_recovery_rate", 0.0)
        res_eff = getattr(performance_profile, "historical_efficiency_score", 0.5)
        trend = getattr(performance_profile, "trend_score", 0.0)

    # 4. Task Complexity
    complexity_val = 0.5
    if task:
        complexity_val = encode_task_complexity(getattr(task, "complexity", "MEDIUM"))

    # 5. Availability
    avail_val = 1.0
    if agent:
        avail_str = str(getattr(agent, "availability", "AVAILABLE")).upper()
        if "UNAVAILABLE" in avail_str:
            avail_val = 0.0
        elif "BUSY" in avail_str:
            avail_val = 0.5

    # 6. Orchestration fields
    attempt = float(getattr(telemetry, "attempt_number", 1))
    retry = 1.0 if getattr(telemetry, "was_retry", False) else 0.0
    repl = 1.0 if getattr(telemetry, "was_replacement", False) else 0.0
    utility = getattr(telemetry, "selection_utility", None)
    if utility is None:
        utility = 0.5

    return AgentFeatureVector(
        trust_score=float(trust_score),
        trust_confidence=float(trust_confidence),
        risk_score=float(risk_score),
        historical_success_rate=float(hist_succ),
        historical_failure_rate=float(hist_fail),
        recent_success_rate=float(rec_succ),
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
        trend_score=float(trend),
        attempt_number=float(attempt),
        was_retry=float(retry),
        was_replacement=float(repl),
        selection_utility=float(utility),
    )
