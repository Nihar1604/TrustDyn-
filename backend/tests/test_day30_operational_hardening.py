"""Day 30 Operational Hardening & PostgreSQL/Docker Deployment Verification Test Suite."""

import os
import subprocess
import time
from typing import Generator

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from app.core.config import get_settings
from app.core.database import (
    check_database_connection,
    create_db_engine,
    get_database_dialect,
    get_pool_status,
)
from app.models.agent import Agent, AgentAvailability, AgentSecurityStatus, AgentStatus
from app.models.task import (
    SubTask,
    Task,
    TaskComplexity,
    TaskPriority,
    TaskStatus,
    TaskType,
)
from app.models.workflow import Workflow, WorkflowStatus, WorkflowStep, WorkflowStepStatus
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

PG_BIN_DIR = r"C:\Program Files\PostgreSQL\18\bin"
PG_CTL = os.path.join(PG_BIN_DIR, "pg_ctl.exe")
PG_ISREADY = os.path.join(PG_BIN_DIR, "pg_isready.exe")
PG_AVAILABLE = os.path.exists(PG_CTL) and os.path.exists(PG_ISREADY)
TEST_PORT = 5433
DATA_DIR = os.path.join(os.environ.get("TEMP", "."), "pg_test_day30")
LOG_FILE = os.path.join(os.environ.get("TEMP", "."), "pg_test_day30.log")
TARGET_DB = "trust_orchestrator"
PG_URL = f"postgresql+psycopg://postgres@localhost:{TEST_PORT}/{TARGET_DB}"


# ---------------------------------------------------------------------------
# Fixtures for Live PostgreSQL instance
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def postgres_service():
    """Start isolated PostgreSQL 18 server for operational integration testing."""
    if not PG_AVAILABLE:
        pytest.skip("PostgreSQL 18 binaries not installed in host environment")

    # Initialize data dir if needed
    if not os.path.exists(DATA_DIR):
        initdb = os.path.join(PG_BIN_DIR, "initdb.exe")
        cmd_init = [initdb, "-D", DATA_DIR, "-U", "postgres", "-A", "trust", "--encoding=UTF8"]
        subprocess.run(cmd_init, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    # Start server
    cmd_start = [PG_CTL, "-D", DATA_DIR, "-l", LOG_FILE, "-o", f"-p {TEST_PORT}", "-w", "start"]
    subprocess.run(cmd_start, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Wait for readiness
    ready = False
    for _ in range(10):
        res = subprocess.run([PG_ISREADY, "-p", str(TEST_PORT), "-h", "localhost"], capture_output=True)
        if res.returncode == 0:
            ready = True
            break
        time.sleep(0.5)

    if not ready:
        pytest.skip(f"PostgreSQL server on port {TEST_PORT} failed to become ready")

    # Ensure database exists
    with psycopg.connect(f"postgresql://postgres@localhost:{TEST_PORT}/postgres", autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT 1 FROM pg_database WHERE datname = '{TARGET_DB}'")
            if not cur.fetchone():
                cur.execute(f"CREATE DATABASE {TARGET_DB}")

    yield PG_URL

    # Stop server after tests
    cmd_stop = [PG_CTL, "-D", DATA_DIR, "-m", "fast", "-w", "stop"]
    subprocess.run(cmd_stop, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


@pytest.fixture
def pg_session(postgres_service: str) -> Generator[Session, None, None]:
    """Yield a database session bound to the live PostgreSQL instance."""
    engine = create_db_engine(postgres_service, allow_fallback=False)
    SessionClass = sessionmaker(bind=engine)
    session = SessionClass()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


# ---------------------------------------------------------------------------
# Static Configuration & Container Review Tests
# ---------------------------------------------------------------------------
def test_dockerfile_operational_security_and_entrypoint():
    """Verify backend Dockerfile uses multi-stage builds, non-root user, and entrypoint."""
    dockerfile_path = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", "..", "backend", "Dockerfile"))
    assert os.path.exists(dockerfile_path), "backend/Dockerfile must exist"

    with open(dockerfile_path, "r", encoding="utf-8") as f:
        content = f.read()

    assert "AS builder" in content, "Dockerfile should use multi-stage builder"
    assert "AS runner" in content, "Dockerfile should use multi-stage runner"
    assert "useradd" in content and "appuser" in content, "Dockerfile must create non-root appuser"
    assert "USER appuser" in content, "Dockerfile must switch to non-root USER appuser"
    assert "HEALTHCHECK" in content, "Dockerfile must define HEALTHCHECK probe"
    assert "ENTRYPOINT" in content, "Dockerfile must define container ENTRYPOINT"
    assert "EXPOSE 8000" in content, "Dockerfile should expose port 8000"


def test_docker_compose_dependencies_and_health():
    """Verify docker-compose.yml defines health checks, internal networks, and volumes."""
    compose_path = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", "..", "docker-compose.yml"))
    assert os.path.exists(compose_path), "docker-compose.yml must exist"

    with open(compose_path, "r", encoding="utf-8") as f:
        content = f.read()

    assert "postgres:" in content, "docker-compose must declare postgres service"
    assert "backend:" in content, "docker-compose must declare backend service"
    assert "postgres_data:" in content, "docker-compose must declare persistent postgres_data volume"
    assert "pg_isready" in content, "Postgres service must use pg_isready healthcheck"
    assert "condition: service_healthy" in content, "Backend must depend on healthy postgres service"
    assert "trust-net" in content, "Services must be connected via isolated trust-net bridge"


def test_docker_entrypoint_script_contents():
    """Verify entrypoint script performs readiness wait and database migrations."""
    entrypoint_path = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", "scripts", "docker-entrypoint.sh"))
    assert os.path.exists(entrypoint_path), "docker-entrypoint.sh must exist"

    with open(entrypoint_path, "r", encoding="utf-8") as f:
        content = f.read()

    assert "alembic upgrade head" in content, "Entrypoint must run alembic upgrade head"
    assert "psycopg.connect" in content, "Entrypoint must verify database readiness before starting"
    assert 'exec "$@"' in content, "Entrypoint must exec command to preserve signal handling"


# ---------------------------------------------------------------------------
# Database Reliability & Connection Handling Tests
# ---------------------------------------------------------------------------
def test_database_engine_fallback_on_unreachable_postgres():
    """Verify create_db_engine gracefully falls back to SQLite when PostgreSQL is down."""
    fake_pg_url = "postgresql+psycopg://postgres:wrong_pw@localhost:54329/fake_db"
    engine = create_db_engine(fake_pg_url, allow_fallback=True)
    assert engine.dialect.name == "sqlite", "Engine should fall back to SQLite when PostgreSQL is unreachable"


def test_database_engine_strict_mode_raises():
    """Verify create_db_engine raises exception when allow_fallback=False and DB is down."""
    fake_pg_url = "postgresql+psycopg://postgres:wrong_pw@localhost:54329/fake_db"
    with pytest.raises(Exception):
        create_db_engine(fake_pg_url, allow_fallback=False)


def test_connection_pool_metrics_and_dialect_inspection():
    """Verify get_pool_status and get_database_dialect inspect engine health correctly."""
    settings = get_settings()
    assert settings.db_pool_size >= 5
    assert settings.db_max_overflow >= 10
    assert settings.db_connect_timeout >= 2

    test_sqlite_engine = create_db_engine("sqlite:///:memory:", allow_fallback=False)
    dialect = get_database_dialect(test_sqlite_engine)
    pool_info = get_pool_status(test_sqlite_engine)

    assert dialect == "sqlite"
    assert "type" in pool_info
    test_sqlite_engine.dispose()


def test_health_readiness_probe_disconnected_reports_503(client: TestClient):
    """Verify readiness endpoint accurately returns HTTP 503 when database is disconnected."""
    from app.core.database import get_db

    class DisconnectedSession:
        def execute(self, *args, **kwargs):
            raise ConnectionError("Simulated database outage")

    def override_broken_db():
        yield DisconnectedSession()

    from app.main import app

    app.dependency_overrides[get_db] = override_broken_db
    try:
        response = client.get("/api/v1/health/readiness")
        assert response.status_code == 503
        data = response.json()
        assert data["status"] == "unready"
        assert data["database"] == "disconnected"
        assert data["database_connected"] is False
    finally:
        app.dependency_overrides.pop(get_db, None)


# ---------------------------------------------------------------------------
# Live PostgreSQL Integration Tests (Skipped if PostgreSQL binaries missing)
# ---------------------------------------------------------------------------
@pytest.mark.skipif(not PG_AVAILABLE, reason="PostgreSQL 18 binaries not installed on host")
def test_live_postgresql_schema_migration(postgres_service: str):
    """Verify clean Alembic upgrade to head creates all tables on PostgreSQL."""
    backend_dir = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
    alembic_ini = os.path.join(backend_dir, "alembic.ini")
    alembic_cfg = Config(alembic_ini)
    alembic_cfg.set_main_option("sqlalchemy.url", postgres_service)
    alembic_cfg.set_main_option("script_location", os.path.join(backend_dir, "alembic"))

    # Run upgrade head
    command.upgrade(alembic_cfg, "head")

    # Verify tables in PostgreSQL
    with psycopg.connect(f"postgresql://postgres@localhost:{TEST_PORT}/{TARGET_DB}") as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY table_name"
            )
            tables = [r[0] for r in cur.fetchall()]
            cur.execute("SELECT version_num FROM alembic_version")
            head_rev = cur.fetchone()[0]

    assert "016_create_consensus_tables" in head_rev
    assert "agents" in tables
    assert "tasks" in tables
    assert "workflows" in tables
    assert "workflow_steps" in tables
    assert "consensus_sessions" in tables
    assert len(tables) >= 20


@pytest.mark.skipif(not PG_AVAILABLE, reason="PostgreSQL 18 binaries not installed on host")
def test_live_postgresql_crud_and_foreign_key_enforcement(pg_session: Session):
    """Verify CRUD, atomicity rollback, and foreign key enforcement on PostgreSQL."""
    # 1. Create Agent
    agent = Agent(
        name="PgValidationAgent",
        description="Operational test agent",
        agent_type="validator",
        capabilities=["testing"],
        provider="mock",
        model_name="mock-model",
        trust_score=0.95,
        status=AgentStatus.ACTIVE.value,
        availability=AgentAvailability.AVAILABLE.value,
        security_status=AgentSecurityStatus.TRUSTED.value,
    )
    pg_session.add(agent)
    pg_session.commit()
    agent_id = agent.id

    # 2. Read Agent
    fetched = pg_session.query(Agent).filter(Agent.id == agent_id).first()
    assert fetched is not None
    assert fetched.name == "PgValidationAgent"

    # 3. Create Task & Subtask
    task = Task(
        description="Live PG Test Task",
        task_type=TaskType.CODING.value,
        complexity=TaskComplexity.MEDIUM.value,
        priority=TaskPriority.HIGH.value,
        status=TaskStatus.RUNNING.value,
    )
    pg_session.add(task)
    pg_session.flush()

    subtask = SubTask(
        task_id=task.id,
        title="Live PG SubTask",
        description="Verify relational linkage",
        priority=TaskPriority.HIGH.value,
        estimated_complexity=TaskComplexity.MEDIUM.value,
    )
    pg_session.add(subtask)
    pg_session.flush()

    workflow = Workflow(task_id=task.id, status=WorkflowStatus.RUNNING.value)
    pg_session.add(workflow)
    pg_session.flush()

    step = WorkflowStep(
        workflow_id=workflow.id,
        subtask_id=subtask.id,
        subtask_alias="S1",
        batch_number=1,
        selected_agent_id=str(agent_id),
        status=WorkflowStepStatus.RUNNING.value,
    )
    pg_session.add(step)
    pg_session.commit()

    # 4. Strict Foreign Key Enforcement on PostgreSQL
    with pytest.raises(Exception):
        invalid_step = WorkflowStep(
            workflow_id="00000000-0000-0000-0000-000000000000",
            subtask_id=subtask.id,
            subtask_alias="INVALID_FK",
            batch_number=1,
        )
        pg_session.add(invalid_step)
        pg_session.commit()
    pg_session.rollback()

    # 5. Transaction Rollback Atomicity
    try:
        with pg_session.begin_nested():
            ghost = Agent(
                name="RollbackTestAgent",
                agent_type="ghost",
                trust_score=0.5,
            )
            pg_session.add(ghost)
            pg_session.flush()
            raise ValueError("Intentional rollback")
    except ValueError:
        pg_session.rollback()

    ghost_check = pg_session.query(Agent).filter(Agent.name == "RollbackTestAgent").first()
    assert ghost_check is None, "Rolled-back record must not exist in PostgreSQL"


@pytest.mark.skipif(not PG_AVAILABLE, reason="PostgreSQL 18 binaries not installed on host")
def test_live_postgresql_persistence_across_restart(postgres_service: str):
    """Verify data persisted in PostgreSQL remains intact across engine restart."""
    engine = create_db_engine(postgres_service, allow_fallback=False)
    SessionClass = sessionmaker(bind=engine)
    session = SessionClass()

    agent = session.query(Agent).filter(Agent.name == "PgValidationAgent").first()
    assert agent is not None
    assert agent.trust_score == 0.95

    # Verify active connectivity probe
    connected = check_database_connection(session)
    assert connected is True

    dialect = get_database_dialect(engine)
    assert dialect == "postgresql"

    session.close()
    engine.dispose()
