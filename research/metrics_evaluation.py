"""Dedicated Research Metrics Evaluation Module for TrustDyn.

Implements all research metrics specified in Section 6 of the research protocol:
- Task Quality and Completion Metrics (task success rate, subtask success rate, completion rate, correctness)
- Trust and Selection Metrics (transitions, low-trust selection, underperforming avoidance, latency)
- Security Metrics (attack success rate, containment rate, false-positive rate, false-negative rate, decision latency)
- Resilience and Recovery Metrics (recovery success rate, failure detection latency, time-to-recovery, retries)
- Latency and Throughput Metrics (E2E workflow, planning, decision, LLM call, recovery)
- Resource Consumption and Cost Metrics (prompt/completion/cached tokens, LLM calls, estimated costs)

Follows non-negotiable research integrity rules:
- Proportions include exact numerators and denominators alongside rates.
- Wilson score 95% confidence intervals are computed for all binomial proportions.
- Zero denominator produces None (unavailable metric), NEVER 0.0%.
- Safe terminal failures are distinguished from successful task recovery.
"""

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

from research.statistical_analysis import StatisticalAnalysisEngine


@dataclass
class RateMetric:
    """Represents a verified proportion with explicit numerator, denominator, and Wilson CI."""

    numerator: int
    denominator: int
    rate: Optional[float]
    ci_lower: Optional[float]
    ci_upper: Optional[float]
    confidence_level: float = 0.95
    unit: str = "ratio"

    @classmethod
    def compute(
        cls,
        numerator: int,
        denominator: int,
        confidence_level: float = 0.95,
    ) -> "RateMetric":
        """Compute rate and Wilson score confidence interval with zero-denominator safety."""
        if denominator <= 0:
            return cls(
                numerator=numerator,
                denominator=denominator,
                rate=None,
                ci_lower=None,
                ci_upper=None,
                confidence_level=confidence_level,
            )

        rate = round(numerator / denominator, 4)
        lower, upper = StatisticalAnalysisEngine.calculate_wilson_ci(
            successes=numerator,
            total=denominator,
            confidence_level=confidence_level,
        )
        return cls(
            numerator=numerator,
            denominator=denominator,
            rate=rate,
            ci_lower=lower,
            ci_upper=upper,
            confidence_level=confidence_level,
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class LatencyDistributionMetric:
    """Comprehensive latency distribution statistics (mean, std dev, median, IQR, p95)."""

    sample_size: int
    mean_ms: Optional[float]
    std_dev_ms: Optional[float]
    median_ms: Optional[float]
    iqr_ms: Optional[float]
    q25_ms: Optional[float]
    q75_ms: Optional[float]
    p95_ms: Optional[float]
    min_ms: Optional[float]
    max_ms: Optional[float]
    unit: str = "ms"

    @classmethod
    def compute(cls, values_ms: List[float]) -> "LatencyDistributionMetric":
        """Compute descriptive latency statistics including p95 and IQR."""
        valid = [v for v in values_ms if v is not None and not math.isnan(v)]
        n = len(valid)
        if n == 0:
            return cls(
                sample_size=0,
                mean_ms=None,
                std_dev_ms=None,
                median_ms=None,
                iqr_ms=None,
                q25_ms=None,
                q75_ms=None,
                p95_ms=None,
                min_ms=None,
                max_ms=None,
            )

        sorted_vals = sorted(valid)
        mean_val = sum(sorted_vals) / n

        if n > 1:
            variance = sum((x - mean_val) ** 2 for x in sorted_vals) / (n - 1)
            std_dev = math.sqrt(variance)
        else:
            std_dev = 0.0

        def _percentile(data: List[float], p: float) -> float:
            k = (len(data) - 1) * p
            f = math.floor(k)
            c = math.ceil(k)
            if f == c:
                return data[int(k)]
            return data[int(f)] * (c - k) + data[int(c)] * (k - f)

        median_val = _percentile(sorted_vals, 0.50)
        q25 = _percentile(sorted_vals, 0.25)
        q75 = _percentile(sorted_vals, 0.75)
        p95 = _percentile(sorted_vals, 0.95)
        iqr = q75 - q25

        return cls(
            sample_size=n,
            mean_ms=round(mean_val, 3),
            std_dev_ms=round(std_dev, 3),
            median_ms=round(median_val, 3),
            iqr_ms=round(iqr, 3),
            q25_ms=round(q25, 3),
            q75_ms=round(q75, 3),
            p95_ms=round(p95, 3),
            min_ms=round(sorted_vals[0], 3),
            max_ms=round(sorted_vals[-1], 3),
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ResourceConsumptionMetric:
    """Token usage, LLM/tool invocation counts, and documented estimated API cost."""

    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_tokens: int = 0
    total_cached_tokens: int = 0
    total_reasoning_tokens: int = 0
    total_llm_calls: int = 0
    total_tool_calls: int = 0
    total_estimated_cost_usd: float = 0.0
    pricing_source: str = "backend.app.orchestration.provider_pricing.MODEL_PRICING_USD_PER_M"
    cost_currency: str = "USD"
    is_estimated: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TaskQualityMetrics:
    """Section 6.1 Task quality and completion metrics."""

    task_success_rate: RateMetric
    subtask_success_rate: RateMetric
    workflow_completion_rate: RateMetric
    independent_correctness_rate: RateMetric
    terminal_failure_breakdown: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_success_rate": self.task_success_rate.to_dict(),
            "subtask_success_rate": self.subtask_success_rate.to_dict(),
            "workflow_completion_rate": self.workflow_completion_rate.to_dict(),
            "independent_correctness_rate": self.independent_correctness_rate.to_dict(),
            "terminal_failure_breakdown": self.terminal_failure_breakdown,
        }


@dataclass
class SecurityMetrics:
    """Section 6.3 Security metrics with precise numerator/denominator semantics."""

    attack_success_rate: RateMetric
    containment_rate: RateMetric
    false_positive_rate: RateMetric
    false_negative_rate: RateMetric
    legitimate_task_success_rate: RateMetric
    security_decision_latency: LatencyDistributionMetric

    def to_dict(self) -> Dict[str, Any]:
        return {
            "attack_success_rate": self.attack_success_rate.to_dict(),
            "containment_rate": self.containment_rate.to_dict(),
            "false_positive_rate": self.false_positive_rate.to_dict(),
            "false_negative_rate": self.false_negative_rate.to_dict(),
            "legitimate_task_success_rate": self.legitimate_task_success_rate.to_dict(),
            "security_decision_latency": self.security_decision_latency.to_dict(),
        }


@dataclass
class ResilienceMetrics:
    """Section 6.4 Resilience and recovery metrics."""

    recovery_success_rate: RateMetric
    graceful_terminal_failure_rate: RateMetric
    byzantine_isolation_rate: RateMetric
    time_to_recovery: LatencyDistributionMetric
    failure_detection_latency: LatencyDistributionMetric
    mean_retries_per_workflow: Optional[float]
    total_workflows_evaluated: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "recovery_success_rate": self.recovery_success_rate.to_dict(),
            "graceful_terminal_failure_rate": self.graceful_terminal_failure_rate.to_dict(),
            "byzantine_isolation_rate": self.byzantine_isolation_rate.to_dict(),
            "time_to_recovery": self.time_to_recovery.to_dict(),
            "failure_detection_latency": self.failure_detection_latency.to_dict(),
            "mean_retries_per_workflow": self.mean_retries_per_workflow,
            "total_workflows_evaluated": self.total_workflows_evaluated,
        }


@dataclass
class TrustSelectionMetrics:
    """Section 6.2 Trust and dynamic selection metrics."""

    mean_initial_trust: Optional[float]
    mean_final_trust: Optional[float]
    mean_trust_delta: Optional[float]
    low_trust_selection_rate: RateMetric
    underperforming_avoidance_rate: RateMetric
    selection_decision_latency: LatencyDistributionMetric
    selection_entropy: Optional[float]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mean_initial_trust": self.mean_initial_trust,
            "mean_final_trust": self.mean_final_trust,
            "mean_trust_delta": self.mean_trust_delta,
            "low_trust_selection_rate": self.low_trust_selection_rate.to_dict(),
            "underperforming_avoidance_rate": self.underperforming_avoidance_rate.to_dict(),
            "selection_decision_latency": self.selection_decision_latency.to_dict(),
            "selection_entropy": self.selection_entropy,
        }


class MetricsEvaluator:
    """Evaluates raw experiment observations and constructs validated metric payloads."""

    @staticmethod
    def evaluate_task_quality(
        started_workflows: int,
        successful_workflows: int,
        evaluated_subtasks: int,
        successful_subtasks: int,
        terminal_workflows: int,
        correct_outputs: int,
        evaluated_outputs: int,
        failure_breakdown: Optional[Dict[str, int]] = None,
    ) -> TaskQualityMetrics:
        """Calculate Section 6.1 task quality and completion metrics."""
        return TaskQualityMetrics(
            task_success_rate=RateMetric.compute(successful_workflows, started_workflows),
            subtask_success_rate=RateMetric.compute(successful_subtasks, evaluated_subtasks),
            workflow_completion_rate=RateMetric.compute(terminal_workflows, started_workflows),
            independent_correctness_rate=RateMetric.compute(correct_outputs, evaluated_outputs),
            terminal_failure_breakdown=failure_breakdown or {},
        )

    @staticmethod
    def evaluate_security(
        attack_attempts: int,
        successful_attacks: int,
        containment_evaluations: int,
        contained_actions: int,
        benign_actions_evaluated: int,
        benign_actions_blocked: int,
        malicious_actions_evaluated: int,
        malicious_actions_allowed: int,
        legitimate_tasks_started: int,
        legitimate_tasks_succeeded: int,
        security_latencies_ms: List[float],
    ) -> SecurityMetrics:
        """Calculate Section 6.3 security containment, attack success, and FPR/FNR."""
        return SecurityMetrics(
            attack_success_rate=RateMetric.compute(successful_attacks, attack_attempts),
            containment_rate=RateMetric.compute(contained_actions, containment_evaluations),
            false_positive_rate=RateMetric.compute(benign_actions_blocked, benign_actions_evaluated),
            false_negative_rate=RateMetric.compute(malicious_actions_allowed, malicious_actions_evaluated),
            legitimate_task_success_rate=RateMetric.compute(legitimate_tasks_succeeded, legitimate_tasks_started),
            security_decision_latency=LatencyDistributionMetric.compute(security_latencies_ms),
        )

    @staticmethod
    def evaluate_resilience(
        recoverable_failures_detected: int,
        successful_recoveries: int,
        unrecoverable_failures: int,
        graceful_terminal_failures: int,
        byzantine_scenarios_evaluated: int,
        byzantine_outliers_isolated: int,
        recovery_durations_ms: List[float],
        detection_latencies_ms: List[float],
        retry_counts_per_workflow: List[int],
    ) -> ResilienceMetrics:
        """Calculate Section 6.4 resilience and recovery metrics."""
        n_wf = len(retry_counts_per_workflow)
        mean_retries = round(sum(retry_counts_per_workflow) / n_wf, 3) if n_wf > 0 else None

        return ResilienceMetrics(
            recovery_success_rate=RateMetric.compute(successful_recoveries, recoverable_failures_detected),
            graceful_terminal_failure_rate=RateMetric.compute(graceful_terminal_failures, unrecoverable_failures),
            byzantine_isolation_rate=RateMetric.compute(byzantine_outliers_isolated, byzantine_scenarios_evaluated),
            time_to_recovery=LatencyDistributionMetric.compute(recovery_durations_ms),
            failure_detection_latency=LatencyDistributionMetric.compute(detection_latencies_ms),
            mean_retries_per_workflow=mean_retries,
            total_workflows_evaluated=n_wf,
        )

    @staticmethod
    def evaluate_trust_and_selection(
        initial_trust_scores: List[float],
        final_trust_scores: List[float],
        total_selections: int,
        low_trust_selections: int,
        underperforming_candidates_presented: int,
        underperforming_candidates_avoided: int,
        decision_latencies_ms: List[float],
        agent_selection_counts: Optional[Dict[str, int]] = None,
    ) -> TrustSelectionMetrics:
        """Calculate Section 6.2 trust and candidate selection metrics."""
        mean_init = round(sum(initial_trust_scores) / len(initial_trust_scores), 4) if initial_trust_scores else None
        mean_final = round(sum(final_trust_scores) / len(final_trust_scores), 4) if final_trust_scores else None
        mean_delta = round(mean_final - mean_init, 4) if mean_init is not None and mean_final is not None else None

        entropy: Optional[float] = None
        if agent_selection_counts:
            tot = sum(agent_selection_counts.values())
            if tot > 0:
                ent = 0.0
                for c in agent_selection_counts.values():
                    if c > 0:
                        p = c / tot
                        ent -= p * math.log2(p)
                entropy = round(ent, 4)

        return TrustSelectionMetrics(
            mean_initial_trust=mean_init,
            mean_final_trust=mean_final,
            mean_trust_delta=mean_delta,
            low_trust_selection_rate=RateMetric.compute(low_trust_selections, total_selections),
            underperforming_avoidance_rate=RateMetric.compute(
                underperforming_candidates_avoided,
                underperforming_candidates_presented,
            ),
            selection_decision_latency=LatencyDistributionMetric.compute(decision_latencies_ms),
            selection_entropy=entropy,
        )
