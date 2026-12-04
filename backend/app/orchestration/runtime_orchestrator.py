"""Concrete Runtime Orchestrator integrating dynamic agent selection, security monitoring,
execution, real-time trust telemetry, and resilient failure recovery."""

import asyncio
import concurrent.futures
import time
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.agents.factory import AgentFactory
from app.core.logging import get_logger
from app.models.agent import Agent, AgentSecurityStatus
from app.models.observability import TraceEventSeverity, TraceEventType, TraceStatus
from app.models.recovery import FailureType, RecoveryStatus, RecoveryStrategy
from app.models.security import SecurityEvent
from app.models.trust import AgentTrustProfile
from app.models.workflow import WorkflowStep, WorkflowStepStatus
from app.models.workflow_attempt import WorkflowStepAttempt
from app.orchestration.agent_selector import (
    DynamicAgentSelector,
    dynamic_agent_selector,
)
from app.orchestration.decision_enforcer import (
    DecisionEnforcer,
    default_decision_enforcer,
)
from app.orchestration.exceptions import (
    InvalidStateTransitionException,
    NoEligibleAgentException,
    WorkflowStepNotFoundException,
)
from app.orchestration.fault_injection.lifecycle import (
    FaultCategory,
    FaultLifecyclePoint,
    LifecycleFaultInjector,
    LifecycleFaultRule,
)
from app.orchestration.provisioning.base import (
    BaseAgentProvisioner,
    ProvisioningRequest,
)
from app.orchestration.provisioning.mock_provisioner import MockAgentProvisioner
from app.orchestration.provisioning.provisioning_policy import (
    ProvisioningPolicy,
    default_provisioning_policy,
)
from app.orchestration.recovery_manager import (
    BaseRecoveryManager,
)
from app.orchestration.recovery_manager import recovery_manager as default_recovery_manager
from app.orchestration.security_monitor import (
    BaseSecurityMonitor,
    runtime_security_monitor,
)
from app.schemas.decision import DecisionEvaluationRequest
from app.schemas.runtime import (
    StepExecutionAttemptResponse,
    StepExecutionRequest,
    StepExecutionResult,
)
from app.schemas.security import SecurityCheckRequest
from app.schemas.selection import AgentSelectionRequest
from app.schemas.trust import TrustObservationRequest
from app.services.decision_service import DecisionService
from app.services.observability_service import ObservabilityService
from app.services.telemetry_event_bus import telemetry_event_bus
from app.services.telemetry_service import TelemetryService
from app.services.trust_service import TrustService
from sqlalchemy.orm import Session

logger = get_logger("runtime_orchestrator")


def _run_coroutine_safely(coro):
    """Safely executes an async coroutine, even if called from within an existing event loop."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop is not None and loop.is_running():
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coro).result()
    else:
        return asyncio.run(coro)


class BaseRuntimeOrchestrator(ABC):
    """Abstract interface for runtime workflow execution and agent coordination."""

    @abstractmethod
    def execute_step(
        self,
        db: Session,
        workflow_id: str,
        step_id: str,
        request: Optional[StepExecutionRequest] = None,
    ) -> StepExecutionResult:
        """Execute a single workflow step with dynamic selection, telemetry tracking, and recovery."""
        pass

    @abstractmethod
    def execute_workflow(
        self,
        db: Session,
        workflow_id: str,
        max_steps: int = 50,
        enable_consensus_on_critical: bool = True,
    ) -> Dict[str, Any]:
        """Execute an entire workflow DAG end-to-end through topological batches to completion."""
        pass


class RuntimeOrchestrator(BaseRuntimeOrchestrator):
    """Concrete orchestrator connecting workflow steps to dynamic agent selection, execution,
    runtime security monitoring, real-time trust updates, and resilient recovery management."""

    def __init__(
        self,
        selector: Optional[DynamicAgentSelector] = None,
        security_monitor: Optional[BaseSecurityMonitor] = None,
        recovery_manager: Optional[BaseRecoveryManager] = None,
        decision_enforcer: Optional[DecisionEnforcer] = None,
        provisioner: Optional[BaseAgentProvisioner] = None,
        provisioning_policy: Optional[ProvisioningPolicy] = None,
        fault_injector: Optional[LifecycleFaultInjector] = None,
    ):
        self.selector = selector or dynamic_agent_selector
        self.security_monitor = security_monitor or runtime_security_monitor
        self.recovery_manager = recovery_manager or default_recovery_manager
        self.decision_enforcer = decision_enforcer or default_decision_enforcer
        self.provisioner = provisioner or MockAgentProvisioner()
        self.provisioning_policy = provisioning_policy or default_provisioning_policy
        self.fault_injector = fault_injector

    def execute_step(
        self,
        db: Session,
        workflow_id: str,
        step_id: str,
        request: Optional[StepExecutionRequest] = None,
    ) -> StepExecutionResult:
        """Execute a single workflow step with dynamic selection, telemetry tracking, and recovery."""
        req = request or StepExecutionRequest()
        active_fault_injector = self.fault_injector
        if req.fault_rules:
            active_fault_injector = LifecycleFaultInjector(rules=[LifecycleFaultRule(**r) for r in req.fault_rules])

        # 1. Fetch Workflow and Step
        step = (
            db.query(WorkflowStep).filter(WorkflowStep.id == step_id, WorkflowStep.workflow_id == workflow_id).first()
        )
        if not step:
            raise WorkflowStepNotFoundException(step_id=step_id, workflow_id=workflow_id)

        # 2. Validate Step State (must be READY, PENDING, or recoverable FAILED to start)
        if step.status in [
            WorkflowStepStatus.COMPLETED.value,
            WorkflowStepStatus.BLOCKED.value,
            WorkflowStepStatus.SKIPPED.value,
        ]:
            raise InvalidStateTransitionException(
                entity_type="WorkflowStep",
                current_state=step.status,
                target_state="RUNNING",
                message=f"Workflow step '{step_id}' is in terminal/non-actionable state '{step.status}'",
            )

        # Transition step to RUNNING
        step.status = WorkflowStepStatus.RUNNING.value
        step.started_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(step)

        # 3. Derive Task and Subtask Metadata
        subtask = step.subtask
        task = step.workflow.task if step.workflow else None

        required_capabilities: List[str] = []
        if subtask and subtask.required_capabilities:
            required_capabilities = list(subtask.required_capabilities)
        elif task and task.required_capabilities:
            required_capabilities = list(task.required_capabilities)

        task_type = task.task_type if task else "GENERAL"
        task_priority = req.task_priority or (subtask.priority if subtask else "MEDIUM")
        task_complexity = req.task_complexity or (subtask.estimated_complexity if subtask else "LOW")
        subtask_title = subtask.title if subtask else step.subtask_alias

        # 4. Prepare Context Payload
        context_payload: Dict[str, Any] = dict(step.input_context or {})
        if req.input_context_override:
            context_payload.update(req.input_context_override)

        task_payload: Dict[str, Any] = {
            "id": subtask.id if subtask else step.id,
            "title": subtask_title,
            "description": subtask.description if subtask else f"Execute step {step.subtask_alias}",
            "task_type": task_type,
            "required_capabilities": required_capabilities,
            "priority": task_priority,
            "complexity": task_complexity,
        }

        # 5. Resilience & Recovery Loop
        max_retries = req.max_retries
        attempt_number = 1
        total_replacements = 0
        workflow_provisioned_count = 0
        agent_attempt_counts: Dict[str, int] = {}
        active_recovery_events: List[Any] = []
        excluded_agent_ids: List[str] = list(req.excluded_agent_ids or [])
        failed_agents: List[str] = []
        attempt_records: List[StepExecutionAttemptResponse] = []
        cumulative_execution_time_ms = 0.0

        last_selected_agent: Optional[Agent] = None
        last_selection_reason: Optional[str] = None
        last_selection_snapshot: Optional[Dict[str, Any]] = None
        final_output: Dict[str, Any] = {}
        final_artifacts: List[Dict[str, Any]] = []
        last_error: Optional[str] = None
        success = False
        consensus_session_id: Optional[str] = None

        # Initialize Trace Lifecycle
        trace_id = req.trace_id or str(uuid.uuid4())
        trace_clock_start = time.perf_counter()
        trace = ObservabilityService.create_trace(
            db=db,
            workflow_id=workflow_id,
            workflow_step_id=step_id,
            task_id=task.id if task else None,
            subtask_id=subtask.id if subtask else None,
            trace_id=trace_id,
            metadata={"priority": task_priority, "complexity": task_complexity},
        )
        ObservabilityService.record_event(
            db=db,
            trace_id=trace_id,
            event_type=TraceEventType.TASK_ANALYZED.value,
            message=f"Step '{step_id}' initialized with capabilities: {required_capabilities}",
            task_id=task.id if task else None,
            workflow_id=workflow_id,
            workflow_step_id=step_id,
        )

        telemetry_record = None
        decision_record_id = None
        enforcement = None
        all_agents: List[Agent] = []
        eligible_candidates: List[Any] = []

        while attempt_number <= (max_retries + 1):
            selected_candidate = None
            logger.info(
                f"Starting execution attempt {attempt_number}/{max_retries + 1} for step '{step_id}' "
                f"(excluded_agents={excluded_agent_ids})"
            )

            # Check BEFORE_SELECTION fault injection
            if active_fault_injector:
                f_before = active_fault_injector.evaluate(
                    FaultLifecyclePoint.BEFORE_SELECTION,
                    {"workflow_id": workflow_id, "step_id": step_id, "attempt_number": attempt_number},
                )
                if f_before.triggered:
                    logger.warning(f"Fault injected BEFORE_SELECTION: {f_before.error_message}")
                    raise NoEligibleAgentException(
                        message=f_before.error_message or "Fault injected before agent selection",
                        details={"injected_fault": f_before.category.value if f_before.category else "UNKNOWN"},
                    )

            # A. Dynamic Agent Selection & Policy Decision Enforcement
            selection_req = AgentSelectionRequest(
                workflow_id=workflow_id,
                workflow_step_id=step_id,
                required_capabilities=required_capabilities,
                task_type=task_type,
                task_priority=task_priority,
                task_complexity=task_complexity,
                policy=req.policy,
                security_required=req.security_required,
                excluded_agent_ids=excluded_agent_ids,
            )

            try:
                all_agents = db.query(Agent).all()
                trust_profiles = db.query(AgentTrustProfile).all()
                profile_map = {p.agent_id: p for p in trust_profiles}

                candidate_evals = [
                    self.selector.evaluate_candidate(
                        agent=a,
                        profile=profile_map.get(a.id),
                        request=selection_req,
                    )
                    for a in all_agents
                ]
                ranked_candidates = self.selector.rank_candidates(candidate_evals)
                eligible_candidates = [c for c in ranked_candidates if c.eligible]

                ObservabilityService.record_event(
                    db=db,
                    trace_id=trace_id,
                    event_type=TraceEventType.AGENT_CANDIDATES_IDENTIFIED.value,
                    message=f"Discovered {len(all_agents)} candidates ({len(eligible_candidates)} eligible)",
                    metadata={"total_candidates": len(all_agents), "eligible": len(eligible_candidates)},
                )

                if not eligible_candidates:
                    logger.warning(
                        f"Dynamic selection attempt {attempt_number} produced no eligible agents "
                        f"for capabilities={required_capabilities}"
                    )
                    raise NoEligibleAgentException(
                        message=f"No eligible agents found for capabilities={required_capabilities}",
                        details={"excluded_agents": excluded_agent_ids, "candidates": len(ranked_candidates)},
                    )

                selected_candidate, selection_reason = self.selector.select_best_agent(ranked_candidates)
                selected_agent = db.query(Agent).filter(Agent.id == selected_candidate.agent_id).first()

                # Evaluate Decision & Enforce Action via Unified Intelligent Decision Engine
                dec_req = DecisionEvaluationRequest(
                    task_id=task.id if task else None,
                    task_type=task_type,
                    task_category=task_type,
                    task_complexity=task_complexity,
                    required_capabilities=required_capabilities,
                    workflow_id=workflow_id,
                    workflow_step_id=step_id,
                    excluded_agent_ids=excluded_agent_ids,
                    security_required=req.security_required,
                    persist_trace=True,
                )
                dec_res = DecisionService.evaluate_decision(db=db, request=dec_req)
                enforcement = self.decision_enforcer.enforce(decision_response=dec_res)
                decision_record_id = dec_res.decision_record_id

                ObservabilityService.record_event(
                    db=db,
                    trace_id=trace_id,
                    event_type=TraceEventType.DECISION_MADE.value,
                    message=(
                        f"Decision Engine evaluated '{dec_res.decision}' "
                        f"(Score: {dec_res.decision_score:.3f}, Conf: {dec_res.confidence:.2f})"
                    ),
                    agent_id=dec_res.selected_agent_id,
                    decision_record_id=decision_record_id,
                    metadata={"reason_codes": dec_res.reason_codes},
                )
                ObservabilityService.record_event(
                    db=db,
                    trace_id=trace_id,
                    event_type=TraceEventType.DECISION_ENFORCED.value,
                    message=f"Enforced action '{enforcement.action}': {enforcement.reason}",
                    agent_id=enforcement.target_agent_id,
                    decision_record_id=decision_record_id,
                )

                if enforcement.should_replace:
                    repl_target = selected_agent.name if selected_agent else "Unknown"
                    ObservabilityService.record_event(
                        db=db,
                        trace_id=trace_id,
                        event_type=TraceEventType.REPLACEMENT_TRIGGERED.value,
                        severity=TraceEventSeverity.WARNING.value,
                        message=f"Replacement required for agent '{repl_target}': {enforcement.reason}",
                        agent_id=selected_agent.id if selected_agent else None,
                    )
                    telemetry_event_bus.publish_sync(
                        event_type="agent.replaced",
                        workflow_id=workflow_id,
                        task_id=step_id,
                        agent_id=selected_agent.id if selected_agent else None,
                        correlation_id=trace_id,
                        payload={
                            "replaced_agent": repl_target,
                            "reason": enforcement.reason,
                            "replacement_count": total_replacements + 1,
                        },
                    )
                    if total_replacements >= self.decision_enforcer.config.max_replacement_attempts:
                        max_limit = self.decision_enforcer.config.max_replacement_attempts
                        raise NoEligibleAgentException(
                            message=f"Replacement limit reached ({max_limit})",
                            details={"excluded_agents": excluded_agent_ids, "total_replacements": total_replacements},
                        )
                    if enforcement.target_agent_id:
                        excluded_agent_ids.append(enforcement.target_agent_id)
                    elif selected_agent:
                        excluded_agent_ids.append(selected_agent.id)
                    total_replacements += 1
                    logger.info(
                        f"Decision Enforcement requested replacement ({total_replacements}/"
                        f"{self.decision_enforcer.config.max_replacement_attempts}): {enforcement.reason}"
                    )
                    continue

                if enforcement.should_defer:
                    last_error = f"Execution deferred by policy: {enforcement.reason}"
                    logger.warning(last_error)
                    break

                if not enforcement.should_execute:
                    raise NoEligibleAgentException(
                        message=f"Policy rejected candidate: {enforcement.reason}",
                        details={"excluded_agents": excluded_agent_ids, "decision_state": enforcement.decision_state},
                    )

                if enforcement.target_agent_id:
                    enforced_agent = db.query(Agent).filter(Agent.id == enforcement.target_agent_id).first()
                    if enforced_agent:
                        selected_agent = enforced_agent

                last_selected_agent = selected_agent
                last_selection_reason = enforcement.reason or selection_reason
                last_selection_snapshot = (
                    selected_candidate.breakdown.model_dump() if selected_candidate.breakdown else {}
                )
                telemetry_event_bus.publish_sync(
                    event_type="agent.selected",
                    workflow_id=workflow_id,
                    task_id=step_id,
                    agent_id=selected_agent.id,
                    correlation_id=trace_id,
                    payload={
                        "agent_name": selected_agent.name,
                        "selection_reason": last_selection_reason,
                        "attempt_number": attempt_number,
                    },
                )

            except NoEligibleAgentException as exc:
                # Check if bounded dynamic agent provisioning is permitted to recover
                can_prov, prov_reason = False, None
                if active_fault_injector:
                    f_prov = active_fault_injector.evaluate(
                        FaultLifecyclePoint.DURING_PROVISIONING,
                        {"workflow_id": workflow_id, "step_id": step_id, "attempt_number": attempt_number},
                    )
                    if f_prov.triggered:
                        prov_reason = (
                            f_prov.error_message or f"Provisioning blocked by injected fault: {f_prov.category.value}"
                        )
                if not prov_reason and self.provisioner and self.provisioning_policy:
                    can_prov, prov_reason = self.provisioning_policy.can_provision(
                        workflow_id=workflow_id,
                        current_provisioned_count=workflow_provisioned_count,
                        required_capabilities=required_capabilities,
                        security_required=req.security_required,
                        request_enabled=req.enable_dynamic_provisioning,
                    )

                if can_prov and self.provisioner.is_available():
                    logger.info(
                        f"Eligible pool exhausted. Attempting dynamic provisioning for {required_capabilities} "
                        f"(budget: {workflow_provisioned_count + 1}/"
                        f"{self.provisioning_policy.max_provisioned_per_workflow})"
                    )
                    telemetry_event_bus.publish_sync(
                        event_type="agent.provisioning_requested",
                        workflow_id=workflow_id,
                        task_id=step_id,
                        correlation_id=trace_id,
                        payload={
                            "required_capabilities": required_capabilities,
                            "attempt": attempt_number,
                            "provisioning_count": workflow_provisioned_count + 1,
                        },
                    )
                    prov_req = ProvisioningRequest(
                        workflow_id=workflow_id,
                        workflow_step_id=step_id,
                        required_capabilities=required_capabilities,
                        task_type=task_type,
                        security_required=req.security_required,
                    )
                    prov_res = self.provisioner.provision_agent(db=db, request=prov_req)
                    if prov_res.success and prov_res.agent_id:
                        workflow_provisioned_count += 1
                        prov_agent = db.query(Agent).filter(Agent.id == prov_res.agent_id).first()
                        if prov_agent:
                            if req.security_required and (
                                (prov_agent.trust_score or 0.0) < 0.60
                                or prov_agent.security_status != AgentSecurityStatus.TRUSTED.value
                            ):
                                can_prov = False
                                prov_reason = (
                                    f"Dynamically provisioned agent '{prov_agent.name}' has baseline trust "
                                    f"({prov_agent.trust_score:.2f}) which does not meet security clearance threshold"
                                )
                                logger.warning(prov_reason)
                            else:
                                selected_agent = prov_agent
                                last_selected_agent = selected_agent
                                last_selection_reason = (
                                    f"Dynamically provisioned replacement for {required_capabilities}"
                                )
                                last_selection_snapshot = {
                                    "source": "dynamic_provisioner",
                                    "backend": prov_res.backend_type,
                                    "initial_trust": prov_res.initial_trust_score,
                                }
                                total_replacements += 1
                                telemetry_event_bus.publish_sync(
                                    event_type="agent.provisioned",
                                    workflow_id=workflow_id,
                                    task_id=step_id,
                                    agent_id=selected_agent.id,
                                    correlation_id=trace_id,
                                    payload={
                                        "agent_name": selected_agent.name,
                                        "status": prov_res.status.value,
                                        "initial_trust": prov_res.initial_trust_score,
                                    },
                                )
                                ObservabilityService.record_event(
                                    db=db,
                                    trace_id=trace_id,
                                    event_type=TraceEventType.REPLACEMENT_TRIGGERED.value,
                                    severity=TraceEventSeverity.INFO.value,
                                    message=(
                                        f"Dynamically provisioned replacement '{selected_agent.name}' "
                                        f"for missing capability"
                                    ),
                                    agent_id=selected_agent.id,
                                )
                        else:
                            can_prov = False
                    else:
                        can_prov = False
                        logger.warning(f"Dynamic provisioning failed: {prov_res.error_message}")
                        telemetry_event_bus.publish_sync(
                            event_type="agent.provisioning_failed",
                            workflow_id=workflow_id,
                            task_id=step_id,
                            correlation_id=trace_id,
                            payload={"error": prov_res.error_message, "status": prov_res.status.value},
                        )

                if not can_prov:
                    last_error = f"No eligible agent available: {exc.message}"
                    if prov_reason:
                        last_error += f" (Provisioning disallowed: {prov_reason})"
                    logger.error(f"Selection failure on attempt {attempt_number} for step '{step_id}': {last_error}")
                    # Record recovery exhaustion event
                    rec_event = self.recovery_manager.create_recovery_event(
                        db=db,
                        workflow_id=workflow_id,
                        workflow_step_id=step_id,
                        failed_agent_id=failed_agents[-1] if failed_agents else None,
                        failure_type=FailureType.AGENT_UNAVAILABLE,
                        strategy=RecoveryStrategy.FAIL_WORKFLOW,
                        attempt_number=attempt_number,
                        reason=last_error,
                        context_snapshot=context_payload,
                        metadata={"candidates_considered": len(all_agents), "excluded_agents": excluded_agent_ids},
                        status=RecoveryStatus.EXHAUSTED,
                    )
                    active_recovery_events.append(rec_event)
                    break

            # Track agent attempt counts
            agent_attempt_counts[selected_agent.id] = agent_attempt_counts.get(selected_agent.id, 0) + 1
            current_agent_attempts = agent_attempt_counts[selected_agent.id]

            # Query baseline trust and risk before execution
            trust_profile_before = (
                db.query(AgentTrustProfile).filter(AgentTrustProfile.agent_id == selected_agent.id).first()
            )
            trust_before = (
                trust_profile_before.current_score
                if trust_profile_before
                else (selected_agent.trust_score if selected_agent else 0.70)
            )
            trust_confidence_before = trust_profile_before.confidence if trust_profile_before else 0.0

            # Default risk snapshot from trust or latest risk assessment
            risk_score_before = max(0.0, min(1.0, 1.0 - trust_before))
            risk_level_before = "LOW"
            if selected_agent and hasattr(selected_agent, "risk_assessments") and selected_agent.risk_assessments:
                latest_risk = selected_agent.risk_assessments[-1]
                risk_score_before = latest_risk.overall_risk_score
                risk_level_before = latest_risk.risk_level

            was_retry = current_agent_attempts > 1
            was_replacement = total_replacements > 0

            # Initialize Execution Telemetry Record
            telemetry_record = None
            try:
                telemetry_record = TelemetryService.start_execution(
                    db=db,
                    workflow_id=workflow_id,
                    workflow_step_id=step_id,
                    task_id=task.id if task else None,
                    subtask_id=subtask.id if subtask else None,
                    agent_id=selected_agent.id,
                    attempt_number=attempt_number,
                    trust_score=trust_before,
                    trust_confidence=trust_confidence_before,
                    risk_score=risk_score_before,
                    risk_level=risk_level_before,
                    selected_agent_reason=last_selection_reason,
                    selection_utility=selected_candidate.utility_score if selected_candidate else None,
                    selection_snapshot=last_selection_snapshot,
                    input_payload=context_payload,
                    was_retry=was_retry,
                    was_replacement=was_replacement,
                    replacement_count=total_replacements,
                    decision_record_id=decision_record_id,
                )
            except Exception as tele_exc:
                logger.warning(f"Failed to start execution telemetry: {tele_exc}")

            ObservabilityService.record_event(
                db=db,
                trace_id=trace_id,
                event_type=TraceEventType.AGENT_EXECUTION_STARTED.value,
                message=f"Attempt {attempt_number}: Executing step via agent '{selected_agent.name}'",
                agent_id=selected_agent.id,
                workflow_id=workflow_id,
                workflow_step_id=step_id,
                task_id=task.id if task else None,
            )

            # Check AFTER_SELECTION_BEFORE_EXECUTION fault
            injected_early_failure = False
            if active_fault_injector and selected_agent:
                f_early = active_fault_injector.evaluate(
                    FaultLifecyclePoint.AFTER_SELECTION_BEFORE_EXECUTION,
                    {
                        "workflow_id": workflow_id,
                        "step_id": step_id,
                        "agent_id": selected_agent.id,
                        "attempt_number": attempt_number,
                    },
                )
                if f_early.triggered:
                    injected_early_failure = True
                    attempt_status = "FAILED"
                    attempt_error = f_early.error_message or "Agent failed after selection before execution"
                    logger.warning("Fault injected AFTER_SELECTION_BEFORE_EXECUTION: %s", attempt_error)

            # B. Pre-Execution Security Check
            pre_sec_req = SecurityCheckRequest(
                agent_id=selected_agent.id,
                workflow_id=workflow_id,
                workflow_step_id=step_id,
                prompt_text=task_payload.get("description", ""),
                context_data=context_payload,
            )
            pre_sec_res = self.security_monitor.inspect_request(request=pre_sec_req, agent=selected_agent)

            # Check DURING_SECURITY_EVALUATION fault
            if not injected_early_failure and active_fault_injector and selected_agent:
                f_sec = active_fault_injector.evaluate(
                    FaultLifecyclePoint.DURING_SECURITY_EVALUATION,
                    {
                        "workflow_id": workflow_id,
                        "step_id": step_id,
                        "agent_id": selected_agent.id,
                        "attempt_number": attempt_number,
                    },
                )
                if f_sec.triggered and f_sec.category == FaultCategory.SECURITY_REJECTION:
                    from app.models.security import (
                        SecurityActionTaken,
                        SecurityEventType,
                        SecuritySeverity,
                    )
                    from app.schemas.security import DetectedThreat

                    pre_sec_res.passed = False
                    sec_reason = f_sec.error_message or "Injected security violation"
                    pre_sec_res.reasons.append(sec_reason)
                    pre_sec_res.action_taken = SecurityActionTaken.BLOCK_EXECUTION
                    pre_sec_res.threats.append(
                        DetectedThreat(
                            threat_type=SecurityEventType.PROMPT_INJECTION,
                            severity=SecuritySeverity.CRITICAL,
                            description=sec_reason,
                        )
                    )

            attempt_started_at = datetime.now(timezone.utc)
            start_clock = time.perf_counter()
            attempt_output: Any = None
            if not injected_early_failure:
                attempt_error: Optional[str] = None
                attempt_status: str = "PENDING"
            agent_execution_time_ms = 0.0
            sec_event_id: Optional[str] = None

            if injected_early_failure:
                agent_execution_time_ms = 0.0
                try:
                    if telemetry_record:
                        TelemetryService.fail_execution(
                            db=db,
                            telemetry_id=telemetry_record.id,
                            duration_ms=0.0,
                            error_message=attempt_error,
                            error_type="AgentEarlyFailureBeforeExecution",
                            status="FAILED",
                            outcome="FAILURE",
                            failure_type=FailureType.AGENT_FAILURE.value,
                            security_checked=False,
                            security_violation_detected=False,
                        )
                except Exception as tele_exc:
                    logger.warning(f"Failed to record early failure in telemetry: {tele_exc}")
            elif not pre_sec_res.passed:
                # Pre-execution threat blocked
                agent_execution_time_ms = 0.0
                attempt_status = "SECURITY_VIOLATION"
                threat_reasons = "; ".join(pre_sec_res.reasons)
                attempt_error = f"Pre-execution security check failed: {threat_reasons}"
                logger.warning(
                    f"Pre-execution security check failed for step '{step_id}' "
                    f"by agent '{selected_agent.name}': {threat_reasons}"
                )

                ObservabilityService.record_event(
                    db=db,
                    trace_id=trace_id,
                    event_type=TraceEventType.SECURITY_VIOLATION.value,
                    severity=TraceEventSeverity.CRITICAL.value,
                    message=f"Pre-execution security violation detected: {threat_reasons}",
                    agent_id=selected_agent.id,
                    workflow_id=workflow_id,
                    workflow_step_id=step_id,
                    task_id=task.id if task else None,
                )
                telemetry_event_bus.publish_sync(
                    event_type="security.alert",
                    workflow_id=workflow_id,
                    task_id=step_id,
                    agent_id=selected_agent.id,
                    correlation_id=trace_id,
                    payload={
                        "threat_reasons": pre_sec_res.reasons,
                        "action_taken": pre_sec_res.action_taken.value,
                    },
                )

                for threat in pre_sec_res.threats:
                    sec_event = SecurityEvent(
                        agent_id=selected_agent.id,
                        workflow_id=workflow_id,
                        workflow_step_id=step_id,
                        event_type=threat.threat_type.value,
                        severity=threat.severity.value,
                        risk_score=pre_sec_res.risk_contribution,
                        description=threat.description,
                        evidence=threat.evidence,
                        action_taken=pre_sec_res.action_taken.value,
                    )
                    db.add(sec_event)
                    db.commit()
                    db.refresh(sec_event)
                    sec_event_id = sec_event.id

                try:
                    if telemetry_record:
                        TelemetryService.fail_execution(
                            db=db,
                            telemetry_id=telemetry_record.id,
                            duration_ms=0.0,
                            error_message=attempt_error,
                            error_type="PreExecutionSecurityCheckFailed",
                            status="SECURITY_VIOLATION",
                            outcome="SECURITY_VIOLATION",
                            failure_type=FailureType.SECURITY_VIOLATION.value,
                            security_checked=True,
                            security_violation_detected=True,
                            security_event_id=sec_event_id,
                        )
                except Exception as tele_exc:
                    logger.warning(f"Failed to record pre-security threat in telemetry: {tele_exc}")

            else:
                # C. Instantiate and Execute Agent (or Consensus Committee if enabled)
                try:
                    if req.enable_consensus:
                        from app.models.consensus import ConsensusProtocol
                        from app.services.consensus_service import ConsensusService

                        protocol_str = req.consensus_protocol or "TRUST_WEIGHTED"
                        try:
                            cons_proto = ConsensusProtocol(protocol_str)
                        except Exception:
                            cons_proto = ConsensusProtocol.TRUST_WEIGHTED

                        committee_ids = [c.agent_id for c in eligible_candidates[:3]]
                        if selected_agent.id not in committee_ids:
                            committee_ids.insert(0, selected_agent.id)

                        committee_agents = db.query(Agent).filter(Agent.id.in_(committee_ids)).all()
                        if len(committee_agents) >= 2:
                            consensus_eval = ConsensusService.execute_committee_consensus(
                                db=db,
                                committee_agents=committee_agents,
                                task_payload=task_payload,
                                context_payload=context_payload,
                                protocol=cons_proto,
                                threshold=req.consensus_threshold or 0.60,
                                workflow_id=workflow_id,
                                workflow_step_id=step_id,
                                trace_id=trace_id,
                            )
                            consensus_session_id = consensus_eval.session_id
                            agent_execution_time_ms = round((time.perf_counter() - start_clock) * 1000, 2)

                            if consensus_eval.consensus_reached:
                                attempt_status = "SUCCESS"
                                final_output = consensus_eval.synthesized_output
                                final_artifacts = []
                                exec_result = final_output
                                attempt_output = exec_result
                            else:
                                attempt_status = "FAILED"
                                attempt_error = consensus_eval.summary
                                exec_result = {"status": "failed", "error": attempt_error}
                                attempt_output = exec_result
                        else:
                            agent_type_key = (selected_agent.agent_type or "research").lower()
                            wf_ctx = step.workflow.context if step.workflow and step.workflow.context else {}
                            exec_mode = context_payload.get("run_mode") or wf_ctx.get("run_mode")
                            agent_instance = AgentFactory.create_agent_instance(
                                agent_type=agent_type_key,
                                agent_id=selected_agent.id,
                                name=selected_agent.name,
                                capabilities=selected_agent.capabilities,
                                provider=selected_agent.provider or "mock",
                                model_name=selected_agent.model_name or "mock-model",
                                metadata={"execution_mode": exec_mode},
                            )
                            exec_result = _run_coroutine_safely(
                                agent_instance.execute(
                                    task=task_payload,
                                    context=context_payload,
                                )
                            )
                            agent_execution_time_ms = round((time.perf_counter() - start_clock) * 1000, 2)
                            attempt_output = exec_result
                    else:
                        agent_type_key = (selected_agent.agent_type or "research").lower()
                        exec_mode = context_payload.get("run_mode") or (
                            step.workflow.context.get("run_mode") if step.workflow and step.workflow.context else None
                        )
                        agent_instance = AgentFactory.create_agent_instance(
                            agent_type=agent_type_key,
                            agent_id=selected_agent.id,
                            name=selected_agent.name,
                            capabilities=selected_agent.capabilities,
                            provider=selected_agent.provider or "mock",
                            model_name=selected_agent.model_name or "mock-model",
                            metadata={"execution_mode": exec_mode},
                        )
                        f_exec = None
                        if active_fault_injector and selected_agent:
                            f_exec = active_fault_injector.evaluate(
                                FaultLifecyclePoint.DURING_EXECUTION,
                                {
                                    "workflow_id": workflow_id,
                                    "step_id": step_id,
                                    "agent_id": selected_agent.id,
                                    "attempt_number": attempt_number,
                                },
                            )
                        if f_exec and f_exec.triggered:
                            if f_exec.category == FaultCategory.TRANSIENT_TIMEOUT:
                                agent_execution_time_ms = 10000.0
                                attempt_status = "TIMEOUT"
                                attempt_error = f_exec.error_message or "Simulated agent execution timeout (10000ms)"
                                exec_result = {"status": "failed", "error": attempt_error}
                            elif f_exec.category == FaultCategory.MALFORMED_OUTPUT:
                                agent_execution_time_ms = 10.0
                                attempt_output = f_exec.payload or {
                                    "corrupted": True,
                                    "error": "unverifiable malformed payload",
                                }
                                exec_result = attempt_output
                            else:
                                agent_execution_time_ms = 10.0
                                attempt_status = "FAILED"
                                attempt_error = (
                                    f_exec.error_message or "Simulated permanent agent failure during execution"
                                )
                                exec_result = {"status": "failed", "error": attempt_error}
                        else:
                            exec_result = _run_coroutine_safely(
                                agent_instance.execute(
                                    task=task_payload,
                                    context=context_payload,
                                )
                            )
                            agent_execution_time_ms = round((time.perf_counter() - start_clock) * 1000, 2)
                            attempt_output = exec_result

                    # Post-execution outcome inspection
                    is_malformed = isinstance(exec_result, dict) and (
                        exec_result.get("corrupted") is True or exec_result.get("malformed") is True
                    )
                    f_ver = None
                    if active_fault_injector and selected_agent:
                        f_ver = active_fault_injector.evaluate(
                            FaultLifecyclePoint.DURING_VERIFICATION,
                            {
                                "workflow_id": workflow_id,
                                "step_id": step_id,
                                "agent_id": selected_agent.id,
                                "output": exec_result,
                            },
                        )

                    if (
                        attempt_status in ["FAILED", "TIMEOUT"]
                        or is_malformed
                        or (f_ver and f_ver.triggered)
                        or (isinstance(exec_result, dict) and exec_result.get("status") in ["failed", "error"])
                    ):
                        if attempt_status != "TIMEOUT":
                            attempt_status = "FAILED"
                        if is_malformed:
                            attempt_error = "Agent output verification failed: malformed/corrupted output"
                        elif f_ver and f_ver.triggered:
                            attempt_error = f_ver.error_message or "Result verification failed by policy"
                        else:
                            attempt_error = attempt_error or (
                                exec_result.get("error", "Agent reported task failure")
                                if isinstance(exec_result, dict)
                                else "Agent reported failure"
                            )
                        try:
                            if telemetry_record:
                                TelemetryService.fail_execution(
                                    db=db,
                                    telemetry_id=telemetry_record.id,
                                    duration_ms=agent_execution_time_ms,
                                    error_message=attempt_error,
                                    error_type="AgentReportedFailure",
                                    status="FAILED",
                                    outcome="FAILURE",
                                    failure_type=FailureType.AGENT_FAILURE.value,
                                    security_checked=True,
                                    security_violation_detected=False,
                                )
                        except Exception as tele_exc:
                            logger.warning(f"Failed to record agent failure in telemetry: {tele_exc}")
                    else:
                        attempt_status = "SUCCESS"
                        final_output = (
                            exec_result.get("result", exec_result.get("output", exec_result))
                            if isinstance(exec_result, dict)
                            else exec_result
                        )
                        final_artifacts = exec_result.get("artifacts", []) if isinstance(exec_result, dict) else []

                        # Post-execution security check on agent output
                        post_sec_req = SecurityCheckRequest(
                            agent_id=selected_agent.id,
                            workflow_id=workflow_id,
                            workflow_step_id=step_id,
                            output_payload=attempt_output,
                            observed_latency_ms=agent_execution_time_ms,
                        )
                        post_sec_res = self.security_monitor.inspect_request(request=post_sec_req, agent=selected_agent)
                        if not post_sec_res.passed:
                            attempt_status = "SECURITY_VIOLATION"
                            attempt_error = f"Post-execution security violation: {'; '.join(post_sec_res.reasons)}"
                            for threat in post_sec_res.threats:
                                sec_event = SecurityEvent(
                                    agent_id=selected_agent.id,
                                    workflow_id=workflow_id,
                                    workflow_step_id=step_id,
                                    event_type=threat.threat_type.value,
                                    severity=threat.severity.value,
                                    risk_score=post_sec_res.risk_contribution,
                                    description=threat.description,
                                    evidence=threat.evidence,
                                    action_taken=post_sec_res.action_taken.value,
                                )
                                db.add(sec_event)
                                db.commit()
                                db.refresh(sec_event)
                                sec_event_id = sec_event.id

                            try:
                                if telemetry_record:
                                    TelemetryService.fail_execution(
                                        db=db,
                                        telemetry_id=telemetry_record.id,
                                        duration_ms=agent_execution_time_ms,
                                        error_message=attempt_error,
                                        error_type="PostExecutionSecurityCheckFailed",
                                        status="SECURITY_VIOLATION",
                                        outcome="SECURITY_VIOLATION",
                                        failure_type=FailureType.SECURITY_VIOLATION.value,
                                        security_checked=True,
                                        security_violation_detected=True,
                                        security_event_id=sec_event_id,
                                    )
                            except Exception as tele_exc:
                                logger.warning(f"Failed to record post-security threat in telemetry: {tele_exc}")
                        else:
                            try:
                                if telemetry_record:
                                    TelemetryService.complete_execution(
                                        db=db,
                                        telemetry_id=telemetry_record.id,
                                        duration_ms=agent_execution_time_ms,
                                        output_payload=attempt_output,
                                        security_checked=True,
                                    )
                            except Exception as tele_exc:
                                logger.warning(f"Failed to complete execution telemetry: {tele_exc}")

                except Exception as exc:
                    agent_execution_time_ms = round((time.perf_counter() - start_clock) * 1000, 2)
                    attempt_status = "FAILED"
                    attempt_error = str(exc)
                    logger.exception(
                        f"Execution error on attempt {attempt_number} by agent '{selected_agent.name}': {exc}"
                    )
                    try:
                        if telemetry_record:
                            TelemetryService.fail_execution(
                                db=db,
                                telemetry_id=telemetry_record.id,
                                duration_ms=agent_execution_time_ms,
                                error_message=attempt_error,
                                error_type=type(exc).__name__,
                                status="FAILED",
                                outcome="FAILURE",
                                failure_type=FailureType.AGENT_FAILURE.value,
                                security_checked=True,
                                security_violation_detected=False,
                            )
                    except Exception as tele_exc:
                        logger.warning(f"Failed to record exception in telemetry: {tele_exc}")

            attempt_completed_at = datetime.now(timezone.utc)
            cumulative_execution_time_ms += agent_execution_time_ms

            # D. Ingest Telemetry Feedback into Trust Engine
            is_success = attempt_status == "SUCCESS"
            observation = TrustObservationRequest(
                task_success=is_success,
                task_failure=not is_success,
                timeout=(agent_execution_time_ms >= 10000.0 or "timeout" in (attempt_error or "").lower()),
                latency_ms=agent_execution_time_ms,
                security_violation=(attempt_status == "SECURITY_VIOLATION"),
                workflow_id=workflow_id,
                workflow_step_id=step_id,
                reason=(f"Runtime execution attempt {attempt_number} by '{selected_agent.name}': {attempt_status}"),
            )
            trust_update = TrustService.update_trust(
                db=db,
                agent_id=selected_agent.id,
                observation=observation,
            )
            trust_after = trust_update.profile.trust_score
            telemetry_event_bus.publish_sync(
                event_type="trust.updated",
                workflow_id=workflow_id,
                task_id=step_id,
                agent_id=selected_agent.id,
                correlation_id=trace_id,
                payload={
                    "agent_name": selected_agent.name,
                    "trust_score_before": trust_before,
                    "trust_score_after": trust_after,
                    "delta": round(trust_after - trust_before, 4),
                    "is_success": is_success,
                },
            )

            # E. Record Immutable WorkflowStepAttempt Audit Log
            step_attempt_orm = WorkflowStepAttempt(
                workflow_id=workflow_id,
                workflow_step_id=step_id,
                agent_id=selected_agent.id,
                attempt_number=attempt_number,
                status=attempt_status,
                started_at=attempt_started_at,
                completed_at=attempt_completed_at,
                execution_time_ms=agent_execution_time_ms,
                trust_score_before=trust_before,
                trust_score_after=trust_after,
                error=attempt_error,
                output=attempt_output if isinstance(attempt_output, dict) else {"raw": str(attempt_output)},
                selection_snapshot=last_selection_snapshot or {},
            )
            db.add(step_attempt_orm)
            db.commit()
            db.refresh(step_attempt_orm)

            attempt_records.append(
                StepExecutionAttemptResponse(
                    id=step_attempt_orm.id,
                    workflow_id=workflow_id,
                    workflow_step_id=step_id,
                    agent_id=selected_agent.id,
                    agent_name=selected_agent.name,
                    attempt_number=attempt_number,
                    status=attempt_status,
                    started_at=attempt_started_at,
                    completed_at=attempt_completed_at,
                    execution_time_ms=agent_execution_time_ms,
                    trust_score_before=trust_before,
                    trust_score_after=trust_after,
                    error=attempt_error,
                    output=step_attempt_orm.output,
                    selection_snapshot=step_attempt_orm.selection_snapshot,
                )
            )

            # Safely Trigger Adaptive Intelligence Historical Profile Update
            try:
                from app.services.adaptive_service import AdaptiveService

                AdaptiveService.update_agent_performance(db=db, agent_id=selected_agent.id)
            except Exception as adapt_exc:
                logger.warning("Adaptive profile update failed for agent '%s': %s", selected_agent.id, str(adapt_exc))

            # Record Closed-Loop Decision Feedback
            try:
                if decision_record_id:
                    DecisionService.record_feedback(
                        db=db,
                        decision_id=decision_record_id,
                        outcome=attempt_status,
                        duration_ms=agent_execution_time_ms,
                        error_message=attempt_error,
                        was_replacement=was_replacement,
                        metadata={
                            "attempt_number": attempt_number,
                            "workflow_step_id": step_id,
                            "agent_id": selected_agent.id,
                        },
                    )
            except Exception as fb_exc:
                logger.warning("Decision feedback recording failed for '%s': %s", decision_record_id, str(fb_exc))

            ObservabilityService.record_event(
                db=db,
                trace_id=trace_id,
                event_type=TraceEventType.FEEDBACK_RECORDED.value,
                message=f"Attempt {attempt_number}: Execution feedback ingested (outcome: {attempt_status})",
                agent_id=selected_agent.id,
                workflow_id=workflow_id,
                workflow_step_id=step_id,
                decision_record_id=decision_record_id,
                duration_ms=agent_execution_time_ms,
            )
            ObservabilityService.record_event(
                db=db,
                trace_id=trace_id,
                event_type=TraceEventType.TRUST_UPDATED.value,
                message=f"Trust profile updated for '{selected_agent.name}': {trust_before:.3f} -> {trust_after:.3f}",
                agent_id=selected_agent.id,
                workflow_id=workflow_id,
                workflow_step_id=step_id,
            )
            ObservabilityService.record_event(
                db=db,
                trace_id=trace_id,
                event_type=TraceEventType.ADAPTIVE_PROFILE_UPDATED.value,
                message=f"Adaptive performance profile refreshed for agent '{selected_agent.name}'",
                agent_id=selected_agent.id,
                workflow_id=workflow_id,
                workflow_step_id=step_id,
            )

            # F. Evaluate Success or Invoke Recovery Decision
            if is_success:
                success = True
                ObservabilityService.record_event(
                    db=db,
                    trace_id=trace_id,
                    event_type=TraceEventType.AGENT_EXECUTION_COMPLETED.value,
                    message=(
                        f"Attempt {attempt_number}: Succeeded via '{selected_agent.name}' "
                        f"in {agent_execution_time_ms:.1f}ms"
                    ),
                    agent_id=selected_agent.id,
                    duration_ms=agent_execution_time_ms,
                )
                logger.info(
                    f"Execution attempt {attempt_number} for step '{step_id}' succeeded "
                    f"via agent '{selected_agent.name}' in {agent_execution_time_ms:.1f}ms."
                )
                break
            else:
                if attempt_status == "TIMEOUT":
                    ObservabilityService.record_event(
                        db=db,
                        trace_id=trace_id,
                        event_type=TraceEventType.AGENT_TIMEOUT.value,
                        severity=TraceEventSeverity.ERROR.value,
                        message=f"Attempt {attempt_number}: Execution timed out after {agent_execution_time_ms:.1f}ms",
                        agent_id=selected_agent.id,
                        duration_ms=agent_execution_time_ms,
                    )
                elif attempt_status != "SECURITY_VIOLATION":
                    ObservabilityService.record_event(
                        db=db,
                        trace_id=trace_id,
                        event_type=TraceEventType.AGENT_EXECUTION_FAILED.value,
                        severity=TraceEventSeverity.ERROR.value,
                        message=(
                            f"Attempt {attempt_number}: Execution failed via '{selected_agent.name}': "
                            f"{attempt_error}"
                        ),
                        agent_id=selected_agent.id,
                        duration_ms=agent_execution_time_ms,
                    )
                logger.warning(
                    f"Execution attempt {attempt_number} for step '{step_id}' failed "
                    f"via agent '{selected_agent.name}': {attempt_error}"
                )
                last_error = attempt_error
                failed_agents.append(selected_agent.id)

                # Classify Failure and Determine Recovery Strategy
                failure_type = self.recovery_manager.classify_failure(
                    error=attempt_error,
                    status=attempt_status,
                    security_threats=pre_sec_res.threats if (pre_sec_res and not pre_sec_res.passed) else None,
                    latency_ms=agent_execution_time_ms,
                    agent=selected_agent,
                )

                decision = self.recovery_manager.decide_strategy(
                    failure_type=failure_type,
                    agent_attempt_count=current_agent_attempts,
                    total_replacements=total_replacements,
                    current_risk_score=(1.0 - trust_after),
                )

                if active_fault_injector and selected_agent:
                    f_rec = active_fault_injector.evaluate(
                        FaultLifecyclePoint.DURING_RECOVERY,
                        {
                            "workflow_id": workflow_id,
                            "step_id": step_id,
                            "agent_id": selected_agent.id,
                            "attempt_number": attempt_number,
                            "failure_type": failure_type.value,
                        },
                    )
                    if f_rec.triggered and f_rec.category == FaultCategory.PERMANENT_AGENT_FAILURE:
                        decision.strategy = RecoveryStrategy.FAIL_WORKFLOW
                        decision.is_terminal = True
                        decision.reason = f_rec.error_message or "Recovery aborted by injected fault"

                # Record Recovery Event
                rec_event = self.recovery_manager.create_recovery_event(
                    db=db,
                    workflow_id=workflow_id,
                    workflow_step_id=step_id,
                    failed_agent_id=selected_agent.id,
                    failure_type=failure_type,
                    strategy=decision.strategy,
                    attempt_number=attempt_number,
                    reason=decision.reason,
                    context_snapshot=context_payload,
                    metadata=decision.metadata,
                    status=RecoveryStatus.IN_PROGRESS,
                )
                active_recovery_events.append(rec_event)
                telemetry_event_bus.publish_sync(
                    event_type="recovery.started",
                    workflow_id=workflow_id,
                    task_id=step_id,
                    agent_id=selected_agent.id,
                    correlation_id=trace_id,
                    payload={
                        "strategy": decision.strategy.value,
                        "failure_type": failure_type.value,
                        "attempt_number": attempt_number,
                        "reason": decision.reason,
                    },
                )

                try:
                    if telemetry_record and rec_event:
                        TelemetryService.record_recovery(
                            db=db,
                            telemetry_id=telemetry_record.id,
                            recovery_strategy=decision.strategy.value,
                            recovery_status=RecoveryStatus.IN_PROGRESS.value,
                            recovery_event_id=rec_event.id,
                            was_retry=was_retry,
                            was_replacement=was_replacement,
                            replacement_count=total_replacements,
                        )
                except Exception as tele_exc:
                    logger.warning(f"Failed to record recovery in telemetry: {tele_exc}")

                # Enforce Recovery Decision Actions
                if decision.should_replace:
                    excluded_agent_ids.append(selected_agent.id)
                    total_replacements += 1

                if decision.is_terminal:
                    logger.warning(f"Recovery decision is terminal for step '{step_id}'. Halting execution loop.")
                    break

                attempt_number += 1

        # 6. Finalize WorkflowStep State in Database & Resolve Recovery Events
        total_trace_ms = (time.perf_counter() - trace_clock_start) * 1000.0

        if success and last_selected_agent:
            step.status = WorkflowStepStatus.COMPLETED.value
            step.selected_agent_id = last_selected_agent.id
            step.completed_at = datetime.now(timezone.utc)
            step.execution_time_ms = cumulative_execution_time_ms
            step.error = None
            step.output_context = (
                final_output if isinstance(final_output, dict) else ({"result": final_output} if final_output else {})
            )
            step.artifacts = final_artifacts
            db.commit()
            db.refresh(step)

            # Resolve active recovery events
            for rev in active_recovery_events:
                self.recovery_manager.resolve_recovery_event(
                    db=db,
                    event=rev,
                    status=RecoveryStatus.SUCCESS,
                    replacement_agent_id=last_selected_agent.id,
                    reason=f"Step successfully resolved by agent '{last_selected_agent.name}'",
                )
                telemetry_event_bus.publish_sync(
                    event_type="recovery.completed",
                    workflow_id=workflow_id,
                    task_id=step_id,
                    agent_id=last_selected_agent.id,
                    correlation_id=trace_id,
                    payload={
                        "recovery_status": "SUCCESS",
                        "resolved_by": last_selected_agent.name,
                    },
                )

            # Complete Execution Trace
            ObservabilityService.record_event(
                db=db,
                trace_id=trace_id,
                event_type=TraceEventType.WORKFLOW_COMPLETED.value,
                message=f"Step '{step_id}' completed successfully in {total_trace_ms:.1f}ms",
                agent_id=last_selected_agent.id,
                workflow_id=workflow_id,
                workflow_step_id=step_id,
                task_id=task.id if task else None,
                duration_ms=total_trace_ms,
            )
            ObservabilityService.update_trace(
                db=db,
                trace_id=trace_id,
                selected_agent_id=last_selected_agent.id,
                initial_agent_id=attempt_records[0].agent_id if attempt_records else last_selected_agent.id,
                decision_record_id=decision_record_id,
                telemetry_id=telemetry_record.id if telemetry_record else None,
                candidate_count=len(all_agents),
                eligible_count=len(eligible_candidates),
                rejection_count=max(0, len(all_agents) - len(eligible_candidates)),
                replacement_count=total_replacements,
                trust_score_before=attempt_records[0].trust_score_before if attempt_records else trust_before,
                trust_score_after=attempt_records[-1].trust_score_after if attempt_records else trust_before,
                risk_score=risk_score_before if "risk_score_before" in locals() else None,
                risk_level=risk_level_before if "risk_level_before" in locals() else None,
                enforced_action=enforcement.action if enforcement else None,
                total_duration_ms=total_trace_ms,
                execution_duration_ms=cumulative_execution_time_ms,
            )
            ObservabilityService.complete_trace(
                db=db,
                trace_id=trace_id,
                final_outcome="SUCCESS",
                status=TraceStatus.COMPLETED.value,
                total_duration_ms=total_trace_ms,
                execution_duration_ms=cumulative_execution_time_ms,
                trust_score_after=attempt_records[-1].trust_score_after if attempt_records else None,
            )

            is_recovered = len(attempt_records) > 1
            return StepExecutionResult(
                workflow_id=workflow_id,
                workflow_step_id=step_id,
                subtask_id=subtask.id if subtask else (step.subtask_id or step.id),
                subtask_title=subtask_title,
                status=WorkflowStepStatus.COMPLETED.value,
                selected_agent_id=last_selected_agent.id,
                selected_agent_name=last_selected_agent.name,
                selection_reason=last_selection_reason,
                selection_snapshot=last_selection_snapshot,
                total_attempts=len(attempt_records),
                recovered=is_recovered,
                failed_agents=failed_agents,
                execution_time_ms=cumulative_execution_time_ms,
                trust_before=attempt_records[0].trust_score_before if attempt_records else 0.70,
                trust_after=attempt_records[-1].trust_score_after if attempt_records else 0.70,
                output=step.output_context,
                artifacts=final_artifacts,
                error=None,
                attempts=attempt_records,
                trace_id=trace_id,
                consensus_session_id=consensus_session_id,
            )
        else:
            step.status = WorkflowStepStatus.FAILED.value
            step.completed_at = datetime.now(timezone.utc)
            step.execution_time_ms = cumulative_execution_time_ms
            step.error = last_error or "All execution attempts and retries exhausted without success"
            db.commit()
            db.refresh(step)

            # Mark active recovery events as exhausted/failed
            for rev in active_recovery_events:
                self.recovery_manager.resolve_recovery_event(
                    db=db,
                    event=rev,
                    status=RecoveryStatus.EXHAUSTED,
                    replacement_agent_id=None,
                    reason=step.error,
                )

            # Complete Execution Trace with failure
            ObservabilityService.record_event(
                db=db,
                trace_id=trace_id,
                event_type=TraceEventType.WORKFLOW_FAILED.value,
                severity=TraceEventSeverity.ERROR.value,
                message=f"Step '{step_id}' execution failed: {step.error}",
                agent_id=last_selected_agent.id if last_selected_agent else None,
                workflow_id=workflow_id,
                workflow_step_id=step_id,
                task_id=task.id if task else None,
                duration_ms=total_trace_ms,
            )
            ObservabilityService.update_trace(
                db=db,
                trace_id=trace_id,
                selected_agent_id=last_selected_agent.id if last_selected_agent else None,
                initial_agent_id=attempt_records[0].agent_id if attempt_records else None,
                decision_record_id=decision_record_id,
                telemetry_id=telemetry_record.id if telemetry_record else None,
                candidate_count=len(all_agents),
                eligible_count=len(eligible_candidates),
                rejection_count=max(0, len(all_agents) - len(eligible_candidates)),
                replacement_count=total_replacements,
                trust_score_before=attempt_records[0].trust_score_before if attempt_records else None,
                trust_score_after=attempt_records[-1].trust_score_after if attempt_records else None,
                enforced_action=enforcement.action if enforcement else None,
                total_duration_ms=total_trace_ms,
                execution_duration_ms=cumulative_execution_time_ms,
            )
            ObservabilityService.complete_trace(
                db=db,
                trace_id=trace_id,
                final_outcome="FAILURE",
                status=TraceStatus.FAILED.value,
                total_duration_ms=total_trace_ms,
                execution_duration_ms=cumulative_execution_time_ms,
                error_message=step.error,
            )

            return StepExecutionResult(
                workflow_id=workflow_id,
                workflow_step_id=step_id,
                subtask_id=subtask.id if subtask else (step.subtask_id or step.id),
                subtask_title=subtask_title,
                status=WorkflowStepStatus.FAILED.value,
                selected_agent_id=last_selected_agent.id if last_selected_agent else None,
                selected_agent_name=last_selected_agent.name if last_selected_agent else None,
                selection_reason=last_selection_reason,
                selection_snapshot=last_selection_snapshot,
                total_attempts=len(attempt_records),
                recovered=False,
                failed_agents=failed_agents,
                execution_time_ms=cumulative_execution_time_ms,
                trust_before=attempt_records[0].trust_score_before if attempt_records else 0.70,
                trust_after=attempt_records[-1].trust_score_after if attempt_records else 0.70,
                output=(
                    final_output
                    if isinstance(final_output, dict)
                    else ({"result": final_output} if final_output else {})
                ),
                artifacts=final_artifacts,
                error=step.error,
                attempts=attempt_records,
                trace_id=trace_id,
                consensus_session_id=consensus_session_id,
            )

    def execute_workflow(
        self,
        db: Session,
        workflow_id: str,
        max_steps: int = 50,
        enable_consensus_on_critical: bool = True,
    ) -> Dict[str, Any]:
        """Execute an entire workflow DAG end-to-end through topological batches to completion."""
        from app.models.workflow import WorkflowStatus
        from app.services.workflow_service import WorkflowService

        workflow = WorkflowService.get_workflow_or_404(db=db, workflow_id=workflow_id)

        # 1. Start workflow if in PLANNED state
        if workflow.status == WorkflowStatus.PLANNED.value:
            workflow = WorkflowService.start_workflow(db=db, workflow_id=workflow_id)

        start_time = time.perf_counter()
        steps_executed = 0
        completed_step_ids: List[str] = []
        failed_step_ids: List[str] = []
        step_results: List[StepExecutionResult] = []

        while (
            workflow.status in [WorkflowStatus.RUNNING.value, WorkflowStatus.READY.value] and steps_executed < max_steps
        ):
            # Refresh workflow object
            db.refresh(workflow)
            ready_steps = [s for s in workflow.steps if s.status == WorkflowStepStatus.READY.value]

            if not ready_steps:
                # Advance workflow to unlock dependent steps
                WorkflowService.advance_workflow(db=db, workflow_id=workflow_id)
                db.refresh(workflow)
                ready_steps = [s for s in workflow.steps if s.status == WorkflowStepStatus.READY.value]
                if not ready_steps:
                    break

            for step in ready_steps:
                steps_executed += 1
                task_complexity = (
                    step.subtask.estimated_complexity if step.subtask and step.subtask.estimated_complexity else "LOW"
                ).upper()
                should_consensus = bool(enable_consensus_on_critical and task_complexity == "CRITICAL")

                step_req = StepExecutionRequest(
                    enable_consensus=should_consensus,
                )
                step_res = self.execute_step(db=db, workflow_id=workflow_id, step_id=step.id, request=step_req)
                step_results.append(step_res)

                if step_res.status == WorkflowStepStatus.COMPLETED.value:
                    completed_step_ids.append(step.id)
                else:
                    failed_step_ids.append(step.id)

                # Advance workflow dependencies after step execution
                WorkflowService.advance_workflow(db=db, workflow_id=workflow_id)
                db.refresh(workflow)
                if workflow.status in [WorkflowStatus.COMPLETED.value, WorkflowStatus.FAILED.value]:
                    break

                # Pacing delay between steps in live LLM mode to prevent rate limiter bursts on free tiers
                wf_ctx = workflow.context or {}
                if wf_ctx.get("run_mode") == "live":
                    time.sleep(0.8)

        total_duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        db.refresh(workflow)

        return {
            "workflow_id": workflow_id,
            "status": workflow.status,
            "total_steps_executed": steps_executed,
            "completed_step_ids": completed_step_ids,
            "failed_step_ids": failed_step_ids,
            "duration_ms": total_duration_ms,
            "current_batch": workflow.current_batch,
            "total_batches": workflow.total_batches,
            "step_results": step_results,
        }


# Global singleton instance
runtime_orchestrator = RuntimeOrchestrator()
