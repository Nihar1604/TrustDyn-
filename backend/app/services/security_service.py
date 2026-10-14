from typing import List, Optional

from app.core.exceptions import AgentNotFoundException
from app.core.logging import get_logger
from app.models.agent import Agent, AgentSecurityStatus
from app.models.security import SecurityEvent, SecuritySeverity
from app.orchestration.security_monitor import (
    BaseSecurityMonitor,
    runtime_security_monitor,
)
from app.schemas.security import (
    SecurityCheckRequest,
    SecurityCheckResponse,
    SecurityEventCreate,
)
from sqlalchemy.orm import Session

logger = get_logger("security_service")


class SecurityService:
    """Service encapsulating security inspection, policy enforcement, and audit logging."""

    def __init__(self, security_monitor: Optional[BaseSecurityMonitor] = None):
        self.security_monitor = security_monitor or runtime_security_monitor

    def inspect_and_enforce(
        self,
        db: Session,
        request: SecurityCheckRequest,
        persist_threats: bool = True,
    ) -> SecurityCheckResponse:
        """Inspect a candidate request or execution payload and log security events if threats found."""
        agent = db.query(Agent).filter(Agent.id == request.agent_id).first()
        if not agent:
            raise AgentNotFoundException(agent_id=request.agent_id)

        result = self.security_monitor.inspect_request(request=request, agent=agent)

        if persist_threats and result.threats:
            for threat in result.threats:
                event_orm = SecurityEvent(
                    agent_id=request.agent_id,
                    workflow_id=request.workflow_id,
                    workflow_step_id=request.workflow_step_id,
                    attempt_id=request.attempt_id,
                    event_type=threat.threat_type.value,
                    severity=threat.severity.value,
                    risk_score=result.risk_contribution,
                    description=threat.description,
                    evidence=threat.evidence,
                    action_taken=result.action_taken.value,
                )
                db.add(event_orm)

            # If critical threat detected, update agent security status to SUSPICIOUS or BLOCKED
            if result.highest_severity == SecuritySeverity.CRITICAL:
                agent.security_status = AgentSecurityStatus.SUSPICIOUS.value
                logger.warning(
                    f"Agent '{agent.name}' (ID: {agent.id}) flagged as SUSPICIOUS due to CRITICAL security threat."
                )

            db.commit()

        return result

    def record_security_event(
        self,
        db: Session,
        event_in: SecurityEventCreate,
    ) -> SecurityEvent:
        """Record an explicit security event into the audit trail."""
        agent = db.query(Agent).filter(Agent.id == event_in.agent_id).first()
        if not agent:
            raise AgentNotFoundException(agent_id=event_in.agent_id)

        event_orm = SecurityEvent(
            agent_id=event_in.agent_id,
            workflow_id=event_in.workflow_id,
            workflow_step_id=event_in.workflow_step_id,
            attempt_id=event_in.attempt_id,
            event_type=event_in.event_type.value if hasattr(event_in.event_type, "value") else str(event_in.event_type),
            severity=event_in.severity.value if hasattr(event_in.severity, "value") else str(event_in.severity),
            risk_score=event_in.risk_score,
            description=event_in.description,
            evidence=event_in.evidence,
            action_taken=(
                event_in.action_taken.value if hasattr(event_in.action_taken, "value") else str(event_in.action_taken)
            ),
        )
        db.add(event_orm)
        db.commit()
        db.refresh(event_orm)
        return event_orm

    def list_security_events(
        self,
        db: Session,
        agent_id: Optional[str] = None,
        workflow_id: Optional[str] = None,
        severity: Optional[str] = None,
        limit: int = 100,
    ) -> List[SecurityEvent]:
        """Query security events with optional filtering by agent, workflow, or severity."""
        query = db.query(SecurityEvent)
        if agent_id:
            query = query.filter(SecurityEvent.agent_id == agent_id)
        if workflow_id:
            query = query.filter(SecurityEvent.workflow_id == workflow_id)
        if severity:
            query = query.filter(SecurityEvent.severity == severity.upper())

        return query.order_by(SecurityEvent.created_at.desc()).limit(limit).all()


# Global singleton instance
security_service = SecurityService()
