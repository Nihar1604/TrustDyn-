"""Unit tests for BaseAgent interface, mock agent implementations, and AgentFactory."""

import pytest
from app.agents.base import BaseAgent
from app.agents.coding_agent import CodingAgent
from app.agents.data_agent import DataAgent
from app.agents.factory import AgentFactory, AgentResolver
from app.agents.research_agent import ResearchAgent
from app.agents.security_agent import SecurityAgent
from app.agents.verifier_agent import VerifierAgent
from app.core.exceptions import ValidationException


@pytest.mark.asyncio
async def test_research_agent_execution():
    """Test ResearchAgent mock task execution and telemetry."""
    agent = ResearchAgent(agent_id="test-research", name="ResearchAgent-01")
    assert agent.agent_type == "research"
    assert "web_search" in agent.get_capabilities()

    task = {"id": "task-001", "query": "Distributed Consensus in Multi-Agent Systems"}
    result = await agent.execute(task)

    assert result["status"] == "success"
    assert result["agent"] == "ResearchAgent-01"
    assert result["agent_type"] == "research"
    assert "findings" in result["result"]
    assert result["execution_time_ms"] > 0


@pytest.mark.asyncio
async def test_coding_agent_execution():
    """Test CodingAgent mock code generation task execution."""
    agent = CodingAgent(agent_id="test-coding", name="CodingAgent-01")
    assert agent.agent_type == "coding"
    assert "code_generation" in agent.get_capabilities()

    task = {
        "id": "task-002",
        "specification": "Binary Search Algorithm",
        "language": "python",
    }
    result = await agent.execute(task)

    assert result["status"] == "success"
    assert result["agent"] == "CodingAgent-01"
    assert result["result"]["language"] == "python"
    assert "def execute_task()" in result["result"]["code"]
    assert result["result"]["syntax_valid"] is True


@pytest.mark.asyncio
async def test_data_agent_execution():
    """Test DataAgent mock analysis task execution."""
    agent = DataAgent(agent_id="test-data", name="DataAgent-01")
    assert agent.agent_type == "data"
    assert "data_analysis" in agent.get_capabilities()

    task = {"id": "task-003", "dataset": "server_latency_logs"}
    result = await agent.execute(task)

    assert result["status"] == "success"
    assert result["agent"] == "DataAgent-01"
    assert "metrics" in result["result"]
    assert result["result"]["visualization_ready"] is True


@pytest.mark.asyncio
async def test_verifier_agent_execution():
    """Test VerifierAgent mock output verification task execution."""
    agent = VerifierAgent(agent_id="test-verifier", name="VerifierAgent-01")
    assert agent.agent_type == "verifier"
    assert "verification" in agent.get_capabilities()

    task = {"id": "task-004", "target_output": "candidate_llm_response"}
    result = await agent.execute(task)

    assert result["status"] == "success"
    assert result["agent"] == "VerifierAgent-01"
    assert result["result"]["verified"] is True
    assert result["result"]["confidence_score"] > 0.9


@pytest.mark.asyncio
async def test_security_agent_execution():
    """Test SecurityAgent mock threat detection task execution."""
    agent = SecurityAgent(agent_id="test-security", name="SecurityAgent-01")
    assert agent.agent_type == "security"
    assert "threat_detection" in agent.get_capabilities()

    task = {"id": "task-005", "payload": "SELECT * FROM users;"}
    result = await agent.execute(task)

    assert result["status"] == "success"
    assert result["agent"] == "SecurityAgent-01"
    assert result["result"]["safe"] is True
    assert "audit" in result["result"]


@pytest.mark.asyncio
async def test_base_agent_health_check_and_metadata():
    """Test BaseAgent health_check diagnostic and metadata helpers."""
    agent = ResearchAgent(
        agent_id="r-101",
        name="AcademicBot",
        provider="groq",
        model_name="llama-3.3-70b",
    )
    health = await agent.health_check()
    assert health["status"] == "healthy"
    assert health["provider"] == "groq"
    assert health["model_name"] == "llama-3.3-70b"

    meta = agent.get_metadata()
    assert meta["agent_id"] == "r-101"
    assert meta["name"] == "AcademicBot"


def test_agent_factory_resolution_and_instantiation():
    """Test AgentFactory dynamic type resolution and object creation."""
    supported_types = AgentFactory.list_supported_types()
    assert "research" in supported_types
    assert "coding" in supported_types
    assert "data" in supported_types
    assert "verifier" in supported_types
    assert "security" in supported_types

    # Instantiate CodingAgent
    coding_bot = AgentFactory.create_agent_instance(
        agent_type="coding",
        agent_id="factory-code-1",
        name="FactoryCoder",
        provider="openai",
        model_name="gpt-4o",
    )
    assert isinstance(coding_bot, CodingAgent)
    assert isinstance(coding_bot, BaseAgent)
    assert coding_bot.provider == "openai"
    assert coding_bot.model_name == "gpt-4o"

    # Instantiate VerifierAgent using AgentResolver alias
    verifier_bot = AgentResolver.create_agent_instance(
        agent_type="verifier",
        agent_id="factory-ver-1",
        name="FactoryVerifier",
    )
    assert isinstance(verifier_bot, VerifierAgent)

    # Test unregistered agent type raises ValidationException
    with pytest.raises(ValidationException) as exc_info:
        AgentFactory.create_agent_instance(
            agent_type="unknown_quantum_agent",
            agent_id="err-1",
            name="ErrBot",
        )
    assert "No agent implementation registered" in str(exc_info.value)
