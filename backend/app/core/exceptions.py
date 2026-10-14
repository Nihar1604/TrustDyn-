"""Custom application exceptions and standard error response formatting."""

from typing import Any, Optional

from app.core.logging import logger
from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppException(Exception):
    """Base application exception."""

    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_SERVER_ERROR",
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        details: Optional[Any] = None,
    ):
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details
        super().__init__(self.message)


class AgentNotFoundException(AppException):
    """Raised when an agent is not found."""

    def __init__(self, agent_id: str):
        super().__init__(
            message=f"Agent with ID '{agent_id}' was not found",
            code="AGENT_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
            details={"agent_id": agent_id},
        )


class ResourceNotFoundException(AppException):
    """Raised when a requested resource is not found."""

    def __init__(self, resource_type: str, resource_id: str, message: Optional[str] = None):
        super().__init__(
            message=message or f"{resource_type} with ID '{resource_id}' was not found",
            code="RESOURCE_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
            details={"resource_type": resource_type, "resource_id": resource_id},
        )


class DatabaseConnectionException(AppException):
    """Raised when database connectivity fails."""

    def __init__(self, message: str = "Database connection failed", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="DATABASE_CONNECTION_ERROR",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details,
        )


class ValidationException(AppException):
    """Raised when custom business validation fails."""

    def __init__(self, message: str, details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="VALIDATION_ERROR",
            status_code=422,
            details=details,
        )


def create_error_response(code: str, message: str, status_code: int, details: Optional[Any] = None) -> JSONResponse:
    """Helper to construct uniform JSON error responses."""
    content = {
        "success": False,
        "error": {
            "code": code,
            "message": message,
        },
    }
    if details is not None:
        content["error"]["details"] = details
    return JSONResponse(status_code=status_code, content=content)


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    """Handler for all custom AppExceptions."""
    logger.warning(
        "Application exception on %s %s: [%s] %s",
        request.method,
        request.url.path,
        exc.code,
        exc.message,
    )
    return create_error_response(
        code=exc.code,
        message=exc.message,
        status_code=exc.status_code,
        details=exc.details,
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Handler for FastAPI request validation errors."""
    logger.warning("Validation error on %s %s: %s", request.method, request.url.path, exc.errors())
    return create_error_response(
        code="VALIDATION_ERROR",
        message="Invalid request payload or parameters",
        status_code=422,
        details=exc.errors(),
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handler for unexpected unhandled exceptions."""
    logger.exception("Unhandled exception on %s %s: %s", request.method, request.url.path, exc)
    return create_error_response(
        code="INTERNAL_SERVER_ERROR",
        message="An unexpected internal server error occurred",
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
