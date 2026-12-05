"""Unit tests for backend/runtime.py and backend/source_executor.py (Milestone 2)."""

from __future__ import annotations

from pathlib import Path

from runtime import FactEvidence, SeekRuntime, compute_decision_confidence, run_seek_program

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


def test_confidence_formula_minimum_reliability_and_missing_facts() -> None:
    required = ["IncidentLocation", "Severity", "RoadAccessibility"]

    # Missing facts must yield 0.0 decision confidence (never treated as reliable evidence)
    partial_evidence = {
        "IncidentLocation": FactEvidence("IncidentLocation", "Exit 14", "CameraScan", 0.95),
        "RoadAccessibility": FactEvidence("RoadAccessibility", "Open", "TrafficAPI", 0.90),
    }
    conf, acquired_min, cov = compute_decision_confidence(required, partial_evidence)
    assert conf == 0.0
    assert acquired_min == 0.90
    assert abs(cov - (2 / 3)) < 1e-5

    # Full evidence must use strict minimum reliability, never average (avg would be 0.9467)
    full_evidence = {
        **partial_evidence,
        "Severity": FactEvidence("Severity", "High", "Operator", 0.99),
    }
    conf_full, acquired_min_full, cov_full = compute_decision_confidence(
        required, full_evidence
    )
    assert conf_full == 0.90
    assert acquired_min_full == 0.90
    assert cov_full == 1.0


def test_emergency_response_defers_due_to_budget_exhaustion() -> None:
    source = (EXAMPLES_DIR / "emergency_response.seek").read_text(encoding="utf-8")
    result = run_seek_program(source)

    assert result["valid"] is True
    assert result["execution_status"] == "completed"
    assert result["final_outcome"] == "DEFERRED"
    assert result["fallback_action"] == "DEFER_TO_HUMAN"
    assert result["selected_sources"] == ["CameraScan", "TrafficAPI"]
    assert result["missing_facts"] == ["Severity"]
    assert result["decision_confidence"] == 0.0
    assert result["acquired_evidence_min_reliability"] == 0.90
    assert result["budget"]["spent"] == 7.0
    assert result["budget"]["remaining"] == 5.0
    assert result["deadline"]["elapsed_seconds"] == 6.0
    assert result["deadline"]["remaining_seconds"] == 24.0
    assert len(result["execution_trace"]) >= 5


def test_emergency_response_competing_sources_settles() -> None:
    source = (EXAMPLES_DIR / "emergency_response_settled.seek").read_text(encoding="utf-8")
    result = run_seek_program(source)

    assert result["valid"] is True
    assert result["final_outcome"] == "SETTLED"
    assert result["fallback_action"] is None
    assert result["selected_sources"] == ["CameraScan", "DispatchRelay", "TrafficAPI"]
    assert result["missing_facts"] == []
    assert result["decision_confidence"] == 0.90
    assert result["budget"]["spent"] == 11.0
    assert result["budget"]["remaining"] == 4.0
    assert result["deadline"]["elapsed_seconds"] == 9.0
    assert result["deadline"]["remaining_seconds"] == 11.0
    assert set(result["acquired_knowledge"].keys()) == {
        "IncidentLocation",
        "Severity",
        "RoadAccessibility",
    }


def test_clinical_triage_settles_with_compound_condition() -> None:
    source = (EXAMPLES_DIR / "clinical_triage.seek").read_text(encoding="utf-8")
    result = run_seek_program(source)

    assert result["valid"] is True
    assert result["final_outcome"] == "SETTLED"
    assert result["decision_confidence"] == 0.92
    assert result["information_coverage"] == 1.0
    assert result["budget"]["spent"] == 5.5
    assert result["deadline"]["elapsed_seconds"] == 10.0


def test_never_settles_while_required_facts_missing_even_if_threshold_is_zero() -> None:
    program = """
DECISION MissingFactGuard

GOAL:
    Ensure missing facts block settlement

NEED:
    IncidentLocation
    Severity

SOURCE CameraScan:
    PROVIDES IncidentLocation
    COST 5
    RELIABILITY 0.95
    DURATION 4 seconds

BUDGET:
    10

DEADLINE:
    20 seconds

SETTLE WHEN:
    DECISION_CONFIDENCE >= 0.0

OTHERWISE:
    DEFER_TO_HUMAN
"""
    result = run_seek_program(program)
    assert result["valid"] is True
    assert result["final_outcome"] == "DEFERRED"
    assert result["fallback_action"] == "DEFER_TO_HUMAN"
    assert result["missing_facts"] == ["Severity"]
    assert result["decision_confidence"] == 0.0


def test_source_failure_triggers_replanning_and_fallback_source_settles() -> None:
    source = (EXAMPLES_DIR / "emergency_response_settled.seek").read_text(encoding="utf-8")
    # Simulate DispatchRelay failing; runtime must replan in Cycle 2 and pick Operator (cost 8, rel 0.99)
    # Budget check: CameraScan (5) + TrafficAPI (2) + DispatchRelay failed (0 cost, 3s) = 7 spent, 8 remaining -> Operator (8) fits!
    result = run_seek_program(
        source,
        fixture_overrides={
            "DispatchRelay": {
                "should_fail": True,
                "error": "Simulated dispatch relay timeout",
                "duration_seconds": 3.0,
            }
        },
    )

    assert result["valid"] is True
    assert result["final_outcome"] == "SETTLED"
    assert result["cycles_executed"] == 2
    assert "DispatchRelay" in result["selected_sources"]
    assert "Operator" in result["selected_sources"]
    assert result["decision_confidence"] == 0.90
    assert result["budget"]["spent"] == 15.0
    assert result["budget"]["remaining"] == 0.0


def test_source_failure_with_no_alternative_defers() -> None:
    program = """
DECISION NoBackupFailure

GOAL:
    Test deferral when sole source fails

NEED:
    IncidentLocation

SOURCE CameraScan:
    PROVIDES IncidentLocation
    COST 5
    RELIABILITY 0.95
    DURATION 4 seconds

BUDGET:
    10

DEADLINE:
    20 seconds

SETTLE WHEN:
    DECISION_CONFIDENCE >= 0.90

OTHERWISE:
    ESCALATE
"""
    result = run_seek_program(
        program,
        fixture_overrides={
            "CameraScan": {
                "should_fail": True,
                "error": "Camera offline",
            }
        },
    )
    assert result["valid"] is True
    assert result["final_outcome"] == "DEFERRED"
    assert result["fallback_action"] == "ESCALATE"
    assert result["missing_facts"] == ["IncidentLocation"]
    assert result["executed_sources"][0]["status"] == "failed"
    assert result["executed_sources"][0]["error"] == "Camera offline"


def test_unregistered_source_fixture_fails_without_inventing_facts() -> None:
    program = """
DECISION UnregisteredSourceTest

GOAL:
    Verify runtime never invents facts for unconfigured sources

NEED:
    WeatherIndex

SOURCE MysteryAPI:
    PROVIDES WeatherIndex
    COST 2
    RELIABILITY 0.95
    DURATION 1 seconds

BUDGET:
    10

DEADLINE:
    10 seconds

SETTLE WHEN:
    DECISION_CONFIDENCE >= 0.90

OTHERWISE:
    ABORT
"""
    result = run_seek_program(program)
    assert result["valid"] is True
    assert result["final_outcome"] == "DEFERRED"
    assert result["fallback_action"] == "ABORT"
    assert result["acquired_knowledge"] == {}
    assert result["executed_sources"][0]["status"] == "failed"
    assert "No simulated test fixture" in result["executed_sources"][0]["error"]


def test_deadline_exhaustion_defers() -> None:
    program = """
DECISION TightDeadline

GOAL:
    Test deadline constraint

NEED:
    IncidentLocation
    Severity

SOURCE CameraScan:
    PROVIDES IncidentLocation
    COST 2
    RELIABILITY 0.95
    DURATION 6 seconds

SOURCE Operator:
    PROVIDES Severity
    COST 2
    RELIABILITY 0.99
    DURATION 6 seconds

BUDGET:
    20

DEADLINE:
    10 seconds

SETTLE WHEN:
    DECISION_CONFIDENCE >= 0.90

OTHERWISE:
    DEFER_TO_HUMAN
"""
    result = run_seek_program(program)
    assert result["valid"] is True
    assert result["final_outcome"] == "DEFERRED"
    assert result["fallback_action"] == "DEFER_TO_HUMAN"
    assert result["selected_sources"] == ["Operator"]  # Higher reliability (0.99 > 0.95) for 1-fact coverage
    assert result["missing_facts"] == ["IncidentLocation"]
    assert result["deadline"]["elapsed_seconds"] == 6.0
    assert result["deadline"]["remaining_seconds"] == 4.0


def test_low_confidence_below_threshold_defers_even_when_all_facts_acquired() -> None:
    program = """
DECISION LowReliabilityDefer

GOAL:
    Verify confidence threshold enforcement

NEED:
    RoadAccessibility

SOURCE TrafficAPI:
    PROVIDES RoadAccessibility
    COST 2
    RELIABILITY 0.80
    DURATION 2 seconds

BUDGET:
    10

DEADLINE:
    15 seconds

SETTLE WHEN:
    DECISION_CONFIDENCE >= 0.90

OTHERWISE:
    DEFER_TO_HUMAN
"""
    result = run_seek_program(program)
    assert result["valid"] is True
    assert result["final_outcome"] == "DEFERRED"
    assert result["fallback_action"] == "DEFER_TO_HUMAN"
    assert result["missing_facts"] == []
    assert result["decision_confidence"] == 0.80


def test_backward_compatible_stage1_program_without_duration_runs() -> None:
    legacy_program = """
DECISION LegacyNoDuration

GOAL:
    Execute Stage 1 SEEK program without DURATION fields

NEED:
    IncidentLocation

SOURCE CameraScan:
    PROVIDES IncidentLocation
    COST 5
    RELIABILITY 0.95

BUDGET:
    10

DEADLINE:
    30 seconds

SETTLE WHEN:
    DECISION_CONFIDENCE >= 0.90

OTHERWISE:
    DEFER_TO_HUMAN
"""
    result = run_seek_program(legacy_program)
    assert result["valid"] is True
    assert result["final_outcome"] == "SETTLED"
    assert result["decision_confidence"] == 0.95
    assert result["deadline"]["elapsed_seconds"] == 0.0


def test_deterministic_repeated_runs_produce_identical_execution_results() -> None:
    source = (EXAMPLES_DIR / "emergency_response_settled.seek").read_text(encoding="utf-8")
    runtime = SeekRuntime()

    runs = [runtime.run_source(source) for _ in range(5)]
    for run in runs[1:]:
        # Compare every deterministic field (excluding wall-clock duration_ms)
        r0 = {k: v for k, v in runs[0].items() if k != "duration_ms"}
        rn = {k: v for k, v in run.items() if k != "duration_ms"}
        assert rn == r0
