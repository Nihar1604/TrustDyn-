"""Functional API tests for all endpoints in /api/v1/experiments."""

from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_experiment_health_endpoint(client: TestClient):
    """Test GET /api/v1/experiments/health."""
    res = client.get("/api/v1/experiments/health")
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["status"] == "healthy"
    assert "Experimental Evaluation" in data["engine"]


def test_experiment_lifecycle_api(client: TestClient, db_session: Session):
    """Test complete experiment lifecycle: create -> list -> run -> results -> runs -> report -> compare."""
    # 1. Create experiment
    payload = {
        "name": "API Benchmark Test",
        "description": "Functional test for experiment API endpoints",
        "scenario_config": {
            "required_capabilities": ["research"],
            "task_complexity": "LOW",
        },
        "strategies": ["CAPABILITY_ONLY", "PROPOSED"],
        "random_seed": 100,
        "number_of_runs": 2,
    }
    create_res = client.post("/api/v1/experiments", json=payload)
    assert create_res.status_code == status.HTTP_201_CREATED
    exp_data = create_res.json()
    exp_id = exp_data["id"]
    assert exp_data["name"] == "API Benchmark Test"
    assert exp_data["status"] == "PENDING"

    # 2. List experiments
    list_res = client.get("/api/v1/experiments")
    assert list_res.status_code == status.HTTP_200_OK
    all_exps = list_res.json()
    assert any(e["id"] == exp_id for e in all_exps)

    # 3. Get experiment details
    detail_res = client.get(f"/api/v1/experiments/{exp_id}")
    assert detail_res.status_code == status.HTTP_200_OK
    assert detail_res.json()["id"] == exp_id

    # 4. Run experiment
    run_res = client.post(f"/api/v1/experiments/{exp_id}/run")
    assert run_res.status_code == status.HTTP_200_OK
    completed_data = run_res.json()
    assert completed_data["status"] == "COMPLETED"
    assert completed_data["completed_at"] is not None

    # 5. Get results
    results_res = client.get(f"/api/v1/experiments/{exp_id}/results")
    assert results_res.status_code == status.HTTP_200_OK
    results = results_res.json()
    assert len(results) == 2
    assert all("wilson_ci_lower" in r for r in results)

    # 6. Get trial runs
    runs_res = client.get(f"/api/v1/experiments/{exp_id}/runs")
    assert runs_res.status_code == status.HTTP_200_OK
    runs = runs_res.json()
    assert len(runs) == 4  # 2 strats * 2 runs

    # 7. Get evaluation report
    report_res = client.get(f"/api/v1/experiments/{exp_id}/report")
    assert report_res.status_code == status.HTTP_200_OK
    report = report_res.json()
    assert "# Experimental Evaluation & Research Benchmark Report" in report["markdown_content"]
    assert "structured_data" in report

    # 8. Compare strategies
    compare_res = client.get(f"/api/v1/experiments/compare?experiment_id={exp_id}")
    assert compare_res.status_code == status.HTTP_200_OK
    compare = compare_res.json()
    assert "metrics_comparison" in compare
    assert "winner_by_metric" in compare
    assert "hypotheses_evaluation" in compare
