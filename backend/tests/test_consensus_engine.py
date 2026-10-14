"""Unit tests for the Multi-Agent Consensus Engine, Agreement Matrix, and Byzantine Fault Tolerance."""

from app.models.consensus import ConsensusProtocol, ConsensusStatus
from app.orchestration.consensus_engine import ConsensusEngine
from app.schemas.consensus import ConsensusVotePayload


def test_calculate_trust_weights_normalization():
    """Verify trust weights sum to 1.0 and scale with effective trust scores."""
    votes = [
        ConsensusVotePayload(agent_id="agent-1", verdict="APPROVE"),
        ConsensusVotePayload(agent_id="agent-2", verdict="APPROVE"),
        ConsensusVotePayload(agent_id="agent-3", verdict="REJECT"),
    ]
    trust_scores = {"agent-1": 0.90, "agent-2": 0.60, "agent-3": 0.30}

    weights = ConsensusEngine.calculate_trust_weights(votes, trust_scores)
    assert len(weights) == 3
    assert weights["agent-1"] > weights["agent-2"] > weights["agent-3"]
    assert round(sum(weights.values()), 2) == 1.00


def test_pairwise_agreement_matrix():
    """Verify NxN agreement matrix properties: diagonals=1.0, symmetric, and bounded."""
    votes = [
        ConsensusVotePayload(agent_id="a1", verdict="VALID", output_payload={"k": "v1"}),
        ConsensusVotePayload(agent_id="a2", verdict="VALID", output_payload={"k": "v1"}),
        ConsensusVotePayload(agent_id="a3", verdict="INVALID", output_payload={"k": "v2"}),
    ]
    matrix = ConsensusEngine.compute_agreement_matrix(votes)

    assert matrix["a1"]["a1"] == 1.0
    assert matrix["a2"]["a2"] == 1.0
    assert matrix["a3"]["a3"] == 1.0
    # a1 and a2 agree on verdict and payload
    assert matrix["a1"]["a2"] > 0.80
    # a1 and a3 disagree on verdict
    assert matrix["a1"]["a3"] < 0.40


def test_majority_vote_protocol():
    """Verify unweighted majority vote returns expected winner and score."""
    votes = [
        ConsensusVotePayload(agent_id="a1", verdict="APPROVE"),
        ConsensusVotePayload(agent_id="a2", verdict="APPROVE"),
        ConsensusVotePayload(agent_id="a3", verdict="REJECT"),
    ]
    trust_scores = {"a1": 0.40, "a2": 0.40, "a3": 0.90}

    # Majority vote counts agents equally regardless of trust
    result = ConsensusEngine.evaluate_consensus(
        candidate_votes=votes,
        agent_trust_scores=trust_scores,
        protocol=ConsensusProtocol.MAJORITY_VOTE,
        threshold=0.60,
    )
    assert result["consensus_reached"] is True
    assert result["winning_verdict"] == "APPROVE"
    assert round(result["consensus_score"], 2) == round(2 / 3, 2)


def test_trust_weighted_protocol():
    """Verify high-trust minority can overturn low-trust majority under trust-weighted protocol."""
    votes = [
        ConsensusVotePayload(agent_id="low-1", verdict="ALLOW"),
        ConsensusVotePayload(agent_id="low-2", verdict="ALLOW"),
        ConsensusVotePayload(agent_id="high-trust", verdict="BLOCK"),
    ]
    trust_scores = {"low-1": 0.10, "low-2": 0.10, "high-trust": 0.95}

    result = ConsensusEngine.evaluate_consensus(
        candidate_votes=votes,
        agent_trust_scores=trust_scores,
        protocol=ConsensusProtocol.TRUST_WEIGHTED,
        threshold=0.60,
    )
    # High-trust agent carries overwhelming weight > 0.60
    assert result["consensus_reached"] is True
    assert result["winning_verdict"] == "BLOCK"
    assert result["consensus_score"] > 0.70


def test_byzantine_fault_tolerant_protocol_and_outlier_detection():
    """Verify BFT protocol detects Byzantine dissenter with heavy deviation and applies penalty."""
    votes = [
        ConsensusVotePayload(agent_id="honest-1", verdict="CORRECT", output_payload={"flag": True}),
        ConsensusVotePayload(agent_id="honest-2", verdict="CORRECT", output_payload={"flag": True}),
        ConsensusVotePayload(agent_id="honest-3", verdict="CORRECT", output_payload={"flag": True}),
        ConsensusVotePayload(agent_id="malicious-1", verdict="TAMPERED", output_payload={"corrupted": True}),
    ]
    trust_scores = {
        "honest-1": 0.80,
        "honest-2": 0.85,
        "honest-3": 0.75,
        "malicious-1": 0.60,
    }

    result = ConsensusEngine.evaluate_consensus(
        candidate_votes=votes,
        agent_trust_scores=trust_scores,
        protocol=ConsensusProtocol.BYZANTINE_FAULT_TOLERANT,
        threshold=0.66,
        byzantine_deviation_threshold=0.45,
    )
    assert result["consensus_reached"] is True
    assert result["winning_verdict"] == "CORRECT"
    assert "malicious-1" in result["byzantine_agent_ids"]

    # Malicious agent should receive a negative trust adjustment
    adjustments = result["trust_adjustments"]
    assert adjustments["malicious-1"] < 0.0
    assert adjustments["honest-1"] > 0.0


def test_unanimous_protocol_deadlock():
    """Verify UNANIMOUS protocol declares deadlock if a single dissenter exists."""
    votes = [
        ConsensusVotePayload(agent_id="a1", verdict="SAFE"),
        ConsensusVotePayload(agent_id="a2", verdict="SAFE"),
        ConsensusVotePayload(agent_id="a3", verdict="UNSAFE"),
    ]
    trust_scores = {"a1": 0.8, "a2": 0.8, "a3": 0.8}

    result = ConsensusEngine.evaluate_consensus(
        candidate_votes=votes,
        agent_trust_scores=trust_scores,
        protocol=ConsensusProtocol.UNANIMOUS,
    )
    assert result["consensus_reached"] is False
    assert result["status"] == ConsensusStatus.DEADLOCK.value
