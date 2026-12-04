"""API v1 routes for Workflow Planning, DAG Execution batches, and Workflow Step State tracking."""

from typing import Any, Dict, List, Optional

from app.core.database import get_db
from app.schemas.workflow import (
    WorkflowAdvanceResponse,
    WorkflowCreateRequest,
    WorkflowLaunchRequest,
    WorkflowResponse,
    WorkflowStepCompleteRequest,
    WorkflowStepFailRequest,
    WorkflowStepResponse,
    WorkflowStepStartRequest,
)
from app.services.workflow_service import workflow_service
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

router = APIRouter()


@router.get(
    "",
    response_model=List[WorkflowResponse],
    summary="List workflows",
    description="Retrieve execution workflows with optional status/task_id filters and pagination.",
)
async def list_workflows(
    task_id: Optional[str] = Query(None, description="Filter by parent task UUID"),
    status: Optional[str] = Query(None, description="Filter by workflow status"),
    skip: int = Query(0, ge=0, description="Pagination skip offset"),
    limit: int = Query(50, ge=1, le=100, description="Max workflows to return"),
    db: Session = Depends(get_db),
):
    """List workflows with filtering and pagination."""
    return workflow_service.list_workflows(db=db, task_id=task_id, status=status, skip=skip, limit=limit)


@router.post(
    "",
    response_model=WorkflowResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create workflow execution plan",
    description="Generate a topologically ordered DAG execution plan and persist workflow with steps.",
)
async def create_workflow(
    request: WorkflowCreateRequest,
    db: Session = Depends(get_db),
):
    """Create a workflow plan for a decomposed task."""
    return workflow_service.create_workflow(db=db, task_id=request.task_id)


def _synthesize_workflow_output(workflow: Any) -> Dict[str, Any]:
    """Consolidate step outputs into a structured final result deliverable."""
    steps_data = []
    final_text = ""
    agent_outputs = []
    is_verified = False

    for s in workflow.steps:
        st = s.subtask
        out_ctx = s.output_context or {}
        content = ""
        tokens = None
        model_used = None
        if isinstance(out_ctx, dict):
            content = (
                out_ctx.get("result")
                or out_ctx.get("output")
                or out_ctx.get("code")
                or out_ctx.get("final_result")
                or ""
            )
            if not content:
                content = out_ctx
            tokens = out_ctx.get("token_usage") or out_ctx.get("tokens")
            model_used = out_ctx.get("model_name") or out_ctx.get("model")
        elif isinstance(out_ctx, str):
            content = out_ctx

        caps = st.required_capabilities if st and st.required_capabilities else []
        if any("verif" in str(c).lower() for c in caps) and s.status == "COMPLETED":
            is_verified = True

        dur_ms = 0.0
        if getattr(s, "execution_time_ms", None) is not None:
            dur_ms = float(s.execution_time_ms)
        elif s.started_at and s.completed_at:
            dur_ms = (s.completed_at - s.started_at).total_seconds() * 1000.0

        step_dict = {
            "step_id": s.id,
            "subtask_id": s.subtask_id,
            "alias": s.subtask_alias,
            "title": st.title if st else s.subtask_alias,
            "agent_id": s.selected_agent_id,
            "status": s.status,
            "duration_ms": round(dur_ms, 1),
            "output": content,
            "error": s.error,
            "tokens": tokens,
            "model_name": model_used,
        }
        steps_data.append(step_dict)
        if s.status == "COMPLETED" and content:
            agent_outputs.append(content)
            final_text = str(content)

    if not final_text and agent_outputs:
        final_text = str(agent_outputs[-1])

    task_desc = workflow.task.description if workflow.task and workflow.task.description else ""
    task_title = getattr(workflow.task, "title", None) or (task_desc[:60] + "..." if len(task_desc) > 60 else task_desc or "Custom Task")

    return {
        "workflow_id": workflow.id,
        "task_id": workflow.task_id,
        "task_title": task_title,
        "task_description": task_desc,
        "status": workflow.status,
        "is_verified": is_verified,
        "final_output": final_text,
        "steps": steps_data,
        "total_steps": len(workflow.steps),
        "completed_steps": len([s for s in workflow.steps if s.status == "COMPLETED"]),
        "failed_steps": len([s for s in workflow.steps if s.status == "FAILED"]),
    }


@router.post(
    "/launch",
    response_model=WorkflowResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Launch complete workflow from natural language task",
    description="Analyze, decompose, plan DAG, and execute end-to-end with real Groq LLM agents.",
)
async def launch_workflow(
    request: WorkflowLaunchRequest,
    db: Session = Depends(get_db),
):
    """Launch and execute an end-to-end workflow from a natural-language task prompt."""
    from app.core.config import get_settings
    from app.orchestration.runtime_orchestrator import runtime_orchestrator
    from app.schemas.task import TaskCreateRequest
    from app.services.task_service import task_service

    settings = get_settings()
    is_live = (request.run_mode or "live").lower() == "live"
    if is_live:
        if (
            not settings.groq_api_key
            or not settings.groq_api_key.strip()
            or settings.groq_api_key.startswith("gsk_YourGroq")
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Groq API key is not configured in backend/.env. Real LLM agent execution requires a valid "
                    "Groq API key. Please set GROQ_API_KEY to proceed."
                ),
            )

    # 1. Create and decompose task
    task_title = request.title or (
        request.description[:60] + "..." if len(request.description) > 60 else request.description
    )
    task_in = TaskCreateRequest(
        title=task_title,
        description=request.description,
        task_type=request.task_type,
        priority=request.priority or "MEDIUM",
        complexity=request.complexity,
        context={
            "run_mode": request.run_mode or "live",
            "max_retries": request.max_retries or 2,
        },
    )
    task_resp = task_service.create_task_with_decomposition(db=db, task_in=task_in)

    # 2. Create workflow DAG execution plan
    wf_resp = workflow_service.create_workflow(db=db, task_id=task_resp.id)
    wf_entity = workflow_service.get_workflow_or_404(db=db, workflow_id=wf_resp.id)
    ctx = dict(wf_entity.context or {})
    ctx["run_mode"] = request.run_mode or "live"
    ctx["max_retries"] = request.max_retries or 2
    wf_entity.context = ctx
    db.commit()
    db.refresh(wf_entity)

    # 3. Start workflow
    workflow_service.start_workflow(db=db, workflow_id=wf_entity.id)

    # 4. Execute workflow steps autonomously end-to-end
    runtime_orchestrator.execute_workflow(
        db=db,
        workflow_id=wf_entity.id,
        max_steps=50,
        enable_consensus_on_critical=bool(request.enable_consensus_on_critical),
    )

    # 5. Synthesize final results and save into workflow context
    db.refresh(wf_entity)
    final_res = _synthesize_workflow_output(wf_entity)
    ctx = dict(wf_entity.context or {})
    ctx["final_result"] = final_res
    wf_entity.context = ctx
    db.commit()
    db.refresh(wf_entity)

    return workflow_service.get_workflow_or_404(db=db, workflow_id=wf_entity.id)


@router.get(
    "/{workflow_id}",
    response_model=WorkflowResponse,
    summary="Get workflow details and steps",
    description="Retrieve workflow execution status, current batch, and step details.",
)
async def get_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
):
    """Retrieve full workflow state by ID."""
    wf = workflow_service.get_workflow_or_404(db=db, workflow_id=workflow_id)
    if wf.steps and (not wf.context or "final_result" not in wf.context):
        ctx = dict(wf.context or {})
        ctx["final_result"] = _synthesize_workflow_output(wf)
        wf.context = ctx
        db.commit()
        db.refresh(wf)
    return wf


@router.post(
    "/{workflow_id}/start",
    response_model=WorkflowResponse,
    summary="Start workflow execution",
    description="Transition workflow to RUNNING and mark root subtasks READY for execution.",
)
async def start_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
):
    """Start workflow execution."""
    return workflow_service.start_workflow(db=db, workflow_id=workflow_id)


@router.post(
    "/{workflow_id}/execute",
    response_model=Dict[str, Any],
    summary="Execute workflow autonomously end-to-end",
    description="Execute an entire workflow DAG end-to-end through topological batches to completion.",
)
def execute_workflow(
    workflow_id: str,
    max_steps: int = Query(50, ge=1, le=200, description="Max steps to execute"),
    enable_consensus_on_critical: bool = Query(
        True, description="Enable multi-agent consensus for CRITICAL complexity steps"
    ),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Execute an entire workflow DAG end-to-end through topological batches autonomously."""
    from app.orchestration.runtime_orchestrator import runtime_orchestrator

    return runtime_orchestrator.execute_workflow(
        db=db,
        workflow_id=workflow_id,
        max_steps=max_steps,
        enable_consensus_on_critical=enable_consensus_on_critical,
    )


@router.post(
    "/{workflow_id}/advance",
    response_model=WorkflowAdvanceResponse,
    summary="Advance workflow state",
    description="Evaluate completed steps, mark eligible dependent steps READY, and propagate upstream contexts.",
)
async def advance_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
):
    """Evaluate and advance workflow DAG dependencies."""
    return workflow_service.advance_workflow(db=db, workflow_id=workflow_id)


@router.post(
    "/{workflow_id}/pause",
    response_model=WorkflowResponse,
    summary="Pause running workflow",
    description="Pause an active workflow, preventing new step executions.",
)
async def pause_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
):
    """Pause workflow execution."""
    return workflow_service.pause_workflow(db=db, workflow_id=workflow_id)


@router.post(
    "/{workflow_id}/resume",
    response_model=WorkflowResponse,
    summary="Resume paused workflow",
    description="Resume a paused workflow back to RUNNING state.",
)
async def resume_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
):
    """Resume paused workflow execution."""
    return workflow_service.resume_workflow(db=db, workflow_id=workflow_id)


@router.post(
    "/{workflow_id}/cancel",
    response_model=WorkflowResponse,
    summary="Cancel workflow execution",
    description="Cancel workflow and mark all non-terminal steps as SKIPPED.",
)
async def cancel_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
):
    """Cancel workflow execution."""
    return workflow_service.cancel_workflow(db=db, workflow_id=workflow_id)


@router.post(
    "/{workflow_id}/steps/{step_id}/start",
    response_model=WorkflowStepResponse,
    summary="Start step execution",
    description="Transition an eligible READY step to RUNNING.",
)
async def start_step(
    workflow_id: str,
    step_id: str,
    request: WorkflowStepStartRequest = WorkflowStepStartRequest(),
    db: Session = Depends(get_db),
):
    """Mark a workflow step RUNNING."""
    return workflow_service.start_step(
        db=db,
        workflow_id=workflow_id,
        step_id=step_id,
        agent_id=request.agent_id,
    )


@router.post(
    "/{workflow_id}/steps/{step_id}/complete",
    response_model=WorkflowStepResponse,
    summary="Complete step execution",
    description="Transition a RUNNING step to COMPLETED, recording output context and artifacts.",
)
async def complete_step(
    workflow_id: str,
    step_id: str,
    request: WorkflowStepCompleteRequest = WorkflowStepCompleteRequest(),
    db: Session = Depends(get_db),
):
    """Mark a workflow step COMPLETED with results."""
    return workflow_service.complete_step(
        db=db,
        workflow_id=workflow_id,
        step_id=step_id,
        output_context=request.output_context,
        artifacts=request.artifacts,
    )


@router.post(
    "/{workflow_id}/steps/{step_id}/fail",
    response_model=WorkflowStepResponse,
    summary="Mark step as failed",
    description="Transition a RUNNING step to FAILED and cascade BLOCKED status to downstream steps.",
)
async def fail_step(
    workflow_id: str,
    step_id: str,
    request: WorkflowStepFailRequest,
    db: Session = Depends(get_db),
):
    """Mark a workflow step FAILED."""
    return workflow_service.fail_step(
        db=db,
        workflow_id=workflow_id,
        step_id=step_id,
        error=request.error,
        details=request.details,
    )
