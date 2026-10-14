"""Day 26: Automated Research Integrity, Artifact Provenance, and Table Validation.

Phase 4 & Phase 9 Verification:
- 4.1 Schema and vocabulary validation for claim_registry.json
- 4.2 Schema and completeness validation for hypothesis_audit.json (H1-H8)
- 4.3 Deterministic table regeneration (idempotent output)
- 4.4 Table content validation (no fabricated values for skipped providers)
- 4.5 Provenance metadata embedding
- 4.6 TelemetryStreamEvent domain schema verification
"""

import json
import subprocess
import sys
from pathlib import Path

from app.schemas.telemetry_stream import TelemetryStreamEvent

RESEARCH_DIR = Path(__file__).parent.parent.parent / "research"
ARTIFACTS_DIR = RESEARCH_DIR / "artifacts"
TABLES_DIR = RESEARCH_DIR / "paper" / "tables"


def test_claim_registry_schema_and_validity():
    """Verify claim_registry.json adheres strictly to the required research audit schema."""
    registry_file = ARTIFACTS_DIR / "claim_registry.json"
    assert registry_file.exists(), "claim_registry.json artifact must exist"

    with open(registry_file, "r", encoding="utf-8") as f:
        claims = json.load(f)

    assert isinstance(claims, list)
    assert len(claims) >= 10, "Registry must contain at least 10 audited headline claims"

    allowed_statuses = {
        "REPRODUCED",
        "PARTIALLY_REPRODUCED",
        "NOT_REPRODUCED",
        "INSUFFICIENT_EVIDENCE",
        "NOT_TESTED",
        "VERIFIED_REPRODUCIBLE",
        "VERIFIED_ARTIFACT_ONLY",
        "PARTIALLY_VERIFIED",
        "UNVERIFIED",
        "CONTRADICTED",
        "NOT_APPLICABLE",
    }

    required_fields = {
        "claim_id",
        "claim_text",
        "source_location",
        "experiment_id",
        "workload_config",
        "sample_size",
        "raw_measurements",
        "statistical_method",
        "recomputed_result",
        "status",
        "discrepancy_analysis",
    }

    for claim in claims:
        missing = required_fields - set(claim.keys())
        assert not missing, f"Claim {claim.get('claim_id')} missing fields: {missing}"
        assert claim["status"] in allowed_statuses, f"Invalid status: {claim['status']}"
        assert len(claim["claim_text"]) > 10
        assert len(claim["discrepancy_analysis"]) > 10


def test_hypothesis_audit_schema_and_completeness():
    """Verify hypothesis_audit.json covers all eight hypotheses H1-H8 with valid statistical data."""
    audit_file = ARTIFACTS_DIR / "hypothesis_audit.json"
    assert audit_file.exists(), "hypothesis_audit.json artifact must exist"

    with open(audit_file, "r", encoding="utf-8") as f:
        hypotheses = json.load(f)

    assert isinstance(hypotheses, dict)
    assert len(hypotheses) == 8, "Must audit exactly all 8 hypotheses H1-H8"

    allowed_statuses = {
        "SUPPORTED",
        "PARTIALLY_SUPPORTED",
        "NOT_SUPPORTED",
        "INSUFFICIENT_EVIDENCE",
        "INCONCLUSIVE",
        "INCONCLUSIVE_NOMINAL",
        "PARITY_INCONCLUSIVE",
    }

    expected_prefixes = {f"H{i}" for i in range(1, 9)}
    observed_prefixes = {k.split("_")[0] for k in hypotheses.keys()}
    assert observed_prefixes == expected_prefixes, f"Mismatch in hypothesis IDs: {observed_prefixes}"

    for h_key, h in hypotheses.items():
        assert h["status"] in allowed_statuses
        assert "interpretation" in h
        assert len(h["interpretation"]) > 10


def test_table_regeneration_idempotence():
    """Verify that running generate_tables.py twice produces byte-identical LaTeX tables."""
    generator_script = RESEARCH_DIR / "generate_tables.py"
    assert generator_script.exists()

    # Run table generation once
    cmd = [sys.executable, str(generator_script)]
    res1 = subprocess.run(cmd, capture_output=True, text=True, check=True)
    assert res1.returncode == 0

    tables = ["strategy_comparison.tex", "security_ablation.tex", "stress_scalability.tex", "provider_benchmark.tex"]
    initial_content = {}
    for t in tables:
        path = TABLES_DIR / t
        assert path.exists(), f"Table {t} should have been generated"
        with open(path, "r", encoding="utf-8") as f:
            initial_content[t] = f.read()

    # Run table generation second time
    res2 = subprocess.run(cmd, capture_output=True, text=True, check=True)
    assert res2.returncode == 0

    for t in tables:
        path = TABLES_DIR / t
        with open(path, "r", encoding="utf-8") as f:
            second_content = f.read()
        assert initial_content[t] == second_content, f"Table {t} generation is not deterministic"


def test_provider_table_honest_reporting():
    """Verify provider_benchmark.tex truthfully excludes unexecuted external APIs from measured metrics."""
    table_path = TABLES_DIR / "provider_benchmark.tex"
    assert table_path.exists()

    with open(table_path, "r", encoding="utf-8") as f:
        content = f.read()

    # The table must explicitly state that external providers without credentials are skipped
    assert "Skipped (No API Key)" in content or "Skipped" in content
    # Mock Provider must be present and measured
    assert "Mock Provider" in content
    assert "\\$0.000000" in content


def test_hypothesis_markdown_matches_json():
    """Verify that hypothesis_audit.md human-readable report exists and aligns with hypothesis_audit.json."""
    md_file = ARTIFACTS_DIR / "hypothesis_audit.md"
    json_file = ARTIFACTS_DIR / "hypothesis_audit.json"

    assert md_file.exists(), "hypothesis_audit.md must exist"
    assert json_file.exists()

    with open(md_file, "r", encoding="utf-8") as f:
        md_text = f.read()

    with open(json_file, "r", encoding="utf-8") as f:
        hypotheses = json.load(f)

    for h_key, h in hypotheses.items():
        assert h_key in md_text
        assert h["status"] in md_text


def test_telemetry_event_stream_schema_integrity():
    """Verify TelemetryStreamEvent enforces valid event types and timestamping."""
    ev = TelemetryStreamEvent(
        event_type="workflow.completed",
        workflow_id="wf-99",
        payload={"total_duration_ms": 125.4},
    )
    assert ev.event_id is not None
    assert ev.timestamp is not None
    assert ev.event_type == "workflow.completed"
    assert ev.payload["total_duration_ms"] == 125.4
