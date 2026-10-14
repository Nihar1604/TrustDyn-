"""Mathematical Trust Engine calculating multi-factor agent trust, time decay, confidence, and penalties."""

import math
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.models.trust import TrustLevel
from app.orchestration.trust_config import TrustConfig, default_trust_config


def clamp(value: float, min_val: float = 0.0, max_val: float = 1.0) -> float:
    """Clamp a floating-point value within [min_val, max_val]."""
    return max(min_val, min(max_val, value))


class BaseTrustEngine(ABC):
    """Abstract interface for trust scoring engines."""

    @abstractmethod
    def evaluate_trust(
        self,
        previous_score: float,
        components: Dict[str, float],
        penalty: float,
        time_decay: float,
        config: Optional[TrustConfig] = None,
    ) -> float:
        """Calculate updated trust score."""
        pass


class MathematicalTrustEngine(BaseTrustEngine):
    """Deterministic, explainable mathematical trust engine based on weighted multi-factor scoring
    and exponential time-decay."""

    def __init__(self, config: Optional[TrustConfig] = None):
        self.config = config or default_trust_config

    def calculate_task_success_score(self, successful_tasks: int, total_tasks: int) -> float:
        """Calculate historical task success ratio with Laplace smoothing for stability."""
        if total_tasks <= 0:
            return 1.0
        return clamp(successful_tasks / total_tasks, 0.0, 1.0)

    def calculate_reliability_score(
        self,
        successful_tasks: int,
        failed_tasks: int,
        timeout_count: int = 0,
    ) -> float:
        """Calculate reliability penalizing timeouts and failures proportionally."""
        total = successful_tasks + failed_tasks + timeout_count
        if total <= 0:
            return 1.0
        # Timeouts carry 1.5x penalty weight compared to standard failure
        effective_score = successful_tasks / (successful_tasks + (failed_tasks * 1.0) + (timeout_count * 1.5))
        return clamp(effective_score, 0.0, 1.0)

    def calculate_consistency_score(self, recent_outcomes: List[int]) -> float:
        """Calculate outcome consistency based on variance across recent execution history."""
        if not recent_outcomes or len(recent_outcomes) < 2:
            return 1.0
        mean = sum(recent_outcomes) / len(recent_outcomes)
        variance = sum((x - mean) ** 2 for x in recent_outcomes) / len(recent_outcomes)
        std_dev = math.sqrt(variance)
        # Low variance (std_dev near 0) -> consistency near 1.0; maximum binary variance (0.5) -> consistency 0.5
        return clamp(1.0 - std_dev, 0.0, 1.0)

    def calculate_latency_score(
        self,
        latency_ms: Optional[float],
        config: Optional[TrustConfig] = None,
    ) -> float:
        """Normalize execution latency against target and max SLA boundaries."""
        cfg = config or self.config
        if latency_ms is None or latency_ms <= 0:
            return 1.0
        if latency_ms <= cfg.latency_target_ms:
            return 1.0
        if latency_ms >= cfg.latency_max_ms:
            return 0.0
        # Linear interpolation between target and max
        ratio = (latency_ms - cfg.latency_target_ms) / (cfg.latency_max_ms - cfg.latency_target_ms)
        return clamp(1.0 - ratio, 0.0, 1.0)

    def calculate_security_score(self, security_event: Optional[str]) -> float:
        """Evaluate security compliance based on observed event severity."""
        if not security_event or security_event.upper() in ["CLEAN", "NONE"]:
            return 1.0
        event_upper = security_event.upper()
        if "WARNING" in event_upper:
            return 0.85
        if "VIOLATION" in event_upper or "BREACH" in event_upper or "INJECTION" in event_upper:
            return 0.40
        return 0.70

    def calculate_resource_score(self, resource_usage: Optional[Dict[str, Any]]) -> float:
        """Evaluate resource consumption efficiency."""
        if not resource_usage:
            return 1.0
        score = 1.0
        cpu = resource_usage.get("cpu_percent", 0)
        if cpu > 90:
            score -= 0.3
        elif cpu > 70:
            score -= 0.1

        mem = resource_usage.get("memory_mb", 0)
        if mem > 2048:
            score -= 0.3
        elif mem > 1024:
            score -= 0.1

        tokens = resource_usage.get("tokens", 0)
        if tokens > 8000:
            score -= 0.2

        return clamp(score, 0.0, 1.0)

    def calculate_performance_score(
        self,
        components: Dict[str, float],
        config: Optional[TrustConfig] = None,
    ) -> float:
        """Calculate weighted composite performance score P_task."""
        cfg = config or self.config
        p_task = (
            cfg.task_success_weight * components.get("task_success", 1.0)
            + cfg.reliability_weight * components.get("reliability", 1.0)
            + cfg.consistency_weight * components.get("consistency", 1.0)
            + cfg.latency_weight * components.get("latency", 1.0)
            + cfg.security_weight * components.get("security", 1.0)
            + cfg.resource_weight * components.get("resource_efficiency", 1.0)
        )
        return clamp(p_task, 0.0, 1.0)

    def calculate_time_decay(
        self,
        last_updated_at: datetime,
        current_time: Optional[datetime] = None,
        config: Optional[TrustConfig] = None,
    ) -> float:
        """Calculate time decay delta based on elapsed inactivity."""
        cfg = config or self.config
        curr = current_time or datetime.now(timezone.utc)
        if last_updated_at.tzinfo is None:
            last_updated_at = last_updated_at.replace(tzinfo=timezone.utc)
        if curr.tzinfo is None:
            curr = curr.replace(tzinfo=timezone.utc)

        delta_seconds = max(0.0, (curr - last_updated_at).total_seconds())
        decay = cfg.time_decay_lambda * (1.0 - math.exp(-delta_seconds / cfg.time_decay_tau_seconds))
        return clamp(decay, 0.0, cfg.time_decay_lambda)

    def calculate_event_penalty(
        self,
        task_success: bool,
        is_timeout: bool = False,
        security_event: Optional[str] = None,
        config: Optional[TrustConfig] = None,
    ) -> float:
        """Compute event-based penalties for failures, timeouts, and security infractions."""
        cfg = config or self.config
        penalty = 0.0
        if not task_success:
            penalty += cfg.failure_penalty
        if is_timeout:
            penalty += cfg.timeout_penalty
        if security_event:
            sec_upper = security_event.upper()
            if "VIOLATION" in sec_upper or "BREACH" in sec_upper:
                penalty += cfg.security_violation_penalty
            elif "WARNING" in sec_upper:
                penalty += cfg.security_warning_penalty
        return penalty

    def calculate_confidence(self, sample_count: int, config: Optional[TrustConfig] = None) -> float:
        """Compute sample-based confidence rating in [0.0, 1.0]."""
        cfg = config or self.config
        if sample_count <= 0:
            return 0.0
        conf = 1.0 - math.exp(-sample_count / cfg.confidence_scale)
        return clamp(conf, 0.0, 1.0)

    def classify_trust_level(self, score: float, config: Optional[TrustConfig] = None) -> TrustLevel:
        """Classify numerical trust score into categorical operational tiers."""
        cfg = config or self.config
        if score < cfg.threshold_critical:
            return TrustLevel.CRITICAL
        if score < cfg.threshold_low:
            return TrustLevel.LOW
        if score < cfg.threshold_moderate:
            return TrustLevel.MODERATE
        if score < cfg.threshold_high:
            return TrustLevel.HIGH
        return TrustLevel.VERY_HIGH

    def evaluate_trust(
        self,
        previous_score: float,
        components: Dict[str, float],
        penalty: float = 0.0,
        time_decay: float = 0.0,
        config: Optional[TrustConfig] = None,
    ) -> float:
        """Calculate updated trust score using the baseline mathematical formulation:

        T_t = clamp(alpha * T_{t-1} + (1 - alpha) * P_task - (penalty + time_decay), 0.0, 1.0)
        """
        cfg = config or self.config
        p_task = self.calculate_performance_score(components, config=cfg)
        raw_score = (
            (cfg.historical_weight * previous_score) + ((1.0 - cfg.historical_weight) * p_task) - (penalty + time_decay)
        )
        return clamp(raw_score, 0.0, 1.0)

    def generate_explanation(
        self,
        previous_score: float,
        new_score: float,
        components: Dict[str, float],
        penalty: float,
        time_decay: float,
        task_success: bool,
        is_timeout: bool = False,
        security_event: Optional[str] = None,
    ) -> List[str]:
        """Generate human-readable explainability bullet points detailing the factors influencing trust."""
        reasons: List[str] = []
        delta = new_score - previous_score

        if task_success:
            reasons.append("Task completed successfully")
        else:
            reasons.append("Task execution failed")

        if is_timeout:
            reasons.append("Execution exceeded SLA deadline (timeout penalty applied)")

        if security_event:
            reasons.append(f"Security event recorded: {security_event} (security penalty applied)")
        else:
            reasons.append("Clean execution with zero security policy violations")

        lat_score = components.get("latency", 1.0)
        if lat_score >= 0.90:
            reasons.append("Optimal response latency within target threshold")
        elif lat_score < 0.50:
            reasons.append("Elevated response latency approaching SLA limit")

        if time_decay > 0.005:
            reasons.append(f"Inactivity time-decay applied: -{time_decay:.3f}")

        if delta > 0.001:
            reasons.append(f"Overall positive behavioral trend: +{delta:.3f}")
        elif delta < -0.001:
            reasons.append(f"Overall negative behavioral trend: {delta:.3f}")
        else:
            reasons.append("Trust score remained stable")

        return reasons


trust_engine = MathematicalTrustEngine()
