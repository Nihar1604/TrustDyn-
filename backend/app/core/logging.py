"""Centralized logging configuration for the backend application."""

import logging
import sys
from typing import Optional

from app.core.config import get_settings


def setup_logging(log_level: Optional[str] = None) -> logging.Logger:
    """Configure the root and application logger with standard formatting."""
    settings = get_settings()
    level_name = log_level or settings.log_level
    numeric_level = getattr(logging, level_name.upper(), logging.INFO)

    log_format = "%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d - %(message)s"
    date_format = "%Y-%m-%d %H:%M:%S"

    # Configure root logger
    logging.basicConfig(
        level=numeric_level,
        format=log_format,
        datefmt=date_format,
        handlers=[
            logging.StreamHandler(sys.stdout),
        ],
        force=True,
    )

    # Set third-party loggers to a reasonable level
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.INFO if settings.debug else logging.WARNING)

    app_logger = logging.getLogger("trust_orchestrator")
    app_logger.setLevel(numeric_level)
    return app_logger


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """Retrieve an application logger scoped with a component name."""
    if name:
        return logging.getLogger(f"trust_orchestrator.{name}")
    return logging.getLogger("trust_orchestrator")


logger = logging.getLogger("trust_orchestrator")
