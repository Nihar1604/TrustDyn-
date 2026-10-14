"""Unit tests for service and database health endpoints."""

from app.core.database import get_db
from app.main import app
from fastapi import status
from fastapi.testclient import TestClient


def test_root_endpoint(client: TestClient):
    """Test the welcome root endpoint."""
    response = client.get("/")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["name"] == "Trust-Aware Multi-Agent Orchestrator"
    assert data["documentation"] == "/docs"
    assert data["health_check"] == "/api/v1/health"


def test_health_endpoint(client: TestClient):
    """Test the general system health check endpoint."""
    response = client.get("/api/v1/health")
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "status": "healthy",
        "service": "trust-aware-orchestrator",
    }


def test_database_health_success(client: TestClient):
    """Test the database connectivity health check when DB is connected."""
    response = client.get("/api/v1/health/db")
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "status": "healthy",
        "database": "connected",
    }


def test_database_health_failure():
    """Test the database health check response when DB fails."""

    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise ConnectionError("Simulated database unreachable")

        def close(self):
            pass

    def _override_broken_db():
        yield BrokenSession()

    app.dependency_overrides[get_db] = _override_broken_db
    with TestClient(app) as broken_client:
        response = broken_client.get("/api/v1/health/db")
        assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
        data = response.json()
        assert data["status"] == "unhealthy"
        assert data["database"] == "disconnected"
    app.dependency_overrides.clear()
