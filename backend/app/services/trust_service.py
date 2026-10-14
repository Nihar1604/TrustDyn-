"""Trust Service handling persistent trust profiles, transactional updates, time decay, and audit event logs."""

import logging
from datetime import datetime, timezone
from typing import List, Optional

from app.core.exceptions import AgentNotFoundException
from app.models.agent import Agent
from app.models.trust import (
    AgentTrustEvent,
    AgentTrustProfile,
    TrustEventType,
)
from app.orchestration.trust_config import TrustConfig, default_trust_config
from app.orchestration.trust_engine import trust_engine
from app.schemas.trust import (
    AgentTrustEventResponse,
    AgentTrustProfileResponse,
    TrustComponents,
    TrustExplanation,
    TrustObservationRequest,
    TrustUpdateResponse,
)
from sqlalchemy.orm import Session

logger = logging.getLogger("trust_orchestrator")


class TrustService:
    """Service layer encapsulating Agent Trust Profile persistence, mathematical updates, and audit trails."""

    @staticmethod
    def profile_to_response(
        profile: AgentTrustProfile, config: Optional[TrustConfig] = None
    ) -> AgentTrustProfileResponse:
        """Convert an AgentTrustProfile ORM model into a serialized Pydantic response."""
        cfg = config or default_trust_config
        trust_level_enum = trust_engine.classify_trust_level(profile.current_score, cfg)
        components = TrustComponents(
            task_success=round(profile.task_success_score, 4),
            reliability=round(profile.reliability_score, 4),
            consistency=round(profile.consistency_score, 4),
            latency=round(profile.latency_score, 4),
            security=round(profile.security_score, 4),
            resource_efficiency=round(profile.resource_score, 4),
        )
        return AgentTrustProfileResponse(
            agent_id=profile.agent_id,
            trust_score=round(profile.current_score, 4),
            trust_level=trust_level_enum.value,
            confidence=round(profile.confidence, 4),
            sample_count=profile.sample_count,
            components=components,
            last_updated_at=profile.last_updated_at,
            created_at=profile.created_at,
            updated_at=profile.updated_at,
        )

    @staticmethod
    def get_or_create_trust_profile(
        db: Session,
        agent_id: str,
        config: Optional[TrustConfig] = None,
    ) -> AgentTrustProfile:
        """Retrieve existing trust profile for an agent or initialize a default cold-start profile."""
        agent = db.query(Agent).filter(Agent.id == agent_id).first()
        if not agent:
            raise AgentNotFoundException(agent_id)

        profile = db.query(AgentTrustProfile).filter(AgentTrustProfile.agent_id == agent_id).first()
        if not profile:
            cfg = config or default_trust_config
            profile = AgentTrustProfile(
                agent_id=agent_id,
                current_score=cfg.initial_trust,
                task_success_score=1.0,
                reliability_score=1.0,
                consistency_score=1.0,
                latency_score=1.0,
                security_score=1.0,
                resource_score=1.0,
                confidence=0.0,
                sample_count=0,
                last_updated_at=datetime.now(timezone.utc),
            )
            db.add(profile)
            # Sync initial score to agent record
            agent.trust_score = cfg.initial_trust
            db.commit()
            db.refresh(profile)
            logger.info(
                "Initialized cold-start trust profile: agent_id=%s initial_score=%.2f", agent_id, cfg.initial_trust
            )

        return profile

    @staticmethod
    def get_trust_profile(db: Session, agent_id: str) -> AgentTrustProfileResponse:
        """Retrieve the trust profile response for an agent."""
        profile = TrustService.get_or_create_trust_profile(db=db, agent_id=agent_id)
        return TrustService.profile_to_response(profile)

    @staticmethod
    def list_trust_profiles(
        db: Session,
        skip: int = 0,
        limit: int = 50,
    ) -> List[AgentTrustProfileResponse]:
        """List all agent trust profiles with pagination."""
        # Ensure all existing agents have trust profiles
        agents = db.query(Agent).offset(skip).limit(limit).all()
        results: List[AgentTrustProfileResponse] = []
        for agent in agents:
            profile = TrustService.get_or_create_trust_profile(db=db, agent_id=agent.id)
            results.append(TrustService.profile_to_response(profile))
        return results

    @staticmethod
    def update_trust(
        db: Session,
        agent_id: str,
        observation: TrustObservationRequest,
        config: Optional[TrustConfig] = None,
    ) -> TrustUpdateResponse:
        """Ingest a task observation, calculate multi-factor scores, update profile, and record audit event."""
        cfg = config or default_trust_config

        # 1. Fetch Agent
        agent = db.query(Agent).filter(Agent.id == agent_id).first()
        if not agent:
            raise AgentNotFoundException(agent_id)

        # 2. Concurrency-safe profile query with row lock where supported
        query = db.query(AgentTrustProfile).filter(AgentTrustProfile.agent_id == agent_id)
        try:
            profile = query.with_for_update().first()
        except Exception:
            # Fallback for backends without with_for_update (e.g. SQLite test engine)
            profile = query.first()

        if not profile:
            profile = AgentTrustProfile(
                agent_id=agent_id,
                current_score=cfg.initial_trust,
                task_success_score=1.0,
                reliability_score=1.0,
                consistency_score=1.0,
                latency_score=1.0,
                security_score=1.0,
                resource_score=1.0,
                confidence=0.0,
                sample_count=0,
                last_updated_at=datetime.now(timezone.utc),
            )
            db.add(profile)
            db.flush()

        previous_score = profile.current_score

        # 3. Update Agent execution metrics
        agent.total_tasks += 1
        if observation.task_success:
            agent.successful_tasks += 1
        else:
            agent.failed_tasks += 1

        agent.success_rate = round(agent.successful_tasks / agent.total_tasks, 4)

        if observation.execution_latency_ms is not None and observation.execution_latency_ms > 0:
            if agent.average_latency <= 0.0:
                agent.average_latency = observation.execution_latency_ms
            else:
                agent.average_latency = (
                    (agent.average_latency * (agent.total_tasks - 1)) + observation.execution_latency_ms
                ) / agent.total_tasks

        # 4. Fetch recent events to compute consistency score
        recent_events = (
            db.query(AgentTrustEvent)
            .filter(AgentTrustEvent.agent_id == agent_id)
            .order_by(AgentTrustEvent.created_at.desc())
            .limit(10)
            .all()
        )
        recent_outcomes = [1 if e.event_type == TrustEventType.TASK_SUCCESS.value else 0 for e in recent_events]
        recent_outcomes.insert(0, 1 if observation.task_success else 0)

        # 5. Compute Component Scores
        task_success_score = trust_engine.calculate_task_success_score(
            successful_tasks=agent.successful_tasks,
            total_tasks=agent.total_tasks,
        )
        reliability_score = trust_engine.calculate_reliability_score(
            successful_tasks=agent.successful_tasks,
            failed_tasks=agent.failed_tasks,
            timeout_count=1 if observation.is_timeout else 0,
        )
        consistency_score = trust_engine.calculate_consistency_score(recent_outcomes=recent_outcomes)
        latency_score = trust_engine.calculate_latency_score(
            latency_ms=observation.execution_latency_ms,
            config=cfg,
        )
        security_score = trust_engine.calculate_security_score(security_event=observation.security_event)
        resource_score = trust_engine.calculate_resource_score(resource_usage=observation.resource_usage)

        components_dict = {
            "task_success": task_success_score,
            "reliability": reliability_score,
            "consistency": consistency_score,
            "latency": latency_score,
            "security": security_score,
            "resource_efficiency": resource_score,
        }

        # 6. Compute Performance, Penalties & Time Decay
        perf_score = trust_engine.calculate_performance_score(components=components_dict, config=cfg)
        penalty = trust_engine.calculate_event_penalty(
            task_success=observation.task_success,
            is_timeout=observation.is_timeout,
            security_event=observation.security_event,
            config=cfg,
        )
        time_decay = trust_engine.calculate_time_decay(
            last_updated_at=profile.last_updated_at,
            config=cfg,
        )

        # 7. Evaluate New Trust Score
        new_score = trust_engine.evaluate_trust(
            previous_score=previous_score,
            components=components_dict,
            penalty=penalty,
            time_decay=time_decay,
            config=cfg,
        )
        score_delta = round(new_score - previous_score, 4)

        # 8. Update Profile Fields
        profile.sample_count += 1
        profile.confidence = trust_engine.calculate_confidence(sample_count=profile.sample_count, config=cfg)
        profile.current_score = new_score
        profile.task_success_score = task_success_score
        profile.reliability_score = reliability_score
        profile.consistency_score = consistency_score
        profile.latency_score = latency_score
        profile.security_score = security_score
        profile.resource_score = resource_score
        profile.last_updated_at = datetime.now(timezone.utc)

        # Sync to Agent model
        agent.trust_score = new_score

        # 9. Determine Event Type & Severity
        severity = "INFO"
        if observation.security_event:
            sec_upper = observation.security_event.upper()
            if "VIOLATION" in sec_upper or "BREACH" in sec_upper:
                event_type = TrustEventType.SECURITY_VIOLATION.value
                severity = "CRITICAL"
            else:
                event_type = TrustEventType.SECURITY_WARNING.value
                severity = "WARNING"
        elif observation.is_timeout:
            event_type = TrustEventType.TASK_TIMEOUT.value
            severity = "WARNING"
        elif not observation.task_success:
            event_type = TrustEventType.TASK_FAILURE.value
            severity = "WARNING"
        elif latency_score < 0.3:
            event_type = TrustEventType.HIGH_LATENCY.value
            severity = "WARNING"
        else:
            event_type = TrustEventType.TASK_SUCCESS.value
            severity = "INFO"

        # 10. Generate Explanations & Audit Event
        reasons = trust_engine.generate_explanation(
            previous_score=previous_score,
            new_score=new_score,
            components=components_dict,
            penalty=penalty,
            time_decay=time_decay,
            task_success=observation.task_success,
            is_timeout=observation.is_timeout,
            security_event=observation.security_event,
        )
        if observation.custom_reason:
            reasons.insert(0, observation.custom_reason)

        event = AgentTrustEvent(
            agent_id=agent_id,
            workflow_id=observation.workflow_id,
            workflow_step_id=observation.workflow_step_id,
            event_type=event_type,
            previous_score=round(previous_score, 4),
            new_score=round(new_score, 4),
            score_delta=score_delta,
            reason="; ".join(reasons),
            metrics={
                "performance_score": round(perf_score, 4),
                "penalty": round(penalty, 4),
                "time_decay": round(time_decay, 4),
                "latency_ms": observation.execution_latency_ms,
                "task_success": observation.task_success,
                "components": components_dict,
            },
            severity=severity,
        )
        db.add(event)

        db.commit()
        db.refresh(profile)
        db.refresh(event)

        logger.info(
            "Trust update committed: agent_id=%s event=%s delta=%.4f new_score=%.4f confidence=%.3f",
            agent_id,
            event_type,
            score_delta,
            new_score,
            profile.confidence,
        )

        return TrustUpdateResponse(
            profile=TrustService.profile_to_response(profile, cfg),
            event=AgentTrustEventResponse.model_validate(event),
            explanation=TrustExplanation(
                previous_score=round(previous_score, 4),
                new_score=round(new_score, 4),
                score_delta=score_delta,
                performance_score=round(perf_score, 4),
                penalty_applied=round(penalty, 4),
                time_decay_applied=round(time_decay, 4),
                reasons=reasons,
            ),
        )

    @staticmethod
    def recalculate_trust(
        db: Session,
        agent_id: str,
        config: Optional[TrustConfig] = None,
    ) -> TrustUpdateResponse:
        """Recalculate trust applying inactivity time-decay and refreshing confidence."""
        cfg = config or default_trust_config
        profile = TrustService.get_or_create_trust_profile(db=db, agent_id=agent_id, config=cfg)
        agent = db.query(Agent).filter(Agent.id == agent_id).first()

        previous_score = profile.current_score
        time_decay = trust_engine.calculate_time_decay(
            last_updated_at=profile.last_updated_at,
            config=cfg,
        )

        components_dict = {
            "task_success": profile.task_success_score,
            "reliability": profile.reliability_score,
            "consistency": profile.consistency_score,
            "latency": profile.latency_score,
            "security": profile.security_score,
            "resource_efficiency": profile.resource_score,
        }

        perf_score = trust_engine.calculate_performance_score(components=components_dict, config=cfg)
        new_score = trust_engine.evaluate_trust(
            previous_score=previous_score,
            components=components_dict,
            penalty=0.0,
            time_decay=time_decay,
            config=cfg,
        )
        score_delta = round(new_score - previous_score, 4)

        profile.current_score = new_score
        profile.last_updated_at = datetime.now(timezone.utc)
        if agent:
            agent.trust_score = new_score

        reasons = [f"Recalculation with time decay factor: -{time_decay:.4f}"]
        event = AgentTrustEvent(
            agent_id=agent_id,
            event_type=(
                TrustEventType.TRUST_DECAY.value if time_decay > 0.001 else TrustEventType.MANUAL_ADJUSTMENT.value
            ),
            previous_score=round(previous_score, 4),
            new_score=round(new_score, 4),
            score_delta=score_delta,
            reason="; ".join(reasons),
            metrics={"time_decay": round(time_decay, 4), "performance_score": round(perf_score, 4)},
            severity="INFO",
        )
        db.add(event)
        db.commit()
        db.refresh(profile)
        db.refresh(event)

        return TrustUpdateResponse(
            profile=TrustService.profile_to_response(profile, cfg),
            event=AgentTrustEventResponse.model_validate(event),
            explanation=TrustExplanation(
                previous_score=round(previous_score, 4),
                new_score=round(new_score, 4),
                score_delta=score_delta,
                performance_score=round(perf_score, 4),
                penalty_applied=0.0,
                time_decay_applied=round(time_decay, 4),
                reasons=reasons,
            ),
        )

    @staticmethod
    def get_trust_history(
        db: Session,
        agent_id: str,
        skip: int = 0,
        limit: int = 50,
    ) -> List[AgentTrustEventResponse]:
        """Retrieve paginated audit event history for an agent."""
        events = (
            db.query(AgentTrustEvent)
            .filter(AgentTrustEvent.agent_id == agent_id)
            .order_by(AgentTrustEvent.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
        return [AgentTrustEventResponse.model_validate(e) for e in events]


trust_service = TrustService()
