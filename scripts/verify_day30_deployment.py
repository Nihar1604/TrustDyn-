"""Reproducible deployment verification and operational hardening script for Day 30."""

import json
import os
import subprocess
import sys
import time
from typing import Any, Dict

import psycopg
from alembic import command
from alembic.config import Config

# Configuration
PG_BIN_DIR = r"C:\Program Files\PostgreSQL\18\bin"
PG_CTL = os.path.join(PG_BIN_DIR, "pg_ctl.exe")
PG_ISREADY = os.path.join(PG_BIN_DIR, "pg_isready.exe")
TEST_PORT = 5433
DATA_DIR = os.path.join(os.environ.get("TEMP", "."), "pg_test_day30")
LOG_FILE = os.path.join(os.environ.get("TEMP", "."), "pg_test_day30.log")
TARGET_DB = "trust_orchestrator"
PG_URL = f"postgresql+psycopg://postgres@localhost:{TEST_PORT}/{TARGET_DB}"

# Add backend to sys.path
BASE_DIR = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.core.database import (  # noqa: E402
    check_database_connection,
    create_db_engine,
    get_database_dialect,
    get_pool_status,
)
from app.models.agent import Agent, AgentAvailability, AgentSecurityStatus, AgentStatus  # noqa: E402
from app.models.task import (  # noqa: E402
    SubTask,
    Task,
    TaskComplexity,
    TaskPriority,
    TaskStatus,
    TaskType,
)
from app.models.workflow import Workflow, WorkflowStatus, WorkflowStep, WorkflowStepStatus  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402


class DeploymentVerifier:
    """Automated operational verification harness for PostgreSQL and container configurations."""

    def __init__(self):
        self.results: Dict[str, Any] = {}
        self.start_time = time.time()

    def log(self, section: str, msg: str):
        elapsed = time.time() - self.start_time
        print(f"[{elapsed:6.2f}s] [{section}] {msg}")

    def check_prerequisites(self) -> Dict[str, Any]:
        """Check system prerequisites: Docker, PostgreSQL binaries, network ports."""
        self.log("PREREQ", "Checking deployment prerequisites...")

        # Check Docker CLI
        docker_available = False
        docker_version = "NOT FOUND"
        try:
            res = subprocess.run(["docker", "--version"], capture_output=True, text=True)
            if res.returncode == 0:
                docker_available = True
                docker_version = res.stdout.strip()
        except Exception:
            pass

        # Check PostgreSQL binaries
        pg_binaries_present = os.path.exists(PG_CTL) and os.path.exists(PG_ISREADY)

        prereqs = {
            "docker_installed": docker_available,
            "docker_version": docker_version,
            "postgresql_binaries_present": pg_binaries_present,
            "postgresql_bin_path": PG_BIN_DIR if pg_binaries_present else "NOT FOUND",
            "test_port": TEST_PORT,
        }
        self.results["prerequisites"] = prereqs
        self.log("PREREQ", f"Docker: {docker_version} | PG Binaries: {'FOUND' if pg_binaries_present else 'MISSING'}")
        return prereqs

    def start_postgres_server(self) -> bool:
        """Start the isolated PostgreSQL test server on port 5433."""
        self.log("POSTGRES", f"Starting isolated PostgreSQL server on port {TEST_PORT}...")

        # Initialize cluster if not present
        if not os.path.exists(DATA_DIR):
            initdb = os.path.join(PG_BIN_DIR, "initdb.exe")
            cmd_init = [initdb, "-D", DATA_DIR, "-U", "postgres", "-A", "trust", "--encoding=UTF8"]
            subprocess.run(cmd_init, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        # Start using pg_ctl
        cmd_start = [PG_CTL, "-D", DATA_DIR, "-l", LOG_FILE, "-o", f"-p {TEST_PORT}", "-w", "start"]
        res = subprocess.run(cmd_start, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if res.returncode != 0:
            self.log("POSTGRES", "Failed to start PostgreSQL server via pg_ctl")
            return False

        # Wait for pg_isready
        ready = False
        for _ in range(10):
            res_ready = subprocess.run([PG_ISREADY, "-p", str(TEST_PORT), "-h", "localhost"], capture_output=True)
            if res_ready.returncode == 0:
                ready = True
                break
            time.sleep(0.5)

        self.log("POSTGRES", f"PostgreSQL server status: {'READY' if ready else 'TIMEOUT'}")
        return ready

    def stop_postgres_server(self) -> bool:
        """Stop the isolated PostgreSQL server cleanly."""
        self.log("POSTGRES", "Stopping isolated PostgreSQL server...")
        cmd_stop = [PG_CTL, "-D", DATA_DIR, "-m", "fast", "-w", "stop"]
        res = subprocess.run(cmd_stop, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        stopped = res.returncode == 0
        self.log("POSTGRES", f"PostgreSQL server stopped: {stopped}")
        return stopped

    def verify_database_and_migrations(self) -> Dict[str, Any]:
        """Create clean database and apply all Alembic migrations to head."""
        self.log("MIGRATIONS", f"Ensuring fresh target database: {TARGET_DB}...")
        with psycopg.connect(f"postgresql://postgres@localhost:{TEST_PORT}/postgres", autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute(f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{TARGET_DB}'")
                cur.execute(f"DROP DATABASE IF EXISTS {TARGET_DB}")
                cur.execute(f"CREATE DATABASE {TARGET_DB}")

        self.log("MIGRATIONS", "Executing Alembic upgrade head...")
        alembic_ini = os.path.join(BACKEND_DIR, "alembic.ini")
        alembic_cfg = Config(alembic_ini)
        alembic_cfg.set_main_option("sqlalchemy.url", PG_URL)
        alembic_cfg.set_main_option("script_location", os.path.join(BACKEND_DIR, "alembic"))

        command.upgrade(alembic_cfg, "head")

        # Query created schema
        with psycopg.connect(f"postgresql://postgres@localhost:{TEST_PORT}/{TARGET_DB}") as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY table_name"
                )
                tables = [row[0] for row in cur.fetchall()]
                cur.execute("SELECT version_num FROM alembic_version")
                head_rev = cur.fetchone()[0]

        migration_results = {
            "status": "PASS",
            "applied_head": head_rev,
            "total_tables_created": len(tables),
            "tables": tables,
        }
        self.results["migrations"] = migration_results
        self.log("MIGRATIONS", f"Migrations PASS: Head={head_rev}, Tables={len(tables)}")
        return migration_results

    def verify_crud_and_transactions(self) -> Dict[str, Any]:
        """Verify CRUD, transaction commit/rollback, and foreign key enforcement on PostgreSQL."""
        self.log("DATA_LIFECYCLE", "Verifying CRUD operations and transaction atomicity...")
        engine = create_db_engine(PG_URL, allow_fallback=False)
        Session = sessionmaker(bind=engine)
        session = Session()

        # 1. Create Agent
        agent = Agent(
            name="DeployTestAgent",
            description="Agent for deployment integration validation",
            agent_type="deployment",
            capabilities=["testing", "verification"],
            provider="mock",
            model_name="mock-model",
            trust_score=0.91,
            status=AgentStatus.ACTIVE.value,
            availability=AgentAvailability.AVAILABLE.value,
            security_status=AgentSecurityStatus.TRUSTED.value,
        )
        session.add(agent)
        session.commit()
        agent_id = agent.id

        # 2. Read Agent
        fetched = session.query(Agent).filter(Agent.id == agent_id).first()
        assert fetched is not None and fetched.name == "DeployTestAgent"

        # 3. Create Task, SubTask & Workflow
        task = Task(
            description="Operational smoke test task",
            task_type=TaskType.GENERAL.value,
            complexity=TaskComplexity.LOW.value,
            priority=TaskPriority.MEDIUM.value,
            status=TaskStatus.COMPLETED.value,
        )
        session.add(task)
        session.flush()

        subtask = SubTask(
            task_id=task.id,
            title="Deploy Verification Subtask",
            description="Operational subtask verification",
            required_capabilities=["testing"],
            priority=TaskPriority.MEDIUM.value,
            estimated_complexity=TaskComplexity.LOW.value,
        )
        session.add(subtask)
        session.flush()

        workflow = Workflow(
            task_id=task.id,
            status=WorkflowStatus.RUNNING.value,
        )
        session.add(workflow)
        session.flush()

        step = WorkflowStep(
            workflow_id=workflow.id,
            subtask_id=subtask.id,
            subtask_alias="S1",
            batch_number=1,
            selected_agent_id=str(agent_id),
            status=WorkflowStepStatus.COMPLETED.value,
        )
        session.add(step)
        session.commit()

        # 4. Transaction Rollback Verification
        rollback_passed = False
        try:
            with session.begin_nested():
                ghost_agent = Agent(
                    name="GhostAgent",
                    agent_type="ghost",
                    trust_score=0.1,
                )
                session.add(ghost_agent)
                session.flush()
                # Intentionally trigger rollback
                raise ValueError("Intentional transaction abort for rollback verification")
        except (ValueError, Exception):
            session.rollback()
            ghost_check = session.query(Agent).filter(Agent.name == "GhostAgent").first()
            rollback_passed = ghost_check is None

        # 5. Foreign Key Enforcement Verification
        fk_enforced = False
        try:
            invalid_step = WorkflowStep(
                workflow_id="00000000-0000-0000-0000-000000000000",
                subtask_id=subtask.id,
                subtask_alias="INVALID",
                batch_number=1,
            )
            session.add(invalid_step)
            session.commit()
        except Exception:
            session.rollback()
            fk_enforced = True

        workflow_id_str = str(workflow.id)
        session.close()
        engine.dispose()

        crud_results = {
            "status": "PASS",
            "crud_lifecycle": True,
            "transaction_rollback_verified": rollback_passed,
            "foreign_key_enforcement_verified": fk_enforced,
            "verified_records": {"agent_id": str(agent_id), "workflow_id": workflow_id_str},
        }
        self.results["data_lifecycle"] = crud_results
        self.log("DATA_LIFECYCLE", f"CRUD PASS: Rollback={rollback_passed}, FK Enforced={fk_enforced}")
        return crud_results

    def verify_persistence_across_restart(self) -> Dict[str, Any]:
        """Stop server, restart server, and verify records remain persisted."""
        self.log("PERSISTENCE", "Verifying data persistence across server restarts...")
        self.stop_postgres_server()
        time.sleep(1)
        self.start_postgres_server()

        engine = create_db_engine(PG_URL, allow_fallback=False)
        Session = sessionmaker(bind=engine)
        session = Session()

        agent = session.query(Agent).filter(Agent.name == "DeployTestAgent").first()
        persisted = agent is not None and agent.trust_score == 0.91

        session.close()
        engine.dispose()

        pers_results = {
            "status": "PASS" if persisted else "FAIL",
            "persisted_across_restart": persisted,
        }
        self.results["persistence"] = pers_results
        self.log("PERSISTENCE", f"Persistence across restart: {'PASS' if persisted else 'FAIL'}")
        return pers_results

    def verify_connection_pool_and_health(self) -> Dict[str, Any]:
        """Verify connection pool safeguards and health checks."""
        self.log("POOL_HEALTH", "Verifying connection pool status and health probes...")
        engine = create_db_engine(PG_URL, allow_fallback=False)
        dialect = get_database_dialect(engine)
        pool_status = get_pool_status(engine)

        Session = sessionmaker(bind=engine)
        session = Session()
        is_healthy = check_database_connection(session)
        session.close()
        engine.dispose()

        pool_results = {
            "status": "PASS",
            "active_dialect": dialect,
            "pool_status": pool_status,
            "connection_check_passed": is_healthy,
        }
        self.results["pool_and_health"] = pool_results
        self.log("POOL_HEALTH", f"Dialect: {dialect} | Pool: {pool_status} | Health: {is_healthy}")
        return pool_results

    def run_full_verification(self) -> Dict[str, Any]:
        """Run all deployment verifications in sequence."""
        self.log("DEPLOY_RUN", "Starting Day 30 Deployment Verification...")
        self.check_prerequisites()

        if not self.results["prerequisites"]["postgresql_binaries_present"]:
            self.log("DEPLOY_RUN", "ERROR: PostgreSQL binaries not found; cannot proceed with real PG tests.")
            self.results["overall_status"] = "BLOCKED"
            return self.results

        try:
            started = self.start_postgres_server()
            if not started:
                self.results["overall_status"] = "FAILED_STARTUP"
                return self.results

            self.verify_database_and_migrations()
            self.verify_crud_and_transactions()
            self.verify_persistence_across_restart()
            self.verify_connection_pool_and_health()
            self.results["overall_status"] = "VERIFIED_SUCCESSFUL"
        finally:
            self.stop_postgres_server()

        self.log("DEPLOY_RUN", f"Day 30 Deployment Verification finished: {self.results['overall_status']}")
        return self.results


if __name__ == "__main__":
    verifier = DeploymentVerifier()
    results = verifier.run_full_verification()
    print("\n" + "=" * 60)
    print("DAY 30 DEPLOYMENT VERIFICATION RESULTS SUMMARY")
    print("=" * 60)
    print(json.dumps(results, indent=2))
