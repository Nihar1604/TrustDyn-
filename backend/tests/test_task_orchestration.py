"""Unit tests for Day 3 Task Analyzer, Task Decomposer, Subtask DAG generation, and Task APIs."""

import pytest
from app.models.task import TaskComplexity, TaskPriority, TaskType
from app.orchestration.exceptions import CyclicDependencyException, TaskAnalysisException
from app.orchestration.task_analyzer import task_analyzer
from app.orchestration.task_decomposer import task_decomposer, validate_dag
from app.schemas.task import SubTaskCreate, TaskAnalysisResult
from fastapi import status
from fastapi.testclient import TestClient


def test_task_analyzer_coding():
    """Test analyzer on a simple coding task."""
    desc = "Write a Python function to calculate factorial."
    result = task_analyzer.analyze(desc)

    assert result.task_type == TaskType.CODING
    assert "coding" in result.required_capabilities
    assert result.complexity in [TaskComplexity.LOW, TaskComplexity.MEDIUM]
    assert result.requires_decomposition is False


def test_task_analyzer_data_analysis():
    """Test analyzer on a data analysis task."""
    desc = "Analyze this CSV dataset and find anomalies."
    result = task_analyzer.analyze(desc)

    assert result.task_type == TaskType.DATA_ANALYSIS
    assert "data_analysis" in result.required_capabilities
    assert "statistics" in result.required_capabilities


def test_task_analyzer_multi_domain_security_research():
    """Test analyzer on a multi-domain research and security analysis task."""
    desc = "Research cybersecurity threats, analyze the risks and verify the findings."
    result = task_analyzer.analyze(desc)

    assert result.task_type in [TaskType.RESEARCH, TaskType.MULTI_DOMAIN]
    assert "research" in result.required_capabilities
    assert "security_analysis" in result.required_capabilities
    assert "verification" in result.required_capabilities
    assert result.requires_decomposition is True


def test_task_analyzer_general_simple():
    """Test analyzer on a simple general greeting."""
    desc = "Say hello."
    result = task_analyzer.analyze(desc)

    assert result.task_type == TaskType.GENERAL
    assert result.complexity == TaskComplexity.LOW
    assert result.requires_decomposition is False


def test_task_analyzer_complex_end_to_end():
    """Test analyzer on a complex multi-step data task."""
    desc = (
        "Analyze this customer dataset, detect unusual behavior, explain the findings, "
        "verify the conclusions, and create a final report."
    )
    result = task_analyzer.analyze(desc)

    assert result.task_type == TaskType.DATA_ANALYSIS
    assert result.complexity == TaskComplexity.HIGH
    assert result.requires_decomposition is True
    assert "data_analysis" in result.required_capabilities
    assert "statistics" in result.required_capabilities
    assert "verification" in result.required_capabilities
    assert "summarization" in result.required_capabilities


def test_task_analyzer_empty_description_error():
    """Verify analyzer raises TaskAnalysisException on empty description."""
    with pytest.raises(TaskAnalysisException):
        task_analyzer.analyze("")


def test_task_decomposer_simple_task():
    """Test that a non-decomposed simple task produces a single atomic subtask."""
    analysis = TaskAnalysisResult(
        task_type=TaskType.CODING,
        complexity=TaskComplexity.LOW,
        required_capabilities=["coding"],
        requires_decomposition=False,
        priority=TaskPriority.LOW,
    )
    subtasks = task_decomposer.decompose(analysis, "Write a reverse string function")

    assert len(subtasks) == 1
    assert subtasks[0].id == "S1"
    assert subtasks[0].dependencies == []
    assert "coding" in subtasks[0].required_capabilities


def test_task_decomposer_data_analysis_pipeline():
    """Test that complex data analysis generates a 5-stage sequential DAG with explicit dependencies."""
    analysis = TaskAnalysisResult(
        task_type=TaskType.DATA_ANALYSIS,
        complexity=TaskComplexity.HIGH,
        required_capabilities=["data_analysis", "statistics", "verification", "summarization"],
        requires_decomposition=True,
        priority=TaskPriority.HIGH,
    )
    subtasks = task_decomposer.decompose(analysis, "Analyze customer dataset and prepare report")

    assert len(subtasks) == 5
    ids = [st.id for st in subtasks]
    assert ids == ["S1", "S2", "S3", "S4", "S5"]

    # Verify dependency chain
    assert subtasks[0].dependencies == []
    assert subtasks[1].dependencies == ["S1"]
    assert subtasks[2].dependencies == ["S2"]
    assert subtasks[3].dependencies == ["S3"]
    assert subtasks[4].dependencies == ["S4"]

    # Verify capability distribution
    assert "data_analysis" in subtasks[0].required_capabilities
    assert "statistics" in subtasks[1].required_capabilities
    assert "verification" in subtasks[3].required_capabilities
    assert "summarization" in subtasks[4].required_capabilities


def test_task_decomposer_multi_domain_parallel_branches():
    """Test multi-domain task generates parallel branches (S2 and S3 depend on S1, S4 joins both)."""
    analysis = TaskAnalysisResult(
        task_type=TaskType.MULTI_DOMAIN,
        complexity=TaskComplexity.HIGH,
        required_capabilities=["data_analysis", "security_analysis", "verification", "summarization"],
        requires_decomposition=True,
        priority=TaskPriority.HIGH,
    )
    subtasks = task_decomposer.decompose(analysis, "Process dataset while auditing security vulnerabilities")

    assert len(subtasks) == 5
    assert subtasks[0].dependencies == []
    # Parallel branches
    assert subtasks[1].dependencies == ["S1"]
    assert subtasks[2].dependencies == ["S1"]
    # Join step
    assert "S2" in subtasks[3].dependencies and "S3" in subtasks[3].dependencies
    assert subtasks[4].dependencies == ["S4"]


def test_dag_cycle_detection():
    """Verify that cyclic dependencies are caught and rejected with CyclicDependencyException."""
    cyclic_subtasks = [
        SubTaskCreate(id="S1", title="Step 1", dependencies=["S2"]),
        SubTaskCreate(id="S2", title="Step 2", dependencies=["S1"]),
    ]
    with pytest.raises(CyclicDependencyException):
        validate_dag(cyclic_subtasks)


def test_api_task_analyze_endpoint(client: TestClient):
    """Test POST /api/v1/tasks/analyze endpoint."""
    response = client.post(
        "/api/v1/tasks/analyze",
        json={"description": "Analyze this dataset and find unusual patterns"},
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["task_type"] == "DATA_ANALYSIS"
    assert "data_analysis" in data["required_capabilities"]
    assert "complexity" in data
    assert "requires_decomposition" in data


def test_api_task_decompose_endpoint(client: TestClient):
    """Test POST /api/v1/tasks/decompose endpoint without DB persistence."""
    response = client.post(
        "/api/v1/tasks/decompose",
        json={"description": "Analyze this dataset, identify anomalies, and prepare a report"},
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["task_type"] == "DATA_ANALYSIS"
    assert data["requires_decomposition"] is True
    assert data["total_subtasks"] >= 4
    assert len(data["subtasks"]) == data["total_subtasks"]
    assert data["subtasks"][0]["dependencies"] == []
    assert len(data["subtasks"][1]["dependencies"]) > 0


def test_api_task_create_and_get_crud(client: TestClient):
    """Test creating, decomposing, and retrieving a persisted task with subtasks."""
    create_payload = {
        "description": "Design, implement, and verify a distributed rate limiter in Python",
        "priority": "HIGH",
        "context": {"max_rps": 1000},
        "constraints": {"language": "python"},
    }
    create_res = client.post("/api/v1/tasks", json=create_payload)
    assert create_res.status_code == status.HTTP_201_CREATED
    task_data = create_res.json()

    assert "id" in task_data
    assert task_data["task_type"] == "CODING"
    assert task_data["priority"] == "HIGH"
    assert len(task_data["subtasks"]) >= 3
    task_id = task_data["id"]

    # Test GET by ID
    get_res = client.get(f"/api/v1/tasks/{task_id}")
    assert get_res.status_code == status.HTTP_200_OK
    get_data = get_res.json()
    assert get_data["id"] == task_id
    assert len(get_data["subtasks"]) == len(task_data["subtasks"])

    # Test List Tasks
    list_res = client.get("/api/v1/tasks?task_type=CODING")
    assert list_res.status_code == status.HTTP_200_OK
    tasks_list = list_res.json()
    assert any(t["id"] == task_id for t in tasks_list)


def test_api_task_not_found(client: TestClient):
    """Test retrieving non-existent task returns 404 with structured error."""
    response = client.get("/api/v1/tasks/00000000-0000-0000-0000-000000000000")
    assert response.status_code == status.HTTP_404_NOT_FOUND
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "TASK_NOT_FOUND"
