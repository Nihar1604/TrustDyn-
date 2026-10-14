"""Consensus Service managing multi-agent verification sessions, DB persistence, and trust adjustments."""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.agents.factory import AgentFactory
from app.models.agent import Agent
from app.models.consensus import (
    ConsensusProtocol,
    ConsensusSession,
    ConsensusVote,
)
from app.models.observability import TraceEventSeverity, TraceEventType
from app.models.trust import AgentTrustEvent, AgentTrustProfile, TrustEventType
from app.orchestration.consensus_engine import ConsensusEngine
from app.schemas.consensus import (
    ConsensusEvaluationRequest,
    ConsensusEvaluationResponse,
    ConsensusVotePayload,
)
from app.services.observability_service import ObservabilityService
from sqlalchemy.orm import Session

logger = logging.getLogger("trust_orchestrator.consensus_service")


class ConsensusService:
    """Service layer managing multi-agent consensus verification sessions and closed-loop trust updates."""

    @staticmethod
    def evaluate_consensus(
        db: Session,
        request: ConsensusEvaluationRequest,
    ) -> ConsensusEvaluationResponse:
        """Evaluate consensus across candidate votes, persist records, and adjust participant trust."""
        # 1. Fetch effective trust scores for all voting agents
        agent_ids = [v.agent_id for v in request.candidate_votes]
        agents = db.query(Agent).filter(Agent.id.in_(agent_ids)).all()
        agent_map = {a.id: a for a in agents}

        profiles = db.query(AgentTrustProfile).filter(AgentTrustProfile.agent_id.in_(agent_ids)).all()
        profile_map = {p.agent_id: p for p in profiles}

        trust_scores: Dict[str, float] = {}
        for aid in agent_ids:
            if aid in profile_map and profile_map[aid].current_score is not None:
                trust_scores[aid] = float(profile_map[aid].current_score)
            elif aid in agent_map and agent_map[aid].trust_score is not None:
                trust_scores[aid] = float(agent_map[aid].trust_score)
            else:
                trust_scores[aid] = 0.50

        # 2. Run mathematical consensus algorithm
        eval_result = ConsensusEngine.evaluate_consensus(
            candidate_votes=request.candidate_votes,
            agent_trust_scores=trust_scores,
            protocol=request.protocol,
            threshold=request.threshold,
            byzantine_deviation_threshold=request.byzantine_deviation_threshold,
        )

        # 3. Create and persist ConsensusSession record
        session = ConsensusSession(
            workflow_id=request.workflow_id,
            workflow_step_id=request.workflow_step_id,
            trace_id=request.trace_id,
            protocol=request.protocol.value,
            status=eval_result["status"],
            consensus_reached=eval_result["consensus_reached"],
            consensus_score=eval_result["consensus_score"],
            threshold=eval_result["threshold"],
            total_participants=len(request.candidate_votes),
            winning_verdict=eval_result["winning_verdict"],
            synthesized_output=eval_result["synthesized_output"],
            agreement_matrix=eval_result["agreement_matrix"],
            byzantine_agent_ids=eval_result["byzantine_agent_ids"],
            completed_at=datetime.now(timezone.utc),
        )
        db.add(session)
        db.commit()
        db.refresh(session)

        # 4. Create ConsensusVote records and apply closed-loop trust adjustments
        for v_meta in eval_result["vote_assessments"]:
            aid = v_meta["agent_id"]
            vote_entity = ConsensusVote(
                session_id=session.id,
                agent_id=aid,
                verdict=v_meta["verdict"],
                confidence=v_meta["confidence"],
                trust_weight=v_meta["trust_weight"],
                similarity_to_consensus=v_meta["similarity_to_consensus"],
                is_byzantine=v_meta["is_byzantine"],
                output_payload=v_meta["output_payload"],
            )
            db.add(vote_entity)
            db.commit()
            db.refresh(vote_entity)

            # Apply trust adjustments
            delta_t = v_meta.get("trust_delta", 0.0)
            if delta_t != 0.0:
                profile = profile_map.get(aid)
                old_score = float(profile.current_score) if profile and profile.current_score is not None else 0.50
                new_score = round(max(0.01, min(1.0, old_score + delta_t)), 4)

                if profile:
                    profile.current_score = new_score
                    profile.sample_count = (profile.sample_count or 0) + 1
                    profile.last_updated_at = datetime.now(timezone.utc)
                    db.add(profile)

                if aid in agent_map:
                    agent_map[aid].trust_score = new_score
                    db.add(agent_map[aid])

                event_type = (
                    TrustEventType.SECURITY_WARNING.value
                    if v_meta["is_byzantine"]
                    else (
                        TrustEventType.TASK_SUCCESS.value if delta_t > 0 else TrustEventType.INCONSISTENT_RESULT.value
                    )
                )
                dissent_type = (
                    "Byzantine dissenter penalty"
                    if v_meta["is_byzantine"]
                    else ("Agreement reward" if delta_t > 0 else "Minority dissent deduction")
                )
                trust_event = AgentTrustEvent(
                    agent_id=aid,
                    event_type=event_type,
                    previous_score=old_score,
                    new_score=new_score,
                    score_delta=delta_t,
                    reason=f"Consensus adjustment ({request.protocol.value}): {dissent_type}",
                    metrics={"session_id": session.id, "verdict": v_meta["verdict"]},
                )
                db.add(trust_event)
                db.commit()

        # 5. Record trace event if trace_id is present
        if request.trace_id:
            try:
                reached_str = "REACHED" if eval_result["consensus_reached"] else "FAILED"
                event_msg = (
                    f"Consensus {request.protocol.value}: {reached_str} "
                    f"(score={eval_result['consensus_score']:.2f}, "
                    f"byzantine={len(eval_result['byzantine_agent_ids'])})"
                )
                ObservabilityService.record_event(
                    db=db,
                    trace_id=request.trace_id,
                    event_type=TraceEventType.DECISION_MADE.value,
                    severity=(
                        TraceEventSeverity.WARNING.value
                        if eval_result["byzantine_agent_ids"]
                        else TraceEventSeverity.INFO.value
                    ),
                    message=event_msg,
                    workflow_id=request.workflow_id,
                    workflow_step_id=request.workflow_step_id,
                    metadata={"consensus_session_id": session.id, "score": eval_result["consensus_score"]},
                )
            except Exception as obs_exc:
                logger.warning(f"Failed to record consensus event in observability trace: {obs_exc}")

        return ConsensusEvaluationResponse(
            session_id=session.id,
            protocol=session.protocol,
            status=session.status,
            consensus_reached=session.consensus_reached,
            consensus_score=session.consensus_score,
            winning_verdict=session.winning_verdict,
            synthesized_output=session.synthesized_output,
            total_participants=session.total_participants,
            byzantine_dissenters=eval_result["byzantine_agent_ids"],
            agreement_matrix=eval_result["agreement_matrix"],
            trust_adjustments=eval_result["trust_adjustments"],
            summary=eval_result["summary"],
        )

    @staticmethod
    def get_session(db: Session, session_id: str) -> Optional[ConsensusSession]:
        """Fetch consensus session by UUID."""
        return db.query(ConsensusSession).filter(ConsensusSession.id == session_id).first()

    @staticmethod
    def list_sessions(db: Session, limit: int = 50, offset: int = 0) -> List[ConsensusSession]:
        """List historical consensus sessions with pagination."""
        return db.query(ConsensusSession).order_by(ConsensusSession.started_at.desc()).offset(offset).limit(limit).all()

    @staticmethod
    def get_session_votes(db: Session, session_id: str) -> List[ConsensusVote]:
        """Retrieve all individual votes recorded for a consensus session."""
        return (
            db.query(ConsensusVote)
            .filter(ConsensusVote.session_id == session_id)
            .order_by(ConsensusVote.vote_timestamp.asc())
            .all()
        )

    @staticmethod
    def execute_committee_consensus(
        db: Session,
        committee_agents: List[Agent],
        task_payload: Dict[str, Any],
        context_payload: Dict[str, Any],
        protocol: ConsensusProtocol = ConsensusProtocol.TRUST_WEIGHTED,
        threshold: float = 0.60,
        workflow_id: Optional[str] = None,
        workflow_step_id: Optional[str] = None,
        trace_id: Optional[str] = None,
    ) -> ConsensusEvaluationResponse:
        """Concurrently execute committee members on task, collect outputs, and evaluate consensus."""
        candidate_votes: List[ConsensusVotePayload] = []

        for agent in committee_agents:
            try:
                agent_type_key = (agent.agent_type or "research").lower()
                agent_instance = AgentFactory.create_agent_instance(
                    agent_type=agent_type_key,
                    agent_id=agent.id,
                    name=agent.name,
                    capabilities=agent.capabilities,
                    provider=agent.provider or "mock",
                    model_name=agent.model_name or "mock-model",
                )
                exec_res = asyncio.run(
                    agent_instance.execute(
                        task=task_payload,
                        context=context_payload,
                    )
                )

                verdict = "VALID"
                confidence = 0.90
                if isinstance(exec_res, dict):
                    if exec_res.get("status") in ["failed", "error"]:
                        verdict = "INVALID"
                        confidence = 0.40
                    elif "result" in exec_res and isinstance(exec_res["result"], dict):
                        verdict = "VALID" if exec_res["result"].get("verified", True) else "INVALID"
                        confidence = float(exec_res["result"].get("confidence_score", 0.90))

                candidate_votes.append(
                    ConsensusVotePayload(
                        agent_id=agent.id,
                        verdict=verdict,
                        confidence=confidence,
                        output_payload=exec_res if isinstance(exec_res, dict) else {"output": exec_res},
                    )
                )
            except Exception as exc:
                logger.warning(f"Agent '{agent.id}' failed during committee execution: {exc}")
                candidate_votes.append(
                    ConsensusVotePayload(
                        agent_id=agent.id,
                        verdict="EXECUTION_FAILURE",
                        confidence=0.10,
                        output_payload={"error": str(exc)},
                    )
                )

        req = ConsensusEvaluationRequest(
            workflow_id=workflow_id,
            workflow_step_id=workflow_step_id,
            trace_id=trace_id,
            protocol=protocol,
            threshold=threshold,
            candidate_votes=candidate_votes,
        )
        return ConsensusService.evaluate_consensus(db=db, request=req)
