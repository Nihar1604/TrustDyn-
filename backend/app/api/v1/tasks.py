"""API v1 routes for Task Analysis, Task Decomposition, and Workflow Task Management."""

from typing import List, Optional

from app.core.database import get_db
from app.schemas.task import (
    SubTaskResponse,
    TaskAnalysisResult,
    TaskAnalyzeRequest,
    TaskCreateRequest,
    TaskDecomposeRequest,
    TaskDecompositionResponse,
    TaskResponse,
)
from app.services.task_service import task_service
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

router = APIRouter()


@router.post(
    "/analyze",
    response_model=TaskAnalysisResult,
    summary="Analyze user task",
    description=(
        "Analyze a natural-language task to determine domain, required capabilities, "
        "complexity, and decomposition requirement."
    ),
)
async def analyze_task(
    request: TaskAnalyzeRequest,
):
    """Analyze a user task description."""
    return task_service.analyze_task(description=request.description, context=request.context)


@router.post(
    "/decompose",
    response_model=TaskDecompositionResponse,
    summary="Decompose task into subtasks",
    description=(
        "Analyze a task and decompose it into an ordered, dependency-aware " "Directed Acyclic Graph (DAG) of subtasks."
    ),
)
async def decompose_task(
    request: TaskDecomposeRequest,
):
    """Decompose a task into a subtask execution DAG without persisting."""
    return task_service.decompose_task(
        description=request.description,
        context=request.context,
        priority=request.priority,
    )


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create and persist task with subtasks",
    description="Analyze, decompose, and persist a top-level task and its subtasks in the database.",
)
async def create_task(
    task_in: TaskCreateRequest,
    db: Session = Depends(get_db),
):
    """Create, decompose, and store a task in the database."""
    return task_service.create_task_with_decomposition(db=db, task_in=task_in)


@router.get(
    "",
    response_model=List[TaskResponse],
    summary="List orchestrated tasks",
    description="Retrieve tasks with optional status and domain type filters.",
)
async def list_tasks(
    skip: int = Query(0, ge=0, description="Pagination offset"),
    limit: int = Query(100, ge=1, le=1000, description="Max tasks to return"),
    status: Optional[str] = Query(
        None,
        description="Filter by task status (CREATED, ANALYZED, DECOMPOSED, PLANNED, RUNNING, COMPLETED, FAILED)",
    ),
    task_type: Optional[str] = Query(
        None,
        description="Filter by task type (RESEARCH, CODING, DATA_ANALYSIS, SECURITY, GENERAL, MULTI_DOMAIN)",
    ),
    db: Session = Depends(get_db),
):
    """Retrieve multiple tasks from the system."""
    return task_service.list_tasks(db=db, skip=skip, limit=limit, status=status, task_type=task_type)


@router.get(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Get task details by ID",
    description="Retrieve full details for a task and its nested subtask execution graph.",
)
async def get_task_by_id(
    task_id: str,
    db: Session = Depends(get_db),
):
    """Retrieve a single task and its subtasks by ID."""
    return task_service.get_task_or_404(db=db, task_id=task_id)


@router.post(
    "/{task_id}/decompose",
    response_model=TaskDecompositionResponse,
    summary="Decompose an existing persisted task",
    description="Decompose a previously created task into subtasks or return its existing decomposed DAG.",
)
async def decompose_existing_task(
    task_id: str,
    db: Session = Depends(get_db),
):
    """Retrieve or generate subtask DAG decomposition for an existing task."""
    from app.models.task import SubTask, SubTaskStatus
    from app.orchestration.task_decomposer import task_decomposer

    task = task_service.get_task_or_404(db=db, task_id=task_id)
    if task.subtasks:
        return TaskDecompositionResponse(
            task_id=task.id,
            description=task.description,
            task_type=task.task_type,
            complexity=task.complexity,
            requires_decomposition=task.requires_decomposition,
            total_subtasks=len(task.subtasks),
            subtasks=[SubTaskResponse.model_validate(st) for st in task.subtasks],
        )

    analysis = task_service.analyze_task(description=task.description, context=task.context)
    subtask_creates = task_decomposer.decompose(
        analysis=analysis, description=task.description, context=task.context
    )
    for st in subtask_creates:
        subtask_entity = SubTask(
            task_id=task.id,
            title=st.title,
            description=st.description,
            required_capabilities=st.required_capabilities,
            priority=st.priority.value,
            dependencies=st.dependencies,
            estimated_complexity=st.estimated_complexity.value,
            status=SubTaskStatus.PENDING.value,
            input_context=st.input_context,
            expected_output=st.expected_output,
        )
        db.add(subtask_entity)

    task.requires_decomposition = True
    db.commit()
    db.refresh(task)
    return TaskDecompositionResponse(
        task_id=task.id,
        description=task.description,
        task_type=task.task_type,
        complexity=task.complexity,
        requires_decomposition=task.requires_decomposition,
        total_subtasks=len(task.subtasks),
        subtasks=[SubTaskResponse.model_validate(st) for st in task.subtasks],
    )
