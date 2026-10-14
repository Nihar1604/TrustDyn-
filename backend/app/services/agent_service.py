"""Service layer handling Agent Registry business logic, discovery, lifecycle, and health."""

from datetime import datetime, timezone
from typing import List, Optional

from app.core.exceptions import AgentNotFoundException, ValidationException
from app.core.logging import logger
from app.core.utils import normalize_capability
from app.models.agent import Agent, AgentAvailability, AgentSecurityStatus, AgentStatus
from app.schemas.agent import AgentCreate, AgentUpdate
from sqlalchemy.orm import Session


class AgentService:
    """Service encapsulating Agent Registry operations, lifecycle states, and discovery."""

    @staticmethod
    def register_agent(db: Session, agent_in: AgentCreate) -> Agent:
        """Register a new AI agent in the platform registry."""
        db_agent = Agent(
            name=agent_in.name,
            description=agent_in.description,
            agent_type=agent_in.agent_type,
            capabilities=agent_in.capabilities,
            provider=agent_in.provider,
            model_name=agent_in.model_name,
            model_version=agent_in.model_version,
            status=AgentStatus.ACTIVE.value,
            availability=AgentAvailability.AVAILABLE.value,
            security_status=AgentSecurityStatus.NORMAL.value,
            trust_score=0.5,  # Default baseline trust score
            average_latency=0.0,
            success_rate=0.0,
            total_tasks=0,
            successful_tasks=0,
            failed_tasks=0,
        )
        db.add(db_agent)
        db.commit()
        db.refresh(db_agent)
        logger.info(
            "Agent registered successfully: id=%s name='%s' type='%s' provider='%s'",
            db_agent.id,
            db_agent.name,
            db_agent.agent_type,
            db_agent.provider,
        )
        return db_agent

    # Backward compatibility alias
    create_agent = register_agent

    @staticmethod
    def get_agent(db: Session, agent_id: str) -> Optional[Agent]:
        """Retrieve an agent by its unique identifier."""
        return db.query(Agent).filter(Agent.id == agent_id).first()

    @staticmethod
    def get_agent_or_404(db: Session, agent_id: str) -> Agent:
        """Retrieve an agent by ID or raise AgentNotFoundException."""
        agent = db.query(Agent).filter(Agent.id == agent_id).first()
        if not agent:
            raise AgentNotFoundException(agent_id=agent_id)
        return agent

    @staticmethod
    def list_agents(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        status: Optional[str] = None,
        agent_type: Optional[str] = None,
    ) -> List[Agent]:
        """List registered agents with optional status and type filtering."""
        query = db.query(Agent)
        if status:
            query = query.filter(Agent.status == status.upper())
        if agent_type:
            query = query.filter(Agent.agent_type == agent_type.lower())
        return query.offset(skip).limit(limit).all()

    # Backward compatibility alias
    get_agents = list_agents

    @staticmethod
    def update_agent(
        db: Session,
        agent_id: str,
        agent_update: AgentUpdate,
    ) -> Agent:
        """Update permissible metadata for an existing agent."""
        agent = AgentService.get_agent_or_404(db, agent_id)
        update_data = agent_update.model_dump(exclude_unset=True)

        for field, value in update_data.items():
            if hasattr(agent, field):
                if isinstance(value, (AgentStatus, AgentAvailability)):
                    setattr(agent, field, value.value)
                else:
                    setattr(agent, field, value)

        db.commit()
        db.refresh(agent)
        logger.info("Agent updated successfully: id=%s", agent.id)
        return agent

    @staticmethod
    def find_agents_by_capability(db: Session, capability: str) -> List[Agent]:
        """Find all registered agents possessing a given capability (normalized)."""
        target = normalize_capability(capability)
        agents = db.query(Agent).all()
        matched: List[Agent] = []

        for agent in agents:
            caps = agent.capabilities or []
            if isinstance(caps, list):
                norm_caps = [normalize_capability(str(c)) for c in caps]
                if target in norm_caps:
                    matched.append(agent)
            elif isinstance(caps, dict):
                norm_keys = [normalize_capability(str(k)) for k in caps.keys()]
                norm_vals = [normalize_capability(str(v)) for v in caps.values() if isinstance(v, str)]
                if target in norm_keys or target in norm_vals:
                    matched.append(agent)

        return matched

    @staticmethod
    def find_available_agents(db: Session) -> List[Agent]:
        """Find active, available agents suitable for task assignment."""
        return (
            db.query(Agent)
            .filter(
                Agent.status == AgentStatus.ACTIVE.value,
                Agent.availability == AgentAvailability.AVAILABLE.value,
                Agent.security_status.notin_(
                    [
                        AgentSecurityStatus.COMPROMISED.value,
                        AgentSecurityStatus.BLOCKED.value,
                    ]
                ),
            )
            .all()
        )

    @staticmethod
    def find_agents_by_status(db: Session, status: str) -> List[Agent]:
        """Find agents by lifecycle status."""
        return db.query(Agent).filter(Agent.status == status.upper()).all()

    @staticmethod
    def find_agents_by_security_status(db: Session, security_status: str) -> List[Agent]:
        """Find agents by security classification."""
        return db.query(Agent).filter(Agent.security_status == security_status.upper()).all()

    # Lifecycle Operations

    @staticmethod
    def activate_agent(db: Session, agent_id: str) -> Agent:
        """Transition agent to ACTIVE status, verifying security preconditions."""
        agent = AgentService.get_agent_or_404(db, agent_id)
        if agent.security_status in [
            AgentSecurityStatus.COMPROMISED.value,
            AgentSecurityStatus.BLOCKED.value,
        ]:
            raise ValidationException(
                message=f"Cannot activate agent in '{agent.security_status}' state without explicit restoration",
                details={
                    "agent_id": agent_id,
                    "security_status": agent.security_status,
                },
            )
        agent.status = AgentStatus.ACTIVE.value
        db.commit()
        db.refresh(agent)
        logger.info("Agent activated: id=%s", agent.id)
        return agent

    @staticmethod
    def deactivate_agent(db: Session, agent_id: str) -> Agent:
        """Transition agent to INACTIVE status."""
        agent = AgentService.get_agent_or_404(db, agent_id)
        agent.status = AgentStatus.INACTIVE.value
        agent.availability = AgentAvailability.UNAVAILABLE.value
        db.commit()
        db.refresh(agent)
        logger.info("Agent deactivated: id=%s", agent.id)
        return agent

    @staticmethod
    def suspend_agent(db: Session, agent_id: str) -> Agent:
        """Transition agent to SUSPENDED status and mark UNAVAILABLE."""
        agent = AgentService.get_agent_or_404(db, agent_id)
        agent.status = AgentStatus.SUSPENDED.value
        agent.availability = AgentAvailability.UNAVAILABLE.value
        db.commit()
        db.refresh(agent)
        logger.info("Agent suspended: id=%s", agent.id)
        return agent

    @staticmethod
    def mark_agent_failed(db: Session, agent_id: str) -> Agent:
        """Mark agent as FAILED and record task failure increment."""
        agent = AgentService.get_agent_or_404(db, agent_id)
        agent.status = AgentStatus.FAILED.value
        agent.availability = AgentAvailability.UNAVAILABLE.value
        agent.failed_tasks += 1
        agent.total_tasks += 1
        if agent.total_tasks > 0:
            agent.success_rate = agent.successful_tasks / agent.total_tasks
        db.commit()
        db.refresh(agent)
        logger.warning("Agent marked as FAILED: id=%s", agent.id)
        return agent

    @staticmethod
    def restore_agent(db: Session, agent_id: str) -> Agent:
        """Restore a failed, suspended, or blocked agent back to healthy ACTIVE state."""
        agent = AgentService.get_agent_or_404(db, agent_id)
        agent.status = AgentStatus.ACTIVE.value
        agent.availability = AgentAvailability.AVAILABLE.value
        if agent.security_status in [
            AgentSecurityStatus.COMPROMISED.value,
            AgentSecurityStatus.BLOCKED.value,
        ]:
            agent.security_status = AgentSecurityStatus.NORMAL.value
        db.commit()
        db.refresh(agent)
        logger.info("Agent restored: id=%s", agent.id)
        return agent

    # Health & Heartbeat

    @staticmethod
    def record_heartbeat(db: Session, agent_id: str) -> Agent:
        """Record live heartbeat timestamp and set availability if agent is healthy."""
        agent = AgentService.get_agent_or_404(db, agent_id)
        agent.last_heartbeat = datetime.now(timezone.utc)
        if agent.status == AgentStatus.ACTIVE.value and agent.security_status not in [
            AgentSecurityStatus.COMPROMISED.value,
            AgentSecurityStatus.BLOCKED.value,
        ]:
            agent.availability = AgentAvailability.AVAILABLE.value

        db.commit()
        db.refresh(agent)
        logger.debug("Heartbeat recorded for agent: id=%s", agent.id)
        return agent

    @staticmethod
    def get_agent_health(db: Session, agent_id: str) -> dict:
        """Evaluate agent health status based on lifecycle, security, and availability."""
        agent = AgentService.get_agent_or_404(db, agent_id)
        is_healthy = (
            agent.status == AgentStatus.ACTIVE.value
            and agent.availability == AgentAvailability.AVAILABLE.value
            and agent.security_status
            in [
                AgentSecurityStatus.TRUSTED.value,
                AgentSecurityStatus.NORMAL.value,
            ]
        )
        return {
            "agent_id": agent.id,
            "status": agent.status,
            "availability": agent.availability,
            "security_status": agent.security_status,
            "last_heartbeat": agent.last_heartbeat,
            "healthy": is_healthy,
        }


agent_service = AgentService()
