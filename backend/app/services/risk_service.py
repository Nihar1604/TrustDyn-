from typing import Optional

from app.core.exceptions import AgentNotFoundException
from app.core.logging import get_logger
from app.models.agent import Agent
from app.models.security import AgentRiskAssessment, SecurityEvent, SecuritySeverity
from app.models.trust import AgentTrustProfile
from app.orchestration.risk_engine import BaseRiskEngine, rule_based_risk_engine
from app.schemas.risk import (
    RiskAssessmentRequest,
    RiskAssessmentResponse,
    RiskFactorBreakdown,
    RiskHistoryResponse,
)
from sqlalchemy.orm import Session

logger = get_logger("risk_service")


class RiskService:
    """Service encapsulating risk evaluation, persistence, and historical retrieval."""

    def __init__(self, risk_engine: Optional[BaseRiskEngine] = None):
        self.risk_engine = risk_engine or rule_based_risk_engine

    def assess_agent_risk(
        self,
        db: Session,
        request: RiskAssessmentRequest,
        persist: bool = True,
    ) -> RiskAssessmentResponse:
        """Compute multi-factor risk assessment for an agent and optionally persist snapshot."""
        agent = db.query(Agent).filter(Agent.id == request.agent_id).first()
        if not agent:
            raise AgentNotFoundException(agent_id=request.agent_id)

        profile = db.query(AgentTrustProfile).filter(AgentTrustProfile.agent_id == request.agent_id).first()

        # Query recent security events for the agent
        recent_events = (
            db.query(SecurityEvent)
            .filter(SecurityEvent.agent_id == request.agent_id)
            .order_by(SecurityEvent.created_at.desc())
            .limit(10)
            .all()
        )

        has_warning = request.recent_security_warning or any(
            e.severity in [SecuritySeverity.MEDIUM.value, SecuritySeverity.HIGH.value] for e in recent_events
        )
        has_violation = request.recent_security_violation or any(
            e.severity == SecuritySeverity.CRITICAL.value for e in recent_events
        )

        result = self.risk_engine.evaluate_risk(
            agent=agent,
            profile=profile,
            task_type=request.task_type or "GENERAL",
            task_complexity=request.task_complexity or "LOW",
            workflow_id=request.workflow_id,
            workflow_step_id=request.workflow_step_id,
            observed_latency_ms=request.observed_latency_ms,
            observed_retry_count=request.observed_retry_count or 0,
            recent_security_warning=has_warning,
            recent_security_violation=has_violation,
            security_event_count=len(recent_events),
        )

        if persist:
            assessment_orm = AgentRiskAssessment(
                agent_id=request.agent_id,
                workflow_id=request.workflow_id,
                workflow_step_id=request.workflow_step_id,
                risk_score=result.risk_score,
                risk_level=result.risk_level.value,
                factors=result.factors.model_dump(),
                reasons=result.reasons,
            )
            db.add(assessment_orm)
            db.commit()
            db.refresh(assessment_orm)

        return result

    def get_agent_risk_profile(
        self,
        db: Session,
        agent_id: str,
        task_type: str = "GENERAL",
        task_complexity: str = "LOW",
    ) -> RiskAssessmentResponse:
        """Fetch the current on-demand risk assessment profile for an agent."""
        req = RiskAssessmentRequest(
            agent_id=agent_id,
            task_type=task_type,
            task_complexity=task_complexity,
        )
        return self.assess_agent_risk(db=db, request=req, persist=False)

    def get_agent_risk_history(
        self,
        db: Session,
        agent_id: str,
        limit: int = 50,
    ) -> RiskHistoryResponse:
        """Retrieve chronological history of persisted risk snapshots for an agent."""
        agent = db.query(Agent).filter(Agent.id == agent_id).first()
        if not agent:
            raise AgentNotFoundException(agent_id=agent_id)

        records = (
            db.query(AgentRiskAssessment)
            .filter(AgentRiskAssessment.agent_id == agent_id)
            .order_by(AgentRiskAssessment.created_at.desc())
            .limit(limit)
            .all()
        )

        assessments = [
            RiskAssessmentResponse(
                agent_id=r.agent_id,
                risk_score=r.risk_score,
                risk_level=r.risk_level,
                factors=RiskFactorBreakdown(**(r.factors or {})),
                reasons=r.reasons or [],
                workflow_id=r.workflow_id,
                workflow_step_id=r.workflow_step_id,
                created_at=r.created_at,
            )
            for r in records
        ]

        return RiskHistoryResponse(
            agent_id=agent_id,
            total_assessments=len(assessments),
            assessments=assessments,
        )


# Global singleton instance
risk_service = RiskService()
