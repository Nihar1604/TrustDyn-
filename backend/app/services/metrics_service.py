"""Service layer computing high-level system observability, resilience, and agent performance metrics."""

from datetime import datetime
from typing import List, Optional

from app.core.exceptions import AgentNotFoundException
from app.models.agent import Agent
from app.models.recovery import RecoveryEvent
from app.models.security import AgentRiskAssessment
from app.models.telemetry import ExecutionTelemetry
from app.models.trust import AgentTrustProfile
from app.schemas.telemetry import AgentMetricsResponse, SystemMetricsResponse
from sqlalchemy import case, desc, func
from sqlalchemy.orm import Session


class MetricsService:
    """Service providing aggregated observability analytics and performance insights."""

    @staticmethod
    def get_system_metrics(
        db: Session,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
    ) -> SystemMetricsResponse:
        """Calculate system-wide execution, resilience, latency, and security metrics within an optional time window."""
        t_query = db.query(ExecutionTelemetry)
        r_query = db.query(RecoveryEvent)

        if start_time:
            t_query = t_query.filter(ExecutionTelemetry.started_at >= start_time)
            r_query = r_query.filter(RecoveryEvent.started_at >= start_time)
        if end_time:
            t_query = t_query.filter(ExecutionTelemetry.started_at <= end_time)
            r_query = r_query.filter(RecoveryEvent.started_at <= end_time)

        # Aggregate Execution Telemetry Metrics using SQL expressions
        telemetry_aggs = t_query.with_entities(
            func.count(ExecutionTelemetry.id).label("total_executions"),
            func.coalesce(
                func.sum(
                    case(
                        (ExecutionTelemetry.outcome == "SUCCESS", 1),
                        (ExecutionTelemetry.status == "SUCCESS", 1),
                        else_=0,
                    )
                ),
                0,
            ).label("successful_executions"),
            func.coalesce(
                func.sum(
                    case(
                        (
                            ExecutionTelemetry.outcome.in_(["FAILURE", "FAILED", "SECURITY_VIOLATION", "TIMEOUT"]),
                            1,
                        ),
                        (
                            ExecutionTelemetry.status.in_(["FAILED", "TIMEOUT", "SECURITY_VIOLATION"]),
                            1,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("failed_executions"),
            func.coalesce(func.avg(ExecutionTelemetry.duration_ms), 0.0).label("avg_duration"),
            func.coalesce(
                func.sum(case((ExecutionTelemetry.was_retry == True, 1), else_=0)),  # noqa: E712
                0,
            ).label("retry_count"),
            func.coalesce(
                func.sum(case((ExecutionTelemetry.was_replacement == True, 1), else_=0)),  # noqa: E712
                0,
            ).label("replacement_count"),
            func.coalesce(
                func.sum(
                    case(
                        (ExecutionTelemetry.security_violation_detected == True, 1),  # noqa: E712
                        (ExecutionTelemetry.outcome == "SECURITY_VIOLATION", 1),
                        (ExecutionTelemetry.status == "SECURITY_VIOLATION", 1),
                        else_=0,
                    )
                ),
                0,
            ).label("security_violation_count"),
        ).first()

        total = int(telemetry_aggs.total_executions or 0)
        success_cnt = int(telemetry_aggs.successful_executions or 0)
        failed_cnt = int(telemetry_aggs.failed_executions or 0)
        avg_latency = float(telemetry_aggs.avg_duration or 0.0)
        retry_cnt = int(telemetry_aggs.retry_count or 0)
        replacement_cnt = int(telemetry_aggs.replacement_count or 0)
        sec_viol_cnt = int(telemetry_aggs.security_violation_count or 0)

        success_rate = round(success_cnt / total, 4) if total > 0 else 0.0
        failure_rate = round(failed_cnt / total, 4) if total > 0 else 0.0
        retry_rate = round(retry_cnt / total, 4) if total > 0 else 0.0
        replacement_rate = round(replacement_cnt / total, 4) if total > 0 else 0.0
        sec_viol_rate = round(sec_viol_cnt / total, 4) if total > 0 else 0.0

        # Aggregate Recovery Event Metrics
        rec_aggs = r_query.with_entities(
            func.count(RecoveryEvent.id).label("total_recoveries"),
            func.coalesce(
                func.sum(case((RecoveryEvent.status == "SUCCESS", 1), else_=0)),
                0,
            ).label("successful_recoveries"),
        ).first()

        rec_attempts = int(rec_aggs.total_recoveries or 0)
        rec_success_cnt = int(rec_aggs.successful_recoveries or 0)
        rec_success_rate = round(rec_success_cnt / rec_attempts, 4) if rec_attempts > 0 else 0.0

        return SystemMetricsResponse(
            total_executions=total,
            successful_executions=success_cnt,
            failed_executions=failed_cnt,
            success_rate=success_rate,
            failure_rate=failure_rate,
            average_latency_ms=round(avg_latency, 2),
            retry_count=retry_cnt,
            retry_rate=retry_rate,
            replacement_count=replacement_cnt,
            replacement_rate=replacement_rate,
            security_violation_count=sec_viol_cnt,
            security_violation_rate=sec_viol_rate,
            recovery_attempts=rec_attempts,
            successful_recoveries=rec_success_cnt,
            recovery_success_rate=rec_success_rate,
            time_window_start=start_time,
            time_window_end=end_time,
        )

    @staticmethod
    def get_agent_metrics(
        db: Session,
        agent_id: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
    ) -> AgentMetricsResponse:
        """Calculate granular empirical execution, reliability, and security metrics for an individual agent."""
        agent = db.query(Agent).filter(Agent.id == agent_id).first()
        if not agent:
            raise AgentNotFoundException(agent_id=agent_id)

        t_query = db.query(ExecutionTelemetry).filter(ExecutionTelemetry.agent_id == agent_id)
        if start_time:
            t_query = t_query.filter(ExecutionTelemetry.started_at >= start_time)
        if end_time:
            t_query = t_query.filter(ExecutionTelemetry.started_at <= end_time)

        aggs = t_query.with_entities(
            func.count(ExecutionTelemetry.id).label("exec_count"),
            func.coalesce(
                func.sum(
                    case(
                        (ExecutionTelemetry.outcome == "SUCCESS", 1),
                        (ExecutionTelemetry.status == "SUCCESS", 1),
                        else_=0,
                    )
                ),
                0,
            ).label("success_count"),
            func.coalesce(
                func.sum(
                    case(
                        (
                            ExecutionTelemetry.outcome.in_(["FAILURE", "FAILED", "SECURITY_VIOLATION", "TIMEOUT"]),
                            1,
                        ),
                        (
                            ExecutionTelemetry.status.in_(["FAILED", "TIMEOUT", "SECURITY_VIOLATION"]),
                            1,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("failure_count"),
            func.coalesce(func.avg(ExecutionTelemetry.duration_ms), 0.0).label("avg_latency"),
            func.coalesce(
                func.sum(case((ExecutionTelemetry.was_retry == True, 1), else_=0)),  # noqa: E712
                0,
            ).label("retry_count"),
            func.coalesce(
                func.sum(case((ExecutionTelemetry.was_replacement == True, 1), else_=0)),  # noqa: E712
                0,
            ).label("replacement_count"),
            func.coalesce(
                func.sum(
                    case(
                        (ExecutionTelemetry.security_violation_detected == True, 1),  # noqa: E712
                        (ExecutionTelemetry.outcome == "SECURITY_VIOLATION", 1),
                        (ExecutionTelemetry.status == "SECURITY_VIOLATION", 1),
                        else_=0,
                    )
                ),
                0,
            ).label("security_violation_count"),
        ).first()

        exec_cnt = int(aggs.exec_count or 0)
        succ_cnt = int(aggs.success_count or 0)
        fail_cnt = int(aggs.failure_count or 0)
        avg_lat = float(aggs.avg_latency or 0.0)
        ret_cnt = int(aggs.retry_count or 0)
        rep_cnt = int(aggs.replacement_count or 0)
        sec_cnt = int(aggs.security_violation_count or 0)
        succ_rate = round(succ_cnt / exec_cnt, 4) if exec_cnt > 0 else 0.0

        # Query current trust score
        trust_profile = db.query(AgentTrustProfile).filter(AgentTrustProfile.agent_id == agent_id).first()
        current_trust = trust_profile.current_score if trust_profile else agent.trust_score

        # Query latest risk assessment
        latest_risk = (
            db.query(AgentRiskAssessment)
            .filter(AgentRiskAssessment.agent_id == agent_id)
            .order_by(desc(AgentRiskAssessment.created_at))
            .first()
        )
        current_risk = (
            latest_risk.risk_score if latest_risk else (1.0 - current_trust if current_trust is not None else 0.0)
        )

        return AgentMetricsResponse(
            agent_id=agent.id,
            agent_name=agent.name,
            agent_type=agent.agent_type,
            execution_count=exec_cnt,
            success_count=succ_cnt,
            failure_count=fail_cnt,
            success_rate=succ_rate,
            average_latency_ms=round(avg_lat, 2),
            retry_count=ret_cnt,
            replacement_count=rep_cnt,
            security_violation_count=sec_cnt,
            current_trust_score=round(current_trust, 4) if current_trust is not None else None,
            current_risk_score=round(current_risk, 4) if current_risk is not None else None,
            time_window_start=start_time,
            time_window_end=end_time,
        )

    @staticmethod
    def get_all_agents_metrics(
        db: Session,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
    ) -> List[AgentMetricsResponse]:
        """Calculate execution and performance metrics for all registered agents."""
        agents = db.query(Agent).all()
        return [
            MetricsService.get_agent_metrics(db=db, agent_id=agent.id, start_time=start_time, end_time=end_time)
            for agent in agents
        ]
