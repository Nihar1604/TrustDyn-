"""Service layer for the Unified Intelligent Decision & Policy Engine and Closed-Loop Feedback."""

import dataclasses
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.core.exceptions import ResourceNotFoundException
from app.core.logging import logger
from app.models.adaptive import AgentPerformanceProfile
from app.models.agent import Agent
from app.models.decision import AgentDecisionRecord, DecisionState
from app.models.security import AgentRiskAssessment
from app.models.trust import AgentTrustProfile
from app.orchestration.decision_config import DecisionConfig, default_decision_config
from app.orchestration.decision_enforcer import DecisionEnforcer
from app.orchestration.decision_engine import UnifiedDecisionEngine
from app.orchestration.risk_engine import rule_based_risk_engine
from app.schemas.decision import (
    CandidateDecisionEvaluation,
    DecisionEffectivenessResponse,
    DecisionEvaluationRequest,
    DecisionEvaluationResponse,
)
from sqlalchemy import desc
from sqlalchemy.orm import Session


class DecisionService:
    """Service handling multi-signal agent decision making, policy evaluation, enforcement, and feedback."""

    @classmethod
    def evaluate_decision(
        cls,
        db: Session,
        request: DecisionEvaluationRequest,
        config: Optional[DecisionConfig] = None,
    ) -> DecisionEvaluationResponse:
        """Evaluate candidate agents against unified policy and persist an audit trace."""
        cfg = config or default_decision_config
        engine = UnifiedDecisionEngine(config=cfg)
        enforcer = DecisionEnforcer(config=cfg)

        # 1. Fetch Candidate Agents
        query = db.query(Agent)
        if request.candidate_agent_ids:
            query = query.filter(Agent.id.in_(request.candidate_agent_ids))
        agents = query.all()

        task_cat = (request.task_category or request.task_type or "GENERAL").upper()

        # Batch pre-fetch trust and performance profiles to eliminate N+1 DB query roundtrips
        agent_ids = [a.id for a in agents]
        trust_map: Dict[str, AgentTrustProfile] = {}
        perf_map: Dict[Tuple[str, str, str], AgentPerformanceProfile] = {}

        if agent_ids:
            try:
                trust_profs = db.query(AgentTrustProfile).filter(AgentTrustProfile.agent_id.in_(agent_ids)).all()
                trust_map = {p.agent_id: p for p in trust_profs}

                perf_profs = (
                    db.query(AgentPerformanceProfile)
                    .filter(
                        AgentPerformanceProfile.agent_id.in_(agent_ids),
                        AgentPerformanceProfile.capability == "OVERALL",
                    )
                    .all()
                )
                for p in perf_profs:
                    perf_map[(p.agent_id, p.task_category, p.capability)] = p
            except Exception:
                pass

        evaluated_candidates: List[CandidateDecisionEvaluation] = []

        for agent in agents:
            # Query Trust Profile (from pre-fetched map or fallback query)
            trust_prof = trust_map.get(agent.id)
            if not trust_prof:
                trust_prof = db.query(AgentTrustProfile).filter(AgentTrustProfile.agent_id == agent.id).first()

            # Query Risk Assessment (latest) or evaluate dynamically
            risk_assess = (
                db.query(AgentRiskAssessment)
                .filter(AgentRiskAssessment.agent_id == agent.id)
                .order_by(desc(AgentRiskAssessment.created_at))
                .first()
            )
            if not risk_assess:
                risk_assess = rule_based_risk_engine.evaluate_risk(
                    agent=agent,
                    profile=trust_prof,
                    task_type=request.task_type or "GENERAL",
                    task_complexity=request.task_complexity or "LOW",
                    workflow_id=request.workflow_id,
                    workflow_step_id=request.workflow_step_id,
                )

            # Query Adaptive Performance Profile (Domain specific, fallback to OVERALL)
            perf_prof = perf_map.get((agent.id, task_cat, "OVERALL")) or perf_map.get((agent.id, "OVERALL", "OVERALL"))
            if not perf_prof:
                perf_prof = (
                    db.query(AgentPerformanceProfile)
                    .filter(
                        AgentPerformanceProfile.agent_id == agent.id,
                        AgentPerformanceProfile.task_category == task_cat,
                        AgentPerformanceProfile.capability == "OVERALL",
                    )
                    .first()
                )
            if not perf_prof:
                perf_prof = (
                    db.query(AgentPerformanceProfile)
                    .filter(
                        AgentPerformanceProfile.agent_id == agent.id,
                        AgentPerformanceProfile.task_category == "OVERALL",
                        AgentPerformanceProfile.capability == "OVERALL",
                    )
                    .first()
                )

            # Evaluate Candidate against Policy
            candidate_eval = engine.evaluate_candidate(
                agent=agent,
                trust_profile=trust_prof,
                risk_assessment=risk_assess,
                performance_profile=perf_prof,
                request=request,
                config=cfg,
            )

            # Advisory ML inference (strictly non-authoritative; zero override of hard security rules)
            try:
                from app.ml.prediction_service import default_prediction_service

                if candidate_eval.eligible:
                    task_ctx = {
                        "complexity": request.task_complexity or "LOW",
                        "task_type": task_cat,
                        "trust_score": trust_prof.trust_score if trust_prof else 0.5,
                    }
                    pred_res = default_prediction_service.predict_failure(
                        agent_id=agent.id,
                        task_context=task_ctx,
                        db=db,
                    )
                    if pred_res.status == "SUCCESS" and pred_res.prediction is not None:
                        fail_p = float(pred_res.prediction)
                        candidate_eval.ml_advisory = {
                            "model": pred_res.model_name,
                            "version": pred_res.model_version,
                            "predicted_failure_probability": fail_p,
                            "confidence": pred_res.confidence,
                        }
                        if fail_p >= 0.70:
                            candidate_eval.warnings.append(
                                f"Advisory: Machine Learning predicted elevated failure risk ({fail_p:.1%})"
                            )
            except Exception:
                pass

            evaluated_candidates.append(candidate_eval)

        # 2. Synthesize Decision & Determine Enforced Action
        response = engine.evaluate_orchestration_decision(
            evaluated_candidates=evaluated_candidates,
            request=request,
            config=cfg,
        )
        enforcement_result = enforcer.enforce(decision_response=response, config=cfg)

        # 3. Persist Decision Trace Audit Record
        if request.persist_trace:
            try:
                record = AgentDecisionRecord(
                    task_id=request.task_id,
                    workflow_id=request.workflow_id,
                    workflow_step_id=request.workflow_step_id,
                    selected_agent_id=response.selected_agent_id,
                    decision=response.decision,
                    policy_status=response.policy_status,
                    decision_score=response.decision_score,
                    confidence=response.confidence,
                    enforced_action=enforcement_result.action,
                    candidate_count=response.candidate_count,
                    eligible_count=response.eligible_count,
                    candidate_snapshot=[c.model_dump() for c in evaluated_candidates],
                    rejected_snapshot=[c.model_dump() for c in response.rejected_candidates],
                    alternatives_snapshot=[c.model_dump() for c in response.alternatives],
                    reason_codes=response.reason_codes,
                    component_scores=response.component_scores.model_dump() if response.component_scores else {},
                    policy_snapshot=dataclasses.asdict(cfg) if dataclasses.is_dataclass(cfg) else {},
                    warnings=response.warnings,
                    explanation="; ".join(response.reasons),
                )
                db.add(record)
                db.commit()
                db.refresh(record)
                response.decision_record_id = record.id
            except Exception as exc:
                db.rollback()
                logger.warning("Failed to persist AgentDecisionRecord: %s", str(exc))

        return response

    @classmethod
    def evaluate_replacement(
        cls,
        db: Session,
        failed_agent_id: str,
        request: DecisionEvaluationRequest,
        config: Optional[DecisionConfig] = None,
    ) -> DecisionEvaluationResponse:
        """Evaluate alternative candidate agents excluding a failed or degraded agent for replacement."""
        excluded = list(request.excluded_agent_ids)
        if failed_agent_id not in excluded:
            excluded.append(failed_agent_id)

        replacement_request = request.model_copy(update={"excluded_agent_ids": excluded})
        decision = cls.evaluate_decision(db=db, request=replacement_request, config=config)

        if decision.selected_agent_id:
            decision.reasons.insert(0, f"Dynamic replacement selected following exclusion of agent '{failed_agent_id}'")
        return decision

    @classmethod
    def record_feedback(
        cls,
        db: Session,
        decision_id: str,
        outcome: str,
        duration_ms: Optional[float] = None,
        error_message: Optional[str] = None,
        was_replacement: bool = False,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> AgentDecisionRecord:
        """Ingest execution outcome feedback into the historical decision audit record."""
        record = db.query(AgentDecisionRecord).filter(AgentDecisionRecord.id == decision_id).first()
        if not record:
            raise ResourceNotFoundException(f"Decision record with ID '{decision_id}' was not found.")

        meta = dict(record.feedback_metadata or {})
        if metadata:
            meta.update(metadata)
        if error_message:
            meta["error_message"] = error_message
        meta["was_replacement"] = was_replacement

        record.execution_outcome = outcome
        record.actual_duration_ms = duration_ms
        record.feedback_recorded = True
        record.feedback_recorded_at = datetime.now(timezone.utc)
        record.feedback_metadata = meta

        db.commit()
        db.refresh(record)
        return record

    @classmethod
    def get_decision_effectiveness(
        cls,
        db: Session,
        time_window_hours: Optional[float] = None,
    ) -> DecisionEffectivenessResponse:
        """Compute aggregate decision effectiveness and predictive accuracy metrics."""
        query = db.query(AgentDecisionRecord)
        if time_window_hours is not None and time_window_hours > 0:
            since = datetime.now(timezone.utc) - timedelta(hours=time_window_hours)
            query = query.filter(AgentDecisionRecord.created_at >= since)

        records = query.all()
        total_decisions = len(records)

        approved_count = 0
        approved_with_warning_count = 0
        deferred_count = 0
        rejected_count = 0
        replacement_count = 0

        feedback_count = 0
        successful_outcomes = 0
        failed_outcomes = 0
        timeout_outcomes = 0
        security_violation_outcomes = 0

        total_score = 0.0
        total_confidence = 0.0

        for r in records:
            total_score += r.decision_score or 0.0
            total_confidence += r.confidence or 0.0

            if r.decision == DecisionState.APPROVE.value:
                approved_count += 1
            elif r.decision == DecisionState.APPROVE_WITH_WARNING.value:
                approved_with_warning_count += 1
            elif r.decision == DecisionState.DEFER.value:
                deferred_count += 1
            elif r.decision == DecisionState.REJECT.value:
                rejected_count += 1
            elif r.decision == DecisionState.REQUIRE_REPLACEMENT.value:
                replacement_count += 1

            if r.feedback_recorded and r.execution_outcome:
                feedback_count += 1
                out = r.execution_outcome.upper()
                if out == "SUCCESS":
                    successful_outcomes += 1
                elif out == "FAILURE" or out == "FAILED":
                    failed_outcomes += 1
                elif out == "TIMEOUT":
                    timeout_outcomes += 1
                elif out == "SECURITY_VIOLATION":
                    security_violation_outcomes += 1

        total_executed_approved = successful_outcomes + failed_outcomes + timeout_outcomes + security_violation_outcomes
        if total_executed_approved > 0:
            success_rate = round(successful_outcomes / total_executed_approved, 4)
        else:
            success_rate = 0.0

        avg_score = round(total_score / total_decisions, 4) if total_decisions > 0 else 0.0
        avg_conf = round(total_confidence / total_decisions, 4) if total_decisions > 0 else 0.0

        return DecisionEffectivenessResponse(
            total_decisions=total_decisions,
            approved_count=approved_count,
            approved_with_warning_count=approved_with_warning_count,
            deferred_count=deferred_count,
            rejected_count=rejected_count,
            replacement_count=replacement_count,
            total_feedback_recorded=feedback_count,
            successful_outcomes=successful_outcomes,
            failed_outcomes=failed_outcomes,
            timeout_outcomes=timeout_outcomes,
            security_violation_outcomes=security_violation_outcomes,
            decision_success_rate=success_rate,
            average_decision_score=avg_score,
            average_confidence=avg_conf,
        )

    @classmethod
    def reevaluate_decision(
        cls,
        db: Session,
        record_id: str,
        config: Optional[DecisionConfig] = None,
    ) -> DecisionEvaluationResponse:
        """Re-evaluate an existing decision record using current live trust, risk, and adaptive profiles."""
        record = cls.get_decision_record_by_id(db=db, record_id=record_id)
        req = DecisionEvaluationRequest(
            task_id=record.task_id,
            workflow_id=record.workflow_id,
            workflow_step_id=record.workflow_step_id,
            persist_trace=True,
        )
        return cls.evaluate_decision(db=db, request=req, config=config)

    @classmethod
    def get_decision_records(
        cls,
        db: Session,
        task_id: Optional[str] = None,
        workflow_id: Optional[str] = None,
        workflow_step_id: Optional[str] = None,
        selected_agent_id: Optional[str] = None,
        decision: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[AgentDecisionRecord]:
        """Retrieve historical decision records with flexible query filters."""
        query = db.query(AgentDecisionRecord)
        if task_id:
            query = query.filter(AgentDecisionRecord.task_id == task_id)
        if workflow_id:
            query = query.filter(AgentDecisionRecord.workflow_id == workflow_id)
        if workflow_step_id:
            query = query.filter(AgentDecisionRecord.workflow_step_id == workflow_step_id)
        if selected_agent_id:
            query = query.filter(AgentDecisionRecord.selected_agent_id == selected_agent_id)
        if decision:
            query = query.filter(AgentDecisionRecord.decision == decision)

        return query.order_by(desc(AgentDecisionRecord.created_at)).offset(offset).limit(limit).all()

    @classmethod
    def get_decision_record_by_id(cls, db: Session, record_id: str) -> AgentDecisionRecord:
        """Retrieve a specific decision audit record by UUID."""
        record = db.query(AgentDecisionRecord).filter(AgentDecisionRecord.id == record_id).first()
        if not record:
            raise ResourceNotFoundException(f"Decision record with ID '{record_id}' was not found.")
        return record
