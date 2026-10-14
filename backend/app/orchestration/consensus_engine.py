"""Multi-Agent Consensus, Cross-Verification, and Byzantine Fault Tolerance Engine."""

import logging
from typing import Any, Dict, List, Set

from app.models.consensus import ConsensusProtocol, ConsensusStatus
from app.schemas.consensus import ConsensusVotePayload

logger = logging.getLogger("trust_orchestrator.consensus_engine")


class ConsensusEngine:
    """Core algorithmic engine evaluating multi-agent consensus, pairwise agreement, and Byzantine dissenters."""

    @staticmethod
    def calculate_trust_weights(
        candidate_votes: List[ConsensusVotePayload],
        agent_trust_scores: Dict[str, float],
    ) -> Dict[str, float]:
        """Compute normalized trust weights across committee members.

        Formula:
            w_i = (T_i + epsilon) / sum_j(T_j + epsilon)
        """
        epsilon = 1e-4
        raw_weights = {}
        for vote in candidate_votes:
            t = agent_trust_scores.get(vote.agent_id, 0.5)
            # Bound trust score
            t_clamped = max(0.01, min(1.0, float(t)))
            raw_weights[vote.agent_id] = t_clamped + epsilon

        total_weight = sum(raw_weights.values())
        return {agent_id: round(w / total_weight, 4) for agent_id, w in raw_weights.items()}

    @staticmethod
    def _compute_payload_similarity(payload_a: Dict[str, Any], payload_b: Dict[str, Any]) -> float:
        """Compute structural and content similarity between two output payloads [0.0, 1.0]."""
        if not payload_a and not payload_b:
            return 1.0
        if not payload_a or not payload_b:
            return 0.2

        keys_a: Set[str] = set(payload_a.keys())
        keys_b: Set[str] = set(payload_b.keys())

        # 1. Jaccard similarity of keys
        union_keys = keys_a.union(keys_b)
        intersection_keys = keys_a.intersection(keys_b)
        key_sim = len(intersection_keys) / len(union_keys) if union_keys else 1.0

        # 2. Value matching on overlapping keys
        matching_values = 0
        for k in intersection_keys:
            val_a = str(payload_a[k]).strip().lower()
            val_b = str(payload_b[k]).strip().lower()
            if val_a == val_b:
                matching_values += 1
            elif val_a in val_b or val_b in val_a:
                matching_values += 0.5

        val_sim = matching_values / len(intersection_keys) if intersection_keys else 1.0

        return round(0.4 * key_sim + 0.6 * val_sim, 4)

    @staticmethod
    def compute_agreement_matrix(
        candidate_votes: List[ConsensusVotePayload],
    ) -> Dict[str, Dict[str, float]]:
        """Compute NxN pairwise agreement matrix A_{ij} across committee outputs."""
        matrix: Dict[str, Dict[str, float]] = {}
        n = len(candidate_votes)

        for i in range(n):
            vote_i = candidate_votes[i]
            matrix[vote_i.agent_id] = {}
            for j in range(n):
                vote_j = candidate_votes[j]
                if i == j:
                    matrix[vote_i.agent_id][vote_j.agent_id] = 1.0
                else:
                    verdict_match = 1.0 if vote_i.verdict.upper() == vote_j.verdict.upper() else 0.0
                    payload_sim = ConsensusEngine._compute_payload_similarity(
                        vote_i.output_payload, vote_j.output_payload
                    )
                    agreement = 0.65 * verdict_match + 0.35 * payload_sim
                    matrix[vote_i.agent_id][vote_j.agent_id] = round(agreement, 4)

        return matrix

    @staticmethod
    def evaluate_consensus(
        candidate_votes: List[ConsensusVotePayload],
        agent_trust_scores: Dict[str, float],
        protocol: ConsensusProtocol = ConsensusProtocol.TRUST_WEIGHTED,
        threshold: float = 0.60,
        byzantine_deviation_threshold: float = 0.50,
    ) -> Dict[str, Any]:
        """Evaluate multi-agent consensus, identify Byzantine dissenters, and compute trust adjustments.

        Returns:
            Dictionary containing:
                - consensus_reached: bool
                - consensus_score: float
                - winning_verdict: Optional[str]
                - status: ConsensusStatus
                - synthesized_output: Dict[str, Any]
                - byzantine_agent_ids: List[str]
                - agreement_matrix: Dict[str, Dict[str, float]]
                - vote_assessments: List[Dict[str, Any]]
                - trust_adjustments: Dict[str, float]
        """
        total_participants = len(candidate_votes)
        if total_participants == 0:
            return {
                "consensus_reached": False,
                "consensus_score": 0.0,
                "winning_verdict": None,
                "status": ConsensusStatus.FAILED.value,
                "synthesized_output": {},
                "byzantine_agent_ids": [],
                "agreement_matrix": {},
                "vote_assessments": [],
                "trust_adjustments": {},
                "summary": "No participant votes provided for consensus evaluation",
            }

        # 1. Compute trust weights
        trust_weights = ConsensusEngine.calculate_trust_weights(
            candidate_votes=candidate_votes,
            agent_trust_scores=agent_trust_scores,
        )

        # 2. Compute NxN pairwise agreement matrix
        agreement_matrix = ConsensusEngine.compute_agreement_matrix(candidate_votes)

        # 3. Tally votes per verdict according to protocol
        verdict_scores: Dict[str, float] = {}
        for vote in candidate_votes:
            v = vote.verdict.upper()
            w = trust_weights.get(vote.agent_id, 0.0)
            conf = max(0.1, min(1.0, float(vote.confidence)))

            if protocol == ConsensusProtocol.MAJORITY_VOTE:
                verdict_scores[v] = verdict_scores.get(v, 0.0) + (1.0 / total_participants)
            elif protocol == ConsensusProtocol.TRUST_WEIGHTED:
                verdict_scores[v] = verdict_scores.get(v, 0.0) + (w * conf)
            elif protocol == ConsensusProtocol.BYZANTINE_FAULT_TOLERANT:
                verdict_scores[v] = verdict_scores.get(v, 0.0) + w
            elif protocol == ConsensusProtocol.UNANIMOUS:
                verdict_scores[v] = verdict_scores.get(v, 0.0) + (1.0 / total_participants)

        # Normalize verdict scores if protocol is TRUST_WEIGHTED
        if protocol == ConsensusProtocol.TRUST_WEIGHTED and verdict_scores:
            tot_v = sum(verdict_scores.values())
            if tot_v > 0:
                verdict_scores = {k: round(v / tot_v, 4) for k, v in verdict_scores.items()}

        # 4. Determine winning verdict
        winning_verdict = max(verdict_scores.keys(), key=lambda k: verdict_scores[k]) if verdict_scores else None
        top_score = verdict_scores.get(winning_verdict, 0.0) if winning_verdict else 0.0

        # Protocol threshold adjustments
        req_threshold = threshold
        if protocol == ConsensusProtocol.BYZANTINE_FAULT_TOLERANT:
            req_threshold = max(threshold, 2.0 / 3.0)  # Standard BFT 2/3 supermajority
        elif protocol == ConsensusProtocol.UNANIMOUS:
            req_threshold = 1.0

        consensus_reached = bool(top_score >= req_threshold)
        status = (
            ConsensusStatus.COMPLETED.value
            if consensus_reached
            else (ConsensusStatus.DEADLOCK.value if len(verdict_scores) > 1 else ConsensusStatus.FAILED.value)
        )

        # 5. Byzantine Outlier & Deviation Detection
        byzantine_agent_ids: List[str] = []
        vote_assessments = []
        trust_adjustments: Dict[str, float] = {}

        for vote in candidate_votes:
            agent_id = vote.agent_id
            w = trust_weights.get(agent_id, 0.0)
            peer_weights_sum = 0.0
            peer_agreement_sum = 0.0

            # Calculate weighted average similarity to peers
            for other_vote in candidate_votes:
                if other_vote.agent_id != agent_id:
                    other_w = trust_weights.get(other_vote.agent_id, 0.0)
                    sim = agreement_matrix.get(agent_id, {}).get(other_vote.agent_id, 0.5)
                    peer_agreement_sum += other_w * sim
                    peer_weights_sum += other_w

            peer_agreement = peer_agreement_sum / peer_weights_sum if peer_weights_sum > 0 else 1.0
            deviation = round(1.0 - peer_agreement, 4)

            # Check if dissenter matches consensus
            verdict_matches = bool(winning_verdict and vote.verdict.upper() == winning_verdict)
            is_byzantine = bool(not verdict_matches and deviation >= byzantine_deviation_threshold)

            if is_byzantine:
                byzantine_agent_ids.append(agent_id)

            # Compute closed-loop trust adjustments
            current_t = agent_trust_scores.get(agent_id, 0.5)
            if is_byzantine:
                # Heavy penalty for malicious/adversarial deviation: -0.15 * dev * T
                delta_t = -round(0.15 * deviation * current_t, 4)
            elif verdict_matches and consensus_reached:
                # Reward for consensus agreement: +0.05 * (1 - dev) * (1 - T)
                delta_t = round(0.05 * (1.0 - deviation) * (1.0 - current_t), 4)
            else:
                # Moderate deduction for honest minority dissent
                delta_t = -round(0.02 * deviation, 4)

            trust_adjustments[agent_id] = delta_t

            vote_assessments.append(
                {
                    "agent_id": agent_id,
                    "verdict": vote.verdict,
                    "confidence": vote.confidence,
                    "trust_weight": w,
                    "similarity_to_consensus": round(peer_agreement, 4),
                    "is_byzantine": is_byzantine,
                    "output_payload": vote.output_payload,
                    "trust_delta": delta_t,
                }
            )

        # 6. Synthesize verified output
        synthesized_output: Dict[str, Any] = {}
        if consensus_reached:
            # Pick the output payload from the highest-trust agreeing agent
            agreeing_votes = [v for v in candidate_votes if v.verdict.upper() == winning_verdict]
            best_vote = max(
                agreeing_votes,
                key=lambda v: (agent_trust_scores.get(v.agent_id, 0.5), v.confidence),
            )
            synthesized_output = dict(best_vote.output_payload)
            synthesized_output["_consensus_metadata"] = {
                "verdict": winning_verdict,
                "score": top_score,
                "protocol": protocol.value,
                "participants": total_participants,
                "byzantine_agents_detected": len(byzantine_agent_ids),
                "synthesized_from_agent": best_vote.agent_id,
            }
        else:
            synthesized_output = {
                "error": (
                    f"Consensus failed: top score {top_score:.3f} did not reach required threshold {req_threshold:.3f}"
                ),
                "protocol": protocol.value,
                "verdict_scores": verdict_scores,
            }

        summary = (
            f"Consensus evaluation complete ({protocol.value}): "
            f"{'REACHED' if consensus_reached else 'FAILED'} (score={top_score:.3f}, threshold={req_threshold:.3f}). "
            f"Winning verdict: '{winning_verdict}'. "
            f"Participants: {total_participants}, Byzantine dissenters: {len(byzantine_agent_ids)}."
        )

        return {
            "consensus_reached": consensus_reached,
            "consensus_score": round(top_score, 4),
            "winning_verdict": winning_verdict,
            "threshold": round(req_threshold, 4),
            "status": status,
            "synthesized_output": synthesized_output,
            "byzantine_agent_ids": byzantine_agent_ids,
            "agreement_matrix": agreement_matrix,
            "vote_assessments": vote_assessments,
            "trust_adjustments": trust_adjustments,
            "summary": summary,
        }
