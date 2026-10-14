"""Idempotent database seeding script for benchmark AI agent profiles."""

import os
import sys

# Ensure backend root is on sys.path
backend_path = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", "backend"))
if backend_path not in sys.path:
    sys.path.insert(0, backend_path)

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.logging import logger, setup_logging  # noqa: E402
from app.models.agent import AgentAvailability  # noqa: E402
from app.models.agent import (  # noqa: E402
    Agent,
    AgentSecurityStatus,
    AgentStatus,
)

BENCHMARK_AGENTS = [
    {
        "name": "ResearchAgent",
        "description": "Specialized in academic literature review, web search synthesis, and citation extraction.",
        "agent_type": "research",
        "capabilities": ["research", "web_search", "summarization"],
        "provider": "mock",
        "model_name": "mock-research-model",
        "trust_score": 0.85,
        "status": AgentStatus.ACTIVE.value,
        "availability": AgentAvailability.AVAILABLE.value,
        "security_status": AgentSecurityStatus.TRUSTED.value,
    },
    {
        "name": "CodingAgent",
        "description": "Specialized in algorithmic design, code generation, debugging, and refactoring.",
        "agent_type": "coding",
        "capabilities": ["coding", "debugging", "code_generation"],
        "provider": "mock",
        "model_name": "mock-coding-model",
        "trust_score": 0.82,
        "status": AgentStatus.ACTIVE.value,
        "availability": AgentAvailability.AVAILABLE.value,
        "security_status": AgentSecurityStatus.NORMAL.value,
    },
    {
        "name": "DataAgent",
        "description": "Specialized in statistical analysis, data cleaning, ETL pipelines, and metric visualization.",
        "agent_type": "data",
        "capabilities": ["data_analysis", "statistics", "visualization"],
        "provider": "mock",
        "model_name": "mock-data-model",
        "trust_score": 0.88,
        "status": AgentStatus.ACTIVE.value,
        "availability": AgentAvailability.AVAILABLE.value,
        "security_status": AgentSecurityStatus.NORMAL.value,
    },
    {
        "name": "VerifierAgent",
        "description": "Specialized in formal logic verification, factual cross-validation, and quality assurance.",
        "agent_type": "verifier",
        "capabilities": ["verification", "fact_checking", "quality_assurance"],
        "provider": "mock",
        "model_name": "mock-verifier-model",
        "trust_score": 0.93,
        "status": AgentStatus.ACTIVE.value,
        "availability": AgentAvailability.AVAILABLE.value,
        "security_status": AgentSecurityStatus.TRUSTED.value,
    },
    {
        "name": "SecurityAgent",
        "description": "Specialized in prompt injection screening, tool permission auditing, and risk analysis.",
        "agent_type": "security",
        "capabilities": ["security_analysis", "threat_detection", "risk_analysis"],
        "provider": "mock",
        "model_name": "mock-security-model",
        "trust_score": 0.95,
        "status": AgentStatus.ACTIVE.value,
        "availability": AgentAvailability.AVAILABLE.value,
        "security_status": AgentSecurityStatus.TRUSTED.value,
    },
]


def seed_agents() -> int:
    """Seed benchmark agents into the database idempotently."""
    setup_logging()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    seeded_count = 0

    try:
        logger.info("Seeding benchmark agents into the Agent Registry...")
        for agent_data in BENCHMARK_AGENTS:
            existing = db.query(Agent).filter(Agent.name == agent_data["name"]).first()
            if existing:
                # Update attributes to ensure consistency
                for key, val in agent_data.items():
                    setattr(existing, key, val)
                logger.info("Agent '%s' already exists (updated/verified)", existing.name)
            else:
                new_agent = Agent(**agent_data)
                db.add(new_agent)
                seeded_count += 1
                logger.info("Registered new benchmark agent: '%s'", agent_data["name"])

        db.commit()
        logger.info("Agent seeding complete. Total processed: %d", len(BENCHMARK_AGENTS))
        return len(BENCHMARK_AGENTS)
    except Exception as exc:
        db.rollback()
        logger.exception("Failed to seed agents: %s", exc)
        raise
    finally:
        db.close()


if __name__ == "__main__":
    count = seed_agents()
    print(f"Successfully processed {count} benchmark agents in the registry.")
