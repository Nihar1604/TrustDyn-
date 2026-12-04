"""Health check endpoints for system, database monitoring, liveness, and readiness probes."""

from datetime import datetime, timezone

from app.core.config import get_settings
from app.core.database import check_database_connection, get_db
from app.models.agent import Agent, AgentAvailability, AgentSecurityStatus, AgentStatus
from app.models.task import Task
from app.models.workflow import Workflow, WorkflowStatus, WorkflowStep, WorkflowStepStatus
from app.schemas.health import (
    AgentStatusCounts,
    LivenessResponse,
    ReadinessResponse,
    SystemStatusResponse,
)
from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

router = APIRouter()
settings = get_settings()


@router.get(
    "",
    summary="General service health status",
    description="Basic liveness check verifying the application process is running.",
)
async def check_service_health():
    """Returns the process operational liveness status preserving legacy contract."""
    return {
        "status": "healthy",
        "service": "trust-aware-orchestrator",
    }


@router.get(
    "/liveness",
    response_model=LivenessResponse,
    summary="Kubernetes / Docker liveness probe",
    description="Returns 200 OK as long as the HTTP application event loop is responsive.",
)
async def check_liveness():
    """Kubernetes liveness probe."""
    return LivenessResponse(
        status="healthy",
        service="trust-aware-orchestrator",
        timestamp=datetime.now(timezone.utc),
    )


@router.get(
    "/db",
    summary="Database connectivity health check",
    description="Checks live database connectivity.",
)
async def check_database_health(db: Session = Depends(get_db)):
    """Legacy database connectivity check."""
    is_connected = check_database_connection(db)
    if is_connected:
        return {
            "status": "healthy",
            "database": "connected",
        }
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "status": "unhealthy",
            "database": "disconnected",
        },
    )


@router.get(
    "/readiness",
    response_model=ReadinessResponse,
    summary="Kubernetes / Docker readiness probe",
    description="Returns 200 OK if database is accessible, or 503 if database is disconnected.",
)
async def check_readiness(db: Session = Depends(get_db)):
    """Verifies live database connectivity for service readiness."""
    is_connected = check_database_connection(db)
    now = datetime.now(timezone.utc)
    if is_connected:
        return ReadinessResponse(
            status="ready",
            database="connected",
            database_connected=True,
            timestamp=now,
        )
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "status": "unready",
            "database": "disconnected",
            "database_connected": False,
            "timestamp": now.isoformat(),
        },
    )


@router.get(
    "/status",
    response_model=SystemStatusResponse,
    summary="Comprehensive system status and platform diagnostic overview",
    description="Returns rich live telemetry including registered agent counts, active workflows, and ML readiness.",
)
async def get_system_status(db: Session = Depends(get_db)):
    """Retrieve full system status and metrics for the live dashboard."""
    is_connected = check_database_connection(db)
    now = datetime.now(timezone.utc)
    dialect = "unknown"

    if not is_connected:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "degraded",
                "service": settings.app_name,
                "version": settings.app_version,
                "environment": settings.app_env,
                "database_connected": False,
                "database_dialect": "disconnected",
                "agents": {"total": 0, "active": 0, "available": 0, "busy": 0, "inactive": 0, "quarantined": 0},
                "total_tasks": 0,
                "total_workflows": 0,
                "active_workflows": 0,
                "completed_workflows": 0,
                "failed_workflows": 0,
                "recent_failures": 0,
                "execution_mode": settings.agent_execution_mode,
                "llm_provider": settings.llm_provider,
                "llm_model": settings.groq_model if settings.llm_provider == "groq" else settings.llm_model,
                "provider_configured": False,
                "ml_readiness": {"enabled": settings.ml_enabled, "status": "unavailable"},
                "timestamp": now.isoformat(),
            },
        )

    try:
        bind = db.get_bind()
        dialect = bind.dialect.name if bind else "sqlite"
    except Exception:
        dialect = "sqlite"

    # Query agent fleet metrics
    total_agents = db.query(func.count(Agent.id)).scalar() or 0
    active_agents = db.query(func.count(Agent.id)).filter(Agent.status == AgentStatus.ACTIVE.value).scalar() or 0
    available_agents = (
        db.query(func.count(Agent.id))
        .filter(
            Agent.status == AgentStatus.ACTIVE.value,
            Agent.availability == AgentAvailability.AVAILABLE.value,
            Agent.security_status != AgentSecurityStatus.BLOCKED.value,
        )
        .scalar()
        or 0
    )
    busy_agents = (
        db.query(func.count(Agent.id)).filter(Agent.availability == AgentAvailability.BUSY.value).scalar() or 0
    )
    inactive_agents = db.query(func.count(Agent.id)).filter(Agent.status != AgentStatus.ACTIVE.value).scalar() or 0
    quarantined_agents = (
        db.query(func.count(Agent.id))
        .filter(Agent.security_status.in_([AgentSecurityStatus.BLOCKED.value, AgentSecurityStatus.COMPROMISED.value]))
        .scalar()
        or 0
    )

    # Query task and workflow statistics
    total_tasks = db.query(func.count(Task.id)).scalar() or 0
    total_workflows = db.query(func.count(Workflow.id)).scalar() or 0
    active_workflows = (
        db.query(func.count(Workflow.id))
        .filter(
            Workflow.status.in_(
                [
                    WorkflowStatus.RUNNING.value,
                    WorkflowStatus.PLANNED.value,
                    WorkflowStatus.READY.value,
                ]
            )
        )
        .scalar()
        or 0
    )
    completed_workflows = (
        db.query(func.count(Workflow.id)).filter(Workflow.status == WorkflowStatus.COMPLETED.value).scalar() or 0
    )
    failed_workflows = (
        db.query(func.count(Workflow.id)).filter(Workflow.status == WorkflowStatus.FAILED.value).scalar() or 0
    )
    recent_failures = (
        db.query(func.count(WorkflowStep.id)).filter(WorkflowStep.status == WorkflowStepStatus.FAILED.value).scalar()
        or 0
    )

    # Check ML readiness
    ml_info = {
        "enabled": settings.ml_enabled,
        "model_dir": settings.ml_model_dir,
        "status": "ready" if settings.ml_enabled else "disabled",
    }
    try:
        from app.ml.model_registry import default_model_registry

        manifest = default_model_registry.manifest
        ml_info["registered_models"] = list(manifest.models.keys()) if manifest else []
        ml_info["model_count"] = len(ml_info["registered_models"])
    except Exception:
        ml_info["registered_models"] = []
        ml_info["model_count"] = 0

    active_prov = (settings.llm_provider or "groq").lower()
    active_model = settings.groq_model if active_prov == "groq" else settings.llm_model
    is_prov_configured = (
        bool(
            settings.groq_api_key
            and settings.groq_api_key.strip()
            and not settings.groq_api_key.startswith("gsk_YourGroq")
        )
        if active_prov == "groq"
        else bool(settings.llm_api_key and settings.llm_api_key.strip())
    )

    return SystemStatusResponse(
        status="healthy",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        database_connected=True,
        database_dialect=dialect,
        agents=AgentStatusCounts(
            total=total_agents,
            active=active_agents,
            available=available_agents,
            busy=busy_agents,
            inactive=inactive_agents,
            quarantined=quarantined_agents,
        ),
        total_tasks=total_tasks,
        total_workflows=total_workflows,
        active_workflows=active_workflows,
        completed_workflows=completed_workflows,
        failed_workflows=failed_workflows,
        recent_failures=recent_failures,
        execution_mode=settings.agent_execution_mode,
        llm_provider=active_prov,
        llm_model=active_model,
        provider_configured=is_prov_configured,
        ml_readiness=ml_info,
        timestamp=now,
    )
