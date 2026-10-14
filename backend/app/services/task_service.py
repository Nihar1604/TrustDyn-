"""Service layer managing Task lifecycle, analysis, decomposition, and database persistence."""

from typing import List, Optional

from app.core.exceptions import AppException
from app.core.logging import logger
from app.models.task import (
    SubTask,
    SubTaskStatus,
    Task,
    TaskPriority,
    TaskStatus,
)
from app.orchestration.task_analyzer import task_analyzer
from app.orchestration.task_decomposer import task_decomposer
from app.schemas.task import (
    SubTaskResponse,
    TaskAnalysisResult,
    TaskCreateRequest,
    TaskDecompositionResponse,
)
from sqlalchemy.orm import Session


class TaskNotFoundException(AppException):
    """Raised when a requested task ID is not found in the database."""

    def __init__(self, task_id: str):
        super().__init__(
            message=f"Task with ID '{task_id}' was not found",
            code="TASK_NOT_FOUND",
            status_code=404,
            details={"task_id": task_id},
        )


class TaskService:
    """Service encapsulating task analysis, decomposition execution, and persistence."""

    @staticmethod
    def analyze_task(
        description: str,
        context: Optional[dict] = None,
    ) -> TaskAnalysisResult:
        """Analyze a user task's domain, capabilities, complexity, and decomposition needs."""
        logger.info("Analyzing task description: '%s...'", description[:50])
        result = task_analyzer.analyze(description=description, context=context)
        logger.info(
            "Task analysis completed: type=%s complexity=%s capabilities=%s requires_decomp=%s",
            result.task_type.value,
            result.complexity.value,
            result.required_capabilities,
            result.requires_decomposition,
        )
        return result

    @staticmethod
    def decompose_task(
        description: str,
        context: Optional[dict] = None,
        priority: Optional[TaskPriority] = TaskPriority.MEDIUM,
    ) -> TaskDecompositionResponse:
        """Analyze and decompose a task into an executable DAG of subtasks without persisting."""
        analysis = TaskService.analyze_task(description=description, context=context)
        if priority:
            analysis.priority = priority

        subtask_creates = task_decomposer.decompose(analysis=analysis, description=description, context=context)

        subtask_responses = [
            SubTaskResponse(
                id=st.id or f"S{idx+1}",
                task_id=None,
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
            for idx, st in enumerate(subtask_creates)
        ]

        return TaskDecompositionResponse(
            task_id=None,
            description=description,
            task_type=analysis.task_type.value,
            complexity=analysis.complexity.value,
            requires_decomposition=analysis.requires_decomposition,
            total_subtasks=len(subtask_responses),
            subtasks=subtask_responses,
        )

    @staticmethod
    def create_task_with_decomposition(
        db: Session,
        task_in: TaskCreateRequest,
    ) -> Task:
        """Analyze, decompose, and persist a top-level task and its associated subtasks in PostgreSQL."""
        analysis = TaskService.analyze_task(description=task_in.description, context=task_in.context)
        if task_in.priority:
            analysis.priority = task_in.priority

        subtask_creates = task_decomposer.decompose(
            analysis=analysis, description=task_in.description, context=task_in.context
        )

        # Create Task DB Record
        db_task = Task(
            description=task_in.description,
            task_type=analysis.task_type.value,
            complexity=analysis.complexity.value,
            priority=analysis.priority.value,
            status=TaskStatus.DECOMPOSED.value if analysis.requires_decomposition else TaskStatus.ANALYZED.value,
            required_capabilities=analysis.required_capabilities,
            constraints=task_in.constraints or {},
            context=task_in.context or {},
            requires_decomposition=analysis.requires_decomposition,
        )
        db.add(db_task)
        db.flush()  # Populates db_task.id

        # Map local alias IDs (e.g. S1, S2) to subtask entities
        subtask_entities: List[SubTask] = []
        for st in subtask_creates:
            subtask_entity = SubTask(
                task_id=db_task.id,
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
            subtask_entities.append(subtask_entity)

        db.commit()
        db.refresh(db_task)
        logger.info(
            "Task and %d subtasks created successfully: task_id=%s",
            len(subtask_entities),
            db_task.id,
        )
        return db_task

    @staticmethod
    def get_task(db: Session, task_id: str) -> Optional[Task]:
        """Retrieve a task by ID."""
        return db.query(Task).filter(Task.id == task_id).first()

    @staticmethod
    def get_task_or_404(db: Session, task_id: str) -> Task:
        """Retrieve a task by ID or raise 404."""
        task = db.query(Task).filter(Task.id == task_id).first()
        if not task:
            raise TaskNotFoundException(task_id=task_id)
        return task

    @staticmethod
    def list_tasks(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        status: Optional[str] = None,
        task_type: Optional[str] = None,
    ) -> List[Task]:
        """List tasks with optional status and task_type filtering."""
        query = db.query(Task)
        if status:
            query = query.filter(Task.status == status.upper())
        if task_type:
            query = query.filter(Task.task_type == task_type.upper())
        return query.offset(skip).limit(limit).all()


task_service = TaskService()
