"""Unit tests for isolated FailureInjector in benchmark experiments."""

from app.orchestration.failure_injector import FailureInjectionConfig, FailureInjector


def test_failure_injector_deterministic_agent_id():
    """Verify targeted agent fails deterministically when configured in fail_agent_ids."""
    cfg = FailureInjectionConfig(fail_agent_ids=["target-bad-agent"])
    injector = FailureInjector(config=cfg)

    should_fail, f_type, msg = injector.evaluate_fault_injection("target-bad-agent")
    assert should_fail is True
    assert f_type == "AGENT_FAILURE"
    assert "target-bad-agent" in msg

    # Non-target agent should not fail
    should_fail_normal, _, _ = injector.evaluate_fault_injection("good-agent")
    assert should_fail_normal is False


def test_failure_injector_stochastic_faults():
    """Verify stochastic probabilities trigger corresponding fault types."""
    # 100% failure rate
    cfg_fail = FailureInjectionConfig(failure_probability=1.0)
    inj_fail = FailureInjector(config=cfg_fail)
    should_f, f_type, _ = inj_fail.evaluate_fault_injection("agent-x")
    assert should_f is True and f_type == "AGENT_FAILURE"

    # 100% timeout rate
    cfg_to = FailureInjectionConfig(timeout_probability=1.0)
    inj_to = FailureInjector(config=cfg_to)
    should_to, to_type, _ = inj_to.evaluate_fault_injection("agent-x")
    assert should_to is True and to_type == "TIMEOUT"

    # 100% security violation rate
    cfg_sec = FailureInjectionConfig(security_violation_probability=1.0)
    inj_sec = FailureInjector(config=cfg_sec)
    should_sec, sec_type, _ = inj_sec.evaluate_fault_injection("agent-x")
    assert should_sec is True and sec_type == "SECURITY_VIOLATION"


def test_failure_injector_latency_simulation():
    """Verify latency calculation applies baseline, degradation, and seed determinism."""
    cfg = FailureInjectionConfig(
        simulated_latency_ms=100.0,
        degraded_agent_ids=["agent-slow"],
        random_seed=42,
    )
    injector = FailureInjector(config=cfg)

    # Normal agent: ~100ms + small jitter
    lat_normal = injector.compute_simulated_latency("agent-fast")
    assert 100.0 <= lat_normal <= 125.0

    # Degraded agent: base + 350ms penalty + jitter
    lat_degraded = injector.compute_simulated_latency("agent-slow")
    assert 450.0 <= lat_degraded <= 480.0


def test_failure_injector_reproducibility():
    """Verify identical random seed produces reproducible stochastic fault sequences."""
    cfg1 = FailureInjectionConfig(failure_probability=0.5, random_seed=777)
    cfg2 = FailureInjectionConfig(failure_probability=0.5, random_seed=777)

    inj1 = FailureInjector(cfg1)
    inj2 = FailureInjector(cfg2)

    seq1 = [inj1.evaluate_fault_injection("a")[0] for _ in range(20)]
    seq2 = [inj2.evaluate_fault_injection("a")[0] for _ in range(20)]

    assert seq1 == seq2
