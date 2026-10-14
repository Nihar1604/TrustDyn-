"""Main FastAPI application entry point for the Trust-Aware Multi-Agent Orchestrator."""

from contextlib import asynccontextmanager

from app.api.router import api_router
from app.core.config import get_settings
from app.core.exceptions import (
    AppException,
    app_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.logging import logger, setup_logging
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle management for startup and shutdown events."""
    # Startup
    setup_logging()
    logger.info("=" * 60)
    logger.info("Starting %s v%s", settings.app_name, settings.app_version)
    logger.info("Environment: %s | Debug: %s", settings.app_env, settings.debug)
    logger.info("API prefix: %s", settings.api_v1_prefix)
    logger.info("=" * 60)
    yield
    # Shutdown
    logger.info("Shutting down %s...", settings.app_name)


# FastAPI Application instance
app = FastAPI(
    title="Trust-Aware Dynamic Multi-Agent Orchestration System",
    description=(
        "Research-oriented backend platform for dynamic, trust-aware decomposition, "
        "assignment, and monitoring of multi-agent AI systems."
    ),
    version=settings.app_version,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# CORS middleware configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=(settings.cors_origins if isinstance(settings.cors_origins, list) else [settings.cors_origins]),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register custom exception handlers
app.add_exception_handler(AppException, app_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

# Include versioned API router
app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/", tags=["Root"])
async def root():
    """Root endpoint welcoming clients and directing them to documentation."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "documentation": "/docs",
        "health_check": f"{settings.api_v1_prefix}/health",
    }
