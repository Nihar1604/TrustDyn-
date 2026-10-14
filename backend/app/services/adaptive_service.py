"""Service layer for Adaptive Learning, Historical Intelligence profiling, and Recommendations."""

from datetime import datetime, timezone
from typing import Dict, List, Optional

from app.core.exceptions import AgentNotFoundException
from app.core.logging import logger
from app.models.adaptive import AgentPerformanceProfile, TrendStatus
from app.models.agent import Agent, AgentAvailability, AgentSecurityStatus, AgentStatus
from app.models.security import AgentRiskAssessment
from app.models.telemetry import ExecutionTelemetry
from app.models.trust import AgentTrustProfile
from app.orchestration.adaptive_config import AdaptiveConfig, default_adaptive_config
from app.orchestration.adaptive_engine import HistoricalAdaptiveEngine
from app.schemas.adaptive import (
    AdaptiveRecommendationRequest,
    AdaptiveRecommendationResponse,
    AgentLeaderboardEntry,
    AgentRecommendationItem,
    AgentTaskPerformanceResponse,
    AgentTrendResponse,
    LeaderboardResponse,
    TaskCategoryPerformanceItem,
)
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload


class AdaptiveService:
    """Service managing historical intelligence profiling, trend analytics, and recommendations."""

    def __init__(self, config: Optional[AdaptiveConfig] = None):
        self.config = config or default_adaptive_config
        self.engine = HistoricalAdaptiveEngine(config=self.config)

    @classmethod
    def update_agent_performance(
        cls,
        db: Session,
        agent_id: str,
        config: Optional[AdaptiveConfig] = None,
    ) -> List[AgentPerformanceProfile]:
        """Aggregate telemetry observations and upsert historical performance profiles across all dimensions."""
        cfg = config or default_adaptive_config
        engine = HistoricalAdaptiveEngine(config=cfg)
        now = datetime.now(timezone.utc)

        # 1. Fetch agent
        agent = db.query(Agent).filter(Agent.id == agent_id).first()
        if not agent:
            logger.warning("AdaptiveService.update_agent_performance: Agent '%s' not found", agent_id)
            return []

        # 2. Fetch all telemetry records for this agent with joined task and subtask
        telemetries: List[ExecutionTelemetry] = (
            db.query(ExecutionTelemetry)
            .options(joinedload(ExecutionTelemetry.task), joinedload(ExecutionTelemetry.subtask))
            .filter(ExecutionTelemetry.agent_id == agent_id)
            .order_by(ExecutionTelemetry.started_at.asc())
            .all()
        )

        if not telemetries:
            logger.info("AdaptiveService: No telemetry observations found for agent '%s'", agent_id)
            return []

        updated_profiles: List[AgentPerformanceProfile] = []

        # Helper to upsert a profile row
        def _upsert_profile(cat: str, cap: str, obs_list: List[ExecutionTelemetry]) -> AgentPerformanceProfile:
            metrics = engine.evaluate_performance(obs_list, current_time=now)
            delta, trend_status_val, _ = engine.detect_trend(obs_list, current_time=now)

            profile = (
                db.query(AgentPerformanceProfile)
                .filter(
                    AgentPerformanceProfile.agent_id == agent_id,
                    AgentPerformanceProfile.task_category == cat,
                    AgentPerformanceProfile.capability == cap,
                )
                .first()
            )

            if not profile:
                profile = AgentPerformanceProfile(
                    agent_id=agent_id,
                    task_category=cat,
                    capability=cap,
                )
                db.add(profile)

            profile.total_executions = metrics["total_executions"]
            profile.successful_executions = metrics["successful_executions"]
            profile.failed_executions = metrics["failed_executions"]
            profile.timeout_count = metrics["timeout_count"]
            profile.security_violation_count = metrics["security_violation_count"]
            profile.retry_count = metrics["retry_count"]
            profile.replacement_count = metrics["replacement_count"]
            profile.average_latency_ms = metrics["average_latency_ms"]
            profile.historical_success_rate = metrics["historical_success_rate"]
            profile.historical_failure_rate = metrics["historical_failure_rate"]
            profile.historical_security_rate = metrics["historical_security_rate"]
            profile.historical_recovery_rate = metrics["historical_recovery_rate"]
            profile.historical_efficiency_score = metrics["historical_efficiency_score"]
            profile.performance_score = metrics["adjusted_performance_score"]
            profile.trend_score = delta
            profile.trend_status = trend_status_val
            profile.confidence = metrics["confidence"]
            profile.last_execution_at = metrics["last_execution_at"]

            return profile

        # A. Overall Profile
        overall_profile = _upsert_profile("OVERALL", "OVERALL", telemetries)
        updated_profiles.append(overall_profile)

        # B. Group by Task Category
        category_map: Dict[str, List[ExecutionTelemetry]] = {}
        for t in telemetries:
            cat = "GENERAL"
            if t.task and t.task.task_type:
                cat = str(t.task.task_type).upper()
            category_map.setdefault(cat, []).append(t)

        for cat, obs_group in category_map.items():
            prof = _upsert_profile(cat, "OVERALL", obs_group)
            updated_profiles.append(prof)

        # C. Group by Capability
        capability_map: Dict[str, List[ExecutionTelemetry]] = {}
        for t in telemetries:
            if t.subtask and t.subtask.required_capabilities:
                for c in t.subtask.required_capabilities:
                    capability_map.setdefault(c.lower(), []).append(t)

        for cap, obs_group in capability_map.items():
            prof = _upsert_profile("OVERALL", cap, obs_group)
            updated_profiles.append(prof)

        try:
            db.commit()
            for p in updated_profiles:
                db.refresh(p)
            logger.info(
                "AdaptiveService: Successfully updated %d performance profiles for agent '%s'",
                len(updated_profiles),
                agent_id,
            )
        except Exception as e:
            db.rollback()
            logger.error("AdaptiveService: Failed to commit performance profiles for agent '%s': %s", agent_id, str(e))
            raise

        return updated_profiles

    @classmethod
    def get_agent_performance(
        cls,
        db: Session,
        agent_id: str,
        task_category: str = "OVERALL",
        capability: str = "OVERALL",
    ) -> Optional[AgentPerformanceProfile]:
        """Retrieve a specific performance profile record."""
        return (
            db.query(AgentPerformanceProfile)
            .filter(
                AgentPerformanceProfile.agent_id == agent_id,
                AgentPerformanceProfile.task_category == task_category.upper(),
                AgentPerformanceProfile.capability == capability,
            )
            .first()
        )

    @classmethod
    def get_agent_trend(
        cls,
        db: Session,
        agent_id: str,
        config: Optional[AdaptiveConfig] = None,
    ) -> AgentTrendResponse:
        """Evaluate and return performance trajectory, trend score, and degradation summary."""
        cfg = config or default_adaptive_config
        engine = HistoricalAdaptiveEngine(config=cfg)

        agent = db.query(Agent).filter(Agent.id == agent_id).first()
        if not agent:
            raise AgentNotFoundException(agent_id=agent_id)

        telemetries: List[ExecutionTelemetry] = (
            db.query(ExecutionTelemetry)
            .filter(ExecutionTelemetry.agent_id == agent_id)
            .order_by(ExecutionTelemetry.started_at.asc())
            .all()
        )

        overall_perf = engine.evaluate_performance(telemetries)
        delta, trend_status_val, details = engine.detect_trend(telemetries)

        return AgentTrendResponse(
            agent_id=agent.id,
            agent_name=agent.name,
            overall_performance_score=overall_perf["adjusted_performance_score"],
            historical_confidence=overall_perf["confidence"],
            trend_score=delta,
            trend_status=trend_status_val,
            recent_executions_count=details["recent_count"],
            recent_success_rate=details["recent_success_rate"],
            recent_average_latency_ms=details["recent_avg_latency_ms"],
            historical_baseline_score=details["baseline_score"],
            explanation=details["explanation"],
        )

    @classmethod
    def get_task_specific_performance(
        cls,
        db: Session,
        agent_id: str,
    ) -> AgentTaskPerformanceResponse:
        """Retrieve breakdown of agent performance across all recorded task domains."""
        agent = db.query(Agent).filter(Agent.id == agent_id).first()
        if not agent:
            raise AgentNotFoundException(agent_id=agent_id)

        profiles = (
            db.query(AgentPerformanceProfile)
            .filter(
                AgentPerformanceProfile.agent_id == agent_id,
                AgentPerformanceProfile.task_category != "OVERALL",
                AgentPerformanceProfile.capability == "OVERALL",
            )
            .order_by(desc(AgentPerformanceProfile.performance_score))
            .all()
        )

        items = [
            TaskCategoryPerformanceItem(
                task_category=p.task_category,
                performance_score=p.performance_score,
                success_rate=p.historical_success_rate,
                total_executions=p.total_executions,
                average_latency_ms=p.average_latency_ms,
                confidence=p.confidence,
            )
            for p in profiles
        ]

        return AgentTaskPerformanceResponse(
            agent_id=agent.id,
            agent_name=agent.name,
            categories=items,
        )

    @classmethod
    def recommend_agents(
        cls,
        db: Session,
        request: AdaptiveRecommendationRequest,
        config: Optional[AdaptiveConfig] = None,
    ) -> AdaptiveRecommendationResponse:
        """Produce explainable agent recommendations blending current trust, risk, and historical intelligence."""
        cfg = config or default_adaptive_config
        engine = HistoricalAdaptiveEngine(config=cfg)

        task_cat = (request.task_category or "GENERAL").upper()
        req_caps = [c.lower() for c in (request.required_capabilities or [])]
        now = datetime.now(timezone.utc)

        # 1. Fetch all agents
        agents = db.query(Agent).all()

        recommendations: List[AgentRecommendationItem] = []

        for agent in agents:
            # Check basic eligibility
            is_active = agent.status == AgentStatus.ACTIVE.value
            is_avail = agent.availability == AgentAvailability.AVAILABLE.value
            is_safe = agent.security_status not in [
                AgentSecurityStatus.SUSPICIOUS.value,
                AgentSecurityStatus.COMPROMISED.value,
                AgentSecurityStatus.BLOCKED.value,
            ]
            has_caps = True
            if req_caps:
                agent_caps = [c.lower() for c in (agent.capabilities or [])]
                has_caps = any(rc in agent_caps for rc in req_caps)

            is_eligible = is_active and is_avail and is_safe and has_caps

            # Current Trust
            trust_prof = db.query(AgentTrustProfile).filter(AgentTrustProfile.agent_id == agent.id).first()
            current_trust = trust_prof.current_score if trust_prof else (agent.trust_score or 0.5)

            # Current Risk
            risk_assess = (
                db.query(AgentRiskAssessment)
                .filter(AgentRiskAssessment.agent_id == agent.id)
                .order_by(desc(AgentRiskAssessment.created_at))
                .first()
            )
            current_risk = risk_assess.risk_score if risk_assess else (1.0 - current_trust)

            # Task-Category Specific Profile
            cat_prof = (
                db.query(AgentPerformanceProfile)
                .filter(
                    AgentPerformanceProfile.agent_id == agent.id,
                    AgentPerformanceProfile.task_category == task_cat,
                    AgentPerformanceProfile.capability == "OVERALL",
                )
                .first()
            )

            # Historical Overall Profile
            overall_prof = (
                db.query(AgentPerformanceProfile)
                .filter(
                    AgentPerformanceProfile.agent_id == agent.id,
                    AgentPerformanceProfile.task_category == "OVERALL",
                    AgentPerformanceProfile.capability == "OVERALL",
                )
                .first()
            )

            hist_score = (
                overall_prof.performance_score
                if overall_prof
                else (cat_prof.performance_score if cat_prof else cfg.cold_start_prior_score)
            )
            hist_conf = overall_prof.confidence if overall_prof else (cat_prof.confidence if cat_prof else 0.0)
            trend_val = (
                overall_prof.trend_status
                if overall_prof
                else (cat_prof.trend_status if cat_prof else TrendStatus.STABLE.value)
            )
            succ_rate = (
                overall_prof.historical_success_rate
                if overall_prof
                else (
                    cat_prof.historical_success_rate
                    if cat_prof
                    else (
                        (agent.successful_tasks / agent.total_tasks)
                        if agent.total_tasks and agent.total_tasks > 0
                        else 0.0
                    )
                )
            )
            total_execs = (
                overall_prof.total_executions
                if overall_prof
                else (cat_prof.total_executions if cat_prof else (agent.total_tasks or 0))
            )
            cat_score = cat_prof.performance_score if cat_prof else hist_score
            effective_conf = cat_prof.confidence if cat_prof else hist_conf

            # Recommendation Tier & Explanation
            tier, reason = engine.generate_recommendation_tier(
                is_eligible=is_eligible,
                historical_score=cat_score,
                confidence=effective_conf,
                trend_status=trend_val,
                current_risk=current_risk,
            )

            # Additional contextual explanation
            if is_eligible:
                if cat_prof and cat_prof.total_executions >= 3:
                    reason += (
                        f" Dedicated historical score of {cat_score:.2f} across "
                        f"{cat_prof.total_executions} {task_cat} tasks."
                    )
                elif hist_conf < 0.30:
                    reason += " Limited historical data; evaluation supplemented by initial trust prior."

            recommendations.append(
                AgentRecommendationItem(
                    agent_id=agent.id,
                    agent_name=agent.name,
                    agent_type=agent.agent_type,
                    recommendation_tier=tier,
                    historical_score=round(hist_score, 4),
                    historical_confidence=round(hist_conf, 4),
                    task_category_score=round(cat_score, 4),
                    current_trust=round(current_trust, 4),
                    current_risk=round(current_risk, 4),
                    trend_status=trend_val,
                    success_rate=round(succ_rate, 4),
                    total_executions=total_execs,
                    reason=reason,
                )
            )

        # Sort recommendations:
        # Tier priority: HIGHLY_RECOMMENDED (4) > RECOMMENDED (3) > NEUTRAL (2) > DEGRADED (1) > DISQUALIFIED (0)
        tier_weights = {
            "HIGHLY_RECOMMENDED": 4,
            "RECOMMENDED": 3,
            "NEUTRAL": 2,
            "DEGRADED": 1,
            "DISQUALIFIED": 0,
        }

        recommendations.sort(
            key=lambda r: (
                tier_weights.get(r.recommendation_tier, 0),
                r.task_category_score,
                r.historical_score,
                r.current_trust,
            ),
            reverse=True,
        )

        return AdaptiveRecommendationResponse(
            task_category=task_cat,
            required_capabilities=req_caps,
            recommendations=recommendations[: request.limit],
            timestamp=now,
        )

    @classmethod
    def get_leaderboard(
        cls,
        db: Session,
        task_category: str = "OVERALL",
        limit: int = 10,
    ) -> LeaderboardResponse:
        """Retrieve domain leaderboard of top-ranked agents by historical performance score."""
        cat = task_category.upper()
        profiles = (
            db.query(AgentPerformanceProfile)
            .join(Agent, AgentPerformanceProfile.agent_id == Agent.id)
            .filter(
                AgentPerformanceProfile.task_category == cat,
                AgentPerformanceProfile.capability == "OVERALL",
                Agent.status == AgentStatus.ACTIVE.value,
            )
            .order_by(desc(AgentPerformanceProfile.performance_score))
            .limit(limit)
            .all()
        )

        entries: List[AgentLeaderboardEntry] = []
        for idx, p in enumerate(profiles, start=1):
            entries.append(
                AgentLeaderboardEntry(
                    rank=idx,
                    agent_id=p.agent_id,
                    agent_name=p.agent.name if p.agent else "Unknown",
                    agent_type=p.agent.agent_type if p.agent else "UNKNOWN",
                    task_category=p.task_category,
                    performance_score=round(p.performance_score, 4),
                    success_rate=round(p.historical_success_rate, 4),
                    total_executions=p.total_executions,
                    average_latency_ms=round(p.average_latency_ms, 2),
                    confidence=round(p.confidence, 4),
                    trend_status=p.trend_status,
                )
            )

        return LeaderboardResponse(
            task_category=cat,
            total_agents=len(entries),
            entries=entries,
        )
