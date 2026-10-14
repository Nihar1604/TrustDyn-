"""Integration and API tests for Workflow Execution, DAG advancement, step execution, and failure boundaries."""

from fastapi import status
from fastapi.testclient import TestClient


def test_full_workflow_end_to_end_lifecycle(client: TestClient):
    """End-to-End Test: Create Task -> Decompose -> Create Workflow -> Start -> Advance -> Step Complete -> Finish."""
    # 1. Create a decomposed Task
    task_res = client.post(
        "/api/v1/tasks",
        json={
            "description": "Process dataset, audit security risks, and compile report",
            "priority": "HIGH",
        },
    )
    assert task_res.status_code == status.HTTP_201_CREATED
    task_data = task_res.json()
    task_id = task_data["id"]
    assert len(task_data["subtasks"]) >= 3

    # 2. Create Workflow
    wf_res = client.post(
        "/api/v1/workflows",
        json={"task_id": task_id},
    )
    assert wf_res.status_code == status.HTTP_201_CREATED
    wf_data = wf_res.json()
    wf_id = wf_data["id"]
    assert wf_data["status"] == "PLANNED"
    assert wf_data["total_batches"] >= 2
    assert len(wf_data["steps"]) == len(task_data["subtasks"])
    assert all(s["status"] == "PENDING" for s in wf_data["steps"])

    # 3. Start Workflow
    start_res = client.post(f"/api/v1/workflows/{wf_id}/start")
    assert start_res.status_code == status.HTTP_200_OK
    started_wf = start_res.json()
    assert started_wf["status"] == "RUNNING"
    assert started_wf["started_at"] is not None

    # Verify Batch 1 root steps became READY
    root_steps = [s for s in started_wf["steps"] if s["batch_number"] == 1]
    assert len(root_steps) > 0
    assert all(s["status"] == "READY" for s in root_steps)

    # 4. Step 1 Execution: Start -> Complete
    s1 = root_steps[0]
    s1_id = s1["id"]

    start_step_res = client.post(f"/api/v1/workflows/{wf_id}/steps/{s1_id}/start")
    assert start_step_res.status_code == status.HTTP_200_OK
    assert start_step_res.json()["status"] == "RUNNING"

    comp_step_res = client.post(
        f"/api/v1/workflows/{wf_id}/steps/{s1_id}/complete",
        json={
            "output_context": {"records_processed": 500},
            "artifacts": [{"artifact_id": "art-1", "name": "clean_data.parquet"}],
        },
    )
    assert comp_step_res.status_code == status.HTTP_200_OK
    assert comp_step_res.json()["status"] == "COMPLETED"

    # 5. Advance Workflow: Next batch steps should become READY with propagated context
    adv_res = client.post(f"/api/v1/workflows/{wf_id}/advance")
    assert adv_res.status_code == status.HTTP_200_OK
    adv_data = adv_res.json()
    assert len(adv_data["ready_steps"]) > 0

    # Execute all remaining steps sequentially / by batch until workflow is completed
    max_loops = 10
    loops = 0
    while not adv_data["is_completed"] and loops < max_loops:
        loops += 1
        # Fetch current workflow state to get all currently READY steps
        current_wf = client.get(f"/api/v1/workflows/{wf_id}").json()
        ready_steps = [s for s in current_wf["steps"] if s["status"] == "READY"]

        if not ready_steps:
            # Advance to trigger next batch if needed
            adv_data = client.post(f"/api/v1/workflows/{wf_id}/advance").json()
            if adv_data["is_completed"]:
                break
            current_wf = client.get(f"/api/v1/workflows/{wf_id}").json()
            ready_steps = [s for s in current_wf["steps"] if s["status"] == "READY"]

        for step in ready_steps:
            st_id = step["id"]
            # Start step
            client.post(f"/api/v1/workflows/{wf_id}/steps/{st_id}/start")
            # Complete step
            client.post(
                f"/api/v1/workflows/{wf_id}/steps/{st_id}/complete",
                json={
                    "output_context": {f"result_from_{step.get('subtask_alias', st_id)}": "ok"},
                    "artifacts": [],
                },
            )

        adv_data = client.post(f"/api/v1/workflows/{wf_id}/advance").json()

    # 6. Verify Workflow is COMPLETED
    final_wf = client.get(f"/api/v1/workflows/{wf_id}").json()
    assert final_wf["status"] == "COMPLETED"
    assert final_wf["completed_at"] is not None
    assert all(s["status"] == "COMPLETED" for s in final_wf["steps"])


def test_workflow_pause_and_resume(client: TestClient):
    """Test pausing and resuming a running workflow."""
    task_res = client.post(
        "/api/v1/tasks",
        json={"description": "Analyze this dataset and create report"},
    )
    task_id = task_res.json()["id"]

    wf_res = client.post("/api/v1/workflows", json={"task_id": task_id})
    wf_id = wf_res.json()["id"]

    # Start
    client.post(f"/api/v1/workflows/{wf_id}/start")

    # Pause
    pause_res = client.post(f"/api/v1/workflows/{wf_id}/pause")
    assert pause_res.status_code == status.HTTP_200_OK
    assert pause_res.json()["status"] == "PAUSED"

    # Cannot start a step while paused
    step_id = pause_res.json()["steps"][0]["id"]
    err_res = client.post(f"/api/v1/workflows/{wf_id}/steps/{step_id}/start")
    assert err_res.status_code == status.HTTP_400_BAD_REQUEST

    # Resume
    resume_res = client.post(f"/api/v1/workflows/{wf_id}/resume")
    assert resume_res.status_code == status.HTTP_200_OK
    assert resume_res.json()["status"] == "RUNNING"


def test_workflow_cancel(client: TestClient):
    """Test cancelling a workflow marks non-completed steps SKIPPED."""
    task_res = client.post(
        "/api/v1/tasks",
        json={"description": "Design and implement a security scanner"},
    )
    task_id = task_res.json()["id"]

    wf_res = client.post("/api/v1/workflows", json={"task_id": task_id})
    wf_id = wf_res.json()["id"]

    client.post(f"/api/v1/workflows/{wf_id}/start")

    # Cancel workflow
    cancel_res = client.post(f"/api/v1/workflows/{wf_id}/cancel")
    assert cancel_res.status_code == status.HTTP_200_OK
    cancelled_wf = cancel_res.json()
    assert cancelled_wf["status"] == "CANCELLED"
    assert all(s["status"] == "SKIPPED" for s in cancelled_wf["steps"])

    # Cannot start step on cancelled workflow
    step_id = cancelled_wf["steps"][0]["id"]
    err_res = client.post(f"/api/v1/workflows/{wf_id}/steps/{step_id}/start")
    assert err_res.status_code == status.HTTP_400_BAD_REQUEST


def test_workflow_failure_boundary_and_cascade_blocking(client: TestClient):
    """Test that failing a root step marks dependent steps BLOCKED and halts workflow."""
    task_res = client.post(
        "/api/v1/tasks",
        json={"description": "Analyze this dataset, find anomalies, and prepare report"},
    )
    task_id = task_res.json()["id"]

    wf_res = client.post("/api/v1/workflows", json={"task_id": task_id})
    wf_id = wf_res.json()["id"]

    client.post(f"/api/v1/workflows/{wf_id}/start")

    current_wf = client.get(f"/api/v1/workflows/{wf_id}").json()
    root_step = [s for s in current_wf["steps"] if s["status"] == "READY"][0]

    # Start root step
    client.post(f"/api/v1/workflows/{wf_id}/steps/{root_step['id']}/start")

    # Fail root step
    fail_res = client.post(
        f"/api/v1/workflows/{wf_id}/steps/{root_step['id']}/fail",
        json={"error": "Database connection timeout during data ingestion"},
    )
    assert fail_res.status_code == status.HTTP_200_OK
    assert fail_res.json()["status"] == "FAILED"

    # Verify downstream steps are now BLOCKED and workflow is FAILED
    updated_wf = client.get(f"/api/v1/workflows/{wf_id}").json()
    assert updated_wf["status"] == "FAILED"
    assert "Database connection timeout" in updated_wf["failure_reason"]

    downstream_steps = [s for s in updated_wf["steps"] if s["id"] != root_step["id"]]
    assert all(s["status"] == "BLOCKED" for s in downstream_steps)


def test_workflow_not_found(client: TestClient):
    """Test retrieving or starting non-existent workflow returns 404."""
    response = client.get("/api/v1/workflows/00000000-0000-0000-0000-000000000000")
    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json()["error"]["code"] == "WORKFLOW_NOT_FOUND"
