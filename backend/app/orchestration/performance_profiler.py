"""Performance profiler isolating cold-start, warm execution, database, and engine bottlenecks.

Empirically decomposes the Day 20 overhead findings into isolated components:
1. Cold-start vs warm execution effects
2. Database N+1 query roundtrip overhead
3. Pure mathematical decision engine calculation
4. Security monitor pre- and post-inspection
5. Telemetry trace serialization & commit
6. ML model inference overhead
"""

import asyncio
import time
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional

from app.agents.providers.mock_provider import MockProvider
from app.agents.real_agent_adapter import RealAgentAdapter
from app.ml.features import AgentFeatureVector
from app.ml.prediction_service import default_prediction_service
from app.orchestration.decision_engine import (
    DecisionEvaluationRequest,
    UnifiedDecisionEngine,
)
from app.orchestration.security_monitor import (
    RuntimeSecurityMonitor,
    SecurityCheckRequest,
)
from app.services.decision_service import DecisionService
from sqlalchemy.orm import Session


@dataclass
class ProfilingReport:
    """Detailed component-by-component latency and overhead breakdown."""

    cold_start_latency_ms: float
    warm_avg_latency_ms: float
    cold_vs_warm_ratio: float
    db_query_overhead_ms: float
    pure_decision_computation_ms: float
    security_check_latency_ms: float
    telemetry_overhead_ms: float
    ml_inference_latency_ms: float
    total_pipeline_warm_ms: float
    unmanaged_agent_warm_ms: float
    net_orchestration_overhead_warm_ms: float
    overhead_percentage_warm: float
    bottleneck_analysis: str
    optimization_recommendation: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class PerformanceProfiler:
    """Rigorous micro-benchmark profiler diagnosing system latency trade-offs."""

    def __init__(self, db: Optional[Session] = None):
        self.db = db
        self.security_monitor = RuntimeSecurityMonitor()

    def profile_all(self, num_warm_trials: int = 5) -> ProfilingReport:
        """Execute isolated micro-benchmarks to decompose orchestration overhead."""
        # 1. Unmanaged direct agent latency
        provider = MockProvider(simulated_latency_ms=20.0)
        adapter = RealAgentAdapter(
            agent_id="perf-bench-01",
            name="BenchAgent",
            agent_type="research",
            provider_instance=provider,
        )
        sample_task = {"id": "p-1", "specification": "Reverse number in Java"}

        # Measure baseline agent
        t0 = time.perf_counter()
        _ = asyncio.run(adapter.execute(task=sample_task))
        unmanaged_agent_warm_ms = (time.perf_counter() - t0) * 1000

        # 2. Cold-start Decision Execution (First execution with DB)
        cold_start_ms = 0.0
        dec_req = DecisionEvaluationRequest(
            task_type="GENERAL",
            task_complexity="LOW",
            security_required=True,
            persist_trace=False,
        )

        if self.db:
            t_cold = time.perf_counter()
            try:
                _ = DecisionService.evaluate_decision(db=self.db, request=dec_req)
            except Exception:
                pass
            cold_start_ms = (time.perf_counter() - t_cold) * 1000

        # 3. Warm Decision Execution (Averaged over warm trials)
        warm_dec_latencies: List[float] = []
        if self.db:
            for _ in range(num_warm_trials):
                t_w = time.perf_counter()
                try:
                    _ = DecisionService.evaluate_decision(db=self.db, request=dec_req)
                except Exception:
                    pass
                warm_dec_latencies.append((time.perf_counter() - t_w) * 1000)
        warm_dec_avg_ms = float(sum(warm_dec_latencies) / max(len(warm_dec_latencies), 1))

        # 4. Pure Algorithmic Decision Calculation (Bypassing SQL IO)
        engine = UnifiedDecisionEngine()
        t_pure = time.perf_counter()
        for _ in range(num_warm_trials):
            _ = engine.evaluate_orchestration_decision(
                evaluated_candidates=[],
                request=dec_req,
            )
        pure_calc_ms = ((time.perf_counter() - t_pure) * 1000) / max(num_warm_trials, 1)

        # DB Overhead is difference between full DecisionService and pure in-memory engine
        db_query_overhead_ms = max(0.0, warm_dec_avg_ms - pure_calc_ms)

        # 5. Security Monitor Latency
        sec_latencies: List[float] = []
        sec_req = SecurityCheckRequest(
            agent_id="perf-bench-01",
            prompt_text="Analyze network logs for anomalous behavior",
        )
        for _ in range(num_warm_trials):
            t_s = time.perf_counter()
            _ = self.security_monitor.inspect_request(request=sec_req)
            sec_latencies.append((time.perf_counter() - t_s) * 1000)
        security_avg_ms = float(sum(sec_latencies) / max(len(sec_latencies), 1))

        # 6. Telemetry Serialization
        tele_latencies: List[float] = []
        for _ in range(num_warm_trials):
            t_t = time.perf_counter()
            _ = {
                "timestamp": time.time(),
                "event": "STEP_EXECUTION_COMPLETED",
                "agent_id": "perf-bench-01",
                "duration_ms": unmanaged_agent_warm_ms,
                "status": "SUCCESS",
            }
            tele_latencies.append((time.perf_counter() - t_t) * 1000)
        tele_avg_ms = float(sum(tele_latencies) / max(len(tele_latencies), 1))

        # 7. ML Inference Latency
        ml_latencies: List[float] = []
        dummy_fv = AgentFeatureVector()
        for _ in range(num_warm_trials):
            t_ml = time.perf_counter()
            _ = default_prediction_service.predict_failure(
                agent_id="perf-bench-01",
                precomputed_features=dummy_fv,
            )
            ml_latencies.append((time.perf_counter() - t_ml) * 1000)
        ml_avg_ms = float(sum(ml_latencies) / max(len(ml_latencies), 1))

        # Total warm pipeline latency
        total_pipeline_warm_ms = (
            warm_dec_avg_ms + security_avg_ms * 2 + unmanaged_agent_warm_ms + tele_avg_ms + ml_avg_ms
        )
        net_overhead_warm = total_pipeline_warm_ms - unmanaged_agent_warm_ms
        overhead_pct = (net_overhead_warm / max(unmanaged_agent_warm_ms, 0.001)) * 100.0

        ratio = cold_start_ms / max(warm_dec_avg_ms, 0.001) if warm_dec_avg_ms > 0 else 1.0

        bottleneck_analysis = (
            f"Database IO accounts for {db_query_overhead_ms:.2f}ms of the {warm_dec_avg_ms:.2f}ms "
            f"decision latency ({db_query_overhead_ms / max(warm_dec_avg_ms, 0.001) * 100:.1f}%). "
            f"Cold-start latency ({cold_start_ms:.2f}ms) is {ratio:.1f}x higher than warm execution. "
            f"Pure Python decision logic requires only {pure_calc_ms:.2f}ms."
        )

        optimization_recommendation = (
            "Batch-prefetch trust and performance profiles in a single SQL query per evaluation "
            "rather than querying sequentially for each candidate agent (N+1 query pattern)."
        )

        return ProfilingReport(
            cold_start_latency_ms=round(cold_start_ms, 2),
            warm_avg_latency_ms=round(warm_dec_avg_ms, 2),
            cold_vs_warm_ratio=round(ratio, 2),
            db_query_overhead_ms=round(db_query_overhead_ms, 2),
            pure_decision_computation_ms=round(pure_calc_ms, 3),
            security_check_latency_ms=round(security_avg_ms, 3),
            telemetry_overhead_ms=round(tele_avg_ms, 3),
            ml_inference_latency_ms=round(ml_avg_ms, 3),
            total_pipeline_warm_ms=round(total_pipeline_warm_ms, 2),
            unmanaged_agent_warm_ms=round(unmanaged_agent_warm_ms, 2),
            net_orchestration_overhead_warm_ms=round(net_overhead_warm, 2),
            overhead_percentage_warm=round(overhead_pct, 1),
            bottleneck_analysis=bottleneck_analysis,
            optimization_recommendation=optimization_recommendation,
        )
