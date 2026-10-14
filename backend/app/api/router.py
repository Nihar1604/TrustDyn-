from app.api.v1 import (
    adaptive,
    agents,
    consensus,
    decision,
    experiments,
    health,
    observability,
    recovery,
    risk,
    runtime,
    security,
    selection,
    tasks,
    telemetry,
    trust,
    workflows,
)
from fastapi import APIRouter

api_router = APIRouter()

# Register API v1 sub-routers
api_router.include_router(health.router, prefix="/health", tags=["System Health"])
api_router.include_router(agents.router, prefix="/agents", tags=["Agent Registry"])
api_router.include_router(tasks.router, prefix="/tasks", tags=["Task Orchestration"])
api_router.include_router(workflows.router, prefix="/workflows", tags=["Workflow Execution"])
api_router.include_router(trust.router, tags=["Trust Engine"])
api_router.include_router(selection.router, tags=["Agent Selection"])
api_router.include_router(runtime.router, tags=["Runtime Orchestration"])
api_router.include_router(risk.router, prefix="/risk", tags=["Risk Engine"])
api_router.include_router(security.router, prefix="/security", tags=["Security Monitor"])
api_router.include_router(recovery.router, tags=["Recovery Management"])
api_router.include_router(telemetry.router, prefix="/telemetry", tags=["Execution Telemetry & Monitoring"])
api_router.include_router(adaptive.router, prefix="/adaptive", tags=["Adaptive Intelligence"])
api_router.include_router(decision.router, prefix="/decision", tags=["Intelligent Decision & Policy"])
api_router.include_router(observability.router, tags=["Observability & Explainability"])
api_router.include_router(experiments.router, prefix="/experiments", tags=["Experiments & Benchmarking"])
api_router.include_router(consensus.router, prefix="/consensus", tags=["Multi-Agent Consensus & Verification"])
