"""Automated tests for Day 24: Deployment Readiness, Live Telemetry Dashboard APIs, and CI/CD consistency."""

from pathlib import Path

from app.core.database import get_db
from app.main import app
from fastapi import status
from fastapi.testclient import TestClient

# ==============================================================================
# Workstream C: Health, Liveness, Readiness & System Status
# ==============================================================================


def test_health_liveness_probe(client: TestClient):
    """Test dedicated Kubernetes/Docker liveness probe returning 200 OK with timestamp."""
    response = client.get("/api/v1/health/liveness")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["status"] == "healthy"
    assert "timestamp" in data
    assert data["service"] == "trust-aware-orchestrator"


def test_health_readiness_probe_connected(client: TestClient):
    """Test dedicated Kubernetes/Docker readiness probe returning 200 OK when DB is healthy."""
    response = client.get("/api/v1/health/readiness")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["status"] == "ready"
    assert data["database"] == "connected"
    assert data["database_connected"] is True
    assert "timestamp" in data


def test_health_readiness_probe_disconnected():
    """Test readiness probe returning 503 SERVICE UNAVAILABLE when DB connectivity fails."""

    class FailingDBSession:
        def execute(self, *args, **kwargs):
            raise ConnectionError("Simulated database outage")

        def close(self):
            pass

    def _override_failing_db():
        yield FailingDBSession()

    app.dependency_overrides[get_db] = _override_failing_db
    with TestClient(app) as broken_client:
        response = broken_client.get("/api/v1/health/readiness")
        assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
        data = response.json()
        assert data["status"] == "unready"
        assert data["database"] == "disconnected"
        assert data["database_connected"] is False
    app.dependency_overrides.clear()


def test_system_status_endpoint_metrics(client: TestClient):
    """Test comprehensive system status endpoint exposing agent breakdown and active workflows."""
    response = client.get("/api/v1/health/status")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["status"] == "healthy"
    assert data["database_connected"] is True
    assert "agents" in data
    assert isinstance(data["agents"]["total"], int)
    assert isinstance(data["agents"]["available"], int)
    assert isinstance(data["agents"]["busy"], int)
    assert isinstance(data["agents"]["quarantined"], int)
    assert isinstance(data["active_workflows"], int)
    assert isinstance(data["total_workflows"], int)
    assert "ml_readiness" in data


def test_system_status_db_failure_degraded():
    """Test comprehensive system status returns 503 degraded when database is unavailable."""

    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise ConnectionError("DB failure")

        def close(self):
            pass

    def _override_broken():
        yield BrokenSession()

    app.dependency_overrides[get_db] = _override_broken
    with TestClient(app) as broken_client:
        response = broken_client.get("/api/v1/health/status")
        assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
        data = response.json()
        assert data["status"] == "degraded"
        assert data["database_connected"] is False
    app.dependency_overrides.clear()


# ==============================================================================
# Agent Registry & Sensitive Data Redaction
# ==============================================================================


def test_agent_listing_pagination(client: TestClient):
    """Test pagination bounds on agent registry endpoint."""
    response = client.get("/api/v1/agents?skip=0&limit=5")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)
    assert len(data) <= 5


def test_agent_listing_invalid_limit(client: TestClient):
    """Test validation rejection on invalid pagination limit (le=1000, ge=1)."""
    response = client.get("/api/v1/agents?limit=0")
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    response2 = client.get("/api/v1/agents?limit=5000")
    assert response2.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_agent_response_sensitive_field_exclusion(client: TestClient):
    """Verify that agent responses never leak API keys, credentials, or private prompts."""
    response = client.get("/api/v1/agents?limit=10")
    assert response.status_code == status.HTTP_200_OK
    agents = response.json()
    for agent in agents:
        assert "api_key" not in agent
        assert "secret" not in agent
        assert "token" not in agent
        assert "credentials" not in agent
        assert "system_prompt" not in agent
        assert "private_prompt" not in agent


# ==============================================================================
# Workflow Listing & Filtering
# ==============================================================================


def test_workflow_listing_default(client: TestClient):
    """Test GET /api/v1/workflows listing with default pagination."""
    response = client.get("/api/v1/workflows")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)


def test_workflow_listing_filtering_by_status(client: TestClient):
    """Test GET /api/v1/workflows with status filter."""
    response = client.get("/api/v1/workflows?status=PLANNED")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)
    for wf in data:
        assert wf["status"] == "PLANNED"


def test_workflow_listing_invalid_limit(client: TestClient):
    """Test GET /api/v1/workflows rejects limit > 100."""
    response = client.get("/api/v1/workflows?limit=250")
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


# ==============================================================================
# Recovery Events & Telemetry
# ==============================================================================


def test_recovery_events_listing_endpoint(client: TestClient):
    """Test GET /api/v1/recovery/events returns list of recovery audit records."""
    response = client.get("/api/v1/recovery/events")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)


def test_telemetry_executions_pagination(client: TestClient):
    """Test GET /api/v1/telemetry/executions returns paginated response envelope."""
    response = client.get("/api/v1/telemetry/executions?limit=10&offset=0")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "total" in data
    assert "items" in data
    assert "limit" in data
    assert data["limit"] == 10
    assert "offset" in data
    assert data["offset"] == 0


def test_telemetry_system_metrics_endpoint(client: TestClient):
    """Test GET /api/v1/telemetry/metrics returns aggregated system-wide performance."""
    response = client.get("/api/v1/telemetry/metrics")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "total_executions" in data
    assert "success_rate" in data


def test_security_events_listing(client: TestClient):
    """Test GET /api/v1/security/events returns security event audit logs."""
    response = client.get("/api/v1/security/events?limit=20")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)


# ==============================================================================
# Research Benchmarks & Asynchronous Stress Jobs
# ==============================================================================


def test_latest_benchmark_summary_endpoint(client: TestClient):
    """Test GET /api/v1/experiments/benchmarks/latest returns aggregated comparison."""
    response = client.get("/api/v1/experiments/benchmarks/latest")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "strategies" in data
    assert "strategy_metrics" in data
    assert "security_summary" in data
    assert data["security_summary"]["threat_block_rate"] == 1.0
    assert "consensus_summary" in data
    assert "hypotheses_evaluation" in data


def test_stress_job_async_scheduling_and_polling(client: TestClient):
    """Test scheduling a background sustained load stress test and polling its state."""
    payload = {
        "tasks": 10,
        "concurrency": 2,
        "trials": 1,
        "seed": 42,
    }
    response = client.post("/api/v1/experiments/stress/jobs", json=payload)
    assert response.status_code == status.HTTP_202_ACCEPTED
    data = response.json()
    assert "job_id" in data
    assert data["status"] in ["QUEUED", "RUNNING", "COMPLETED"]
    job_id = data["job_id"]

    # Poll status
    get_res = client.get(f"/api/v1/experiments/stress/jobs/{job_id}")
    assert get_res.status_code == status.HTTP_200_OK
    job_data = get_res.json()
    assert job_data["job_id"] == job_id
    assert job_data["config"]["tasks"] == 10


def test_stress_job_not_found(client: TestClient):
    """Test 404 response when querying a non-existent stress test job UUID."""
    response = client.get("/api/v1/experiments/stress/jobs/non-existent-uuid-12345")
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_stress_job_invalid_parameters(client: TestClient):
    """Test validation on out-of-bounds stress job parameters (tasks < 5 or > 250)."""
    response = client.post("/api/v1/experiments/stress/jobs", json={"tasks": 2, "concurrency": 1})
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    response2 = client.post("/api/v1/experiments/stress/jobs", json={"tasks": 500, "concurrency": 1})
    assert response2.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


# ==============================================================================
# Containerization & CI/CD File Consistency Verification
# ==============================================================================


def test_docker_and_compose_configuration_files_exist():
    """Verify presence and validity of Dockerfile, docker-compose.yml, and .dockerignore files."""
    repo_root = Path(__file__).resolve().parent.parent.parent
    backend_dockerfile = repo_root / "backend" / "Dockerfile"
    backend_dockerignore = repo_root / "backend" / ".dockerignore"
    frontend_dockerfile = repo_root / "frontend" / "Dockerfile"
    frontend_dockerignore = repo_root / "frontend" / ".dockerignore"
    compose_file = repo_root / "docker-compose.yml"
    env_example = repo_root / ".env.example"

    assert backend_dockerfile.exists(), "backend/Dockerfile missing"
    assert backend_dockerignore.exists(), "backend/.dockerignore missing"
    assert frontend_dockerfile.exists(), "frontend/Dockerfile missing"
    assert frontend_dockerignore.exists(), "frontend/.dockerignore missing"
    assert compose_file.exists(), "docker-compose.yml missing"
    assert env_example.exists(), ".env.example missing"

    # Verify Dockerfile contains non-root user and liveness healthcheck
    backend_dockerfile_content = backend_dockerfile.read_text(encoding="utf-8")
    assert "USER appuser" in backend_dockerfile_content
    assert "HEALTHCHECK" in backend_dockerfile_content

    # Verify compose file includes postgres, backend, and frontend
    compose_content = compose_file.read_text(encoding="utf-8")
    assert "postgres:" in compose_content
    assert "backend:" in compose_content
    assert "frontend:" in compose_content
    assert "trust-net" in compose_content


def test_ci_workflow_files_exist():
    """Verify presence and structural integrity of GitHub Actions workflows."""
    repo_root = Path(__file__).resolve().parent.parent.parent
    workflows_dir = repo_root / ".github" / "workflows"
    backend_ci = workflows_dir / "backend-ci.yml"
    frontend_ci = workflows_dir / "frontend-ci.yml"
    docker_ci = workflows_dir / "docker-ci.yml"

    assert backend_ci.exists(), "backend-ci.yml missing"
    assert frontend_ci.exists(), "frontend-ci.yml missing"
    assert docker_ci.exists(), "docker-ci.yml missing"

    backend_ci_content = backend_ci.read_text(encoding="utf-8")
    assert "black app tests --check" in backend_ci_content
    assert "isort app tests --check-only" in backend_ci_content
    assert "flake8 app tests --max-line-length=120" in backend_ci_content
    assert "pytest -q" in backend_ci_content
