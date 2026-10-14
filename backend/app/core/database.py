"""Database engine, session management, connection pooling, and dependency injection."""

import os
from typing import Any, Dict, Generator, Optional

from app.core.config import get_settings
from app.core.logging import logger
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

settings = get_settings()

# Declarative Base for models
Base = declarative_base()


def create_db_engine(url: Optional[str] = None, allow_fallback: bool = True) -> Engine:
    """Create database engine with configurable pool safeguards and optional SQLite fallback."""
    target_url = url or settings.database_url
    connect_args: Dict[str, Any] = {}

    if target_url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
        return create_engine(target_url, echo=False, future=True, connect_args=connect_args)

    connect_timeout = getattr(settings, "db_connect_timeout", 5)
    if "psycopg" in target_url or "postgresql" in target_url:
        connect_args = {"connect_timeout": connect_timeout}

    pool_size = getattr(settings, "db_pool_size", 10)
    max_overflow = getattr(settings, "db_max_overflow", 20)
    pool_timeout = getattr(settings, "db_pool_timeout", 30.0)
    pool_recycle = getattr(settings, "db_pool_recycle", 1800)

    try:
        pg_engine = create_engine(
            target_url,
            echo=False,
            future=True,
            connect_args=connect_args,
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_timeout=pool_timeout,
            pool_recycle=pool_recycle,
            pool_pre_ping=True,
        )
        with pg_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return pg_engine
    except Exception as exc:
        if not allow_fallback:
            raise exc
        logger.warning(
            "Primary database connection to PostgreSQL (%s) failed: %s. "
            "Falling back to local SQLite database: trust_orchestrator.db",
            target_url,
            exc,
        )
        sqlite_path = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", "..", "trust_orchestrator.db"))
        sqlite_url = f"sqlite:///{sqlite_path}"
        sqlite_engine = create_engine(
            sqlite_url,
            echo=False,
            future=True,
            connect_args={"check_same_thread": False},
        )
        return sqlite_engine


engine: Engine = create_db_engine(allow_fallback=True)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    future=True,
)


def reset_db_engine(url: Optional[str] = None, allow_fallback: bool = True) -> Engine:
    """Dynamically re-initialize the database engine and re-bind SessionLocal."""
    global engine
    engine = create_db_engine(url=url, allow_fallback=allow_fallback)
    SessionLocal.configure(bind=engine)
    return engine


def get_database_dialect(target_engine: Optional[Engine] = None) -> str:
    """Return the name of the underlying active SQL dialect ('postgresql', 'sqlite', etc.)."""
    eng = target_engine or engine
    try:
        return eng.dialect.name
    except Exception:
        return "unknown"


def get_pool_status(target_engine: Optional[Engine] = None) -> Dict[str, Any]:
    """Expose connection pool utilization metrics for observability and operational health."""
    eng = target_engine or engine
    pool = getattr(eng, "pool", None)
    if pool is None:
        return {"type": "none"}

    def _resolve(attr: str) -> Any:
        val = getattr(pool, attr, 0)
        return val() if callable(val) else val

    return {
        "type": pool.__class__.__name__,
        "size": _resolve("size"),
        "checkedin": _resolve("checkedin"),
        "checkedout": _resolve("checkedout"),
        "overflow": _resolve("overflow"),
    }


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency to provide a transactional database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection(db: Session) -> bool:
    """Execute a simple query to verify active database connectivity."""
    try:
        db.execute(text("SELECT 1"))
        return True
    except Exception as exc:
        logger.error("Database connection verification failed: %s", exc)
        return False
