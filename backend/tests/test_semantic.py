"""Unit tests for backend/semantic.py."""

from __future__ import annotations

from pathlib import Path

from lexer import Lexer
from parser import Parser
from semantic import SemanticAnalyzer

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


def _analyze(source: str):
    tokens, lex_errors = Lexer(source).tokenize()
    assert lex_errors == [], f"Unexpected lexer errors: {lex_errors}"
    program, parse_errors = Parser(tokens).parse()
    assert parse_errors == [], f"Unexpected parse errors: {parse_errors}"
    return SemanticAnalyzer().analyze(program)


def test_semantic_valid_emergency_response() -> None:
    source = (EXAMPLES_DIR / "emergency_response.seek").read_text(encoding="utf-8")
    symbols, diagnostics = _analyze(source)

    assert diagnostics == []
    assert symbols.decision_name == "EmergencyResponse"
    assert symbols.goal == "Select the safest response team"
    assert symbols.need == ["IncidentLocation", "Severity", "RoadAccessibility"]
    assert set(symbols.sources.keys()) == {"CameraScan", "TrafficAPI", "Operator"}
    assert symbols.budget == 12
    assert symbols.deadline == {"duration": 30, "unit": "seconds"}
    assert symbols.otherwise == "DEFER_TO_HUMAN"


def test_semantic_valid_clinical_triage() -> None:
    source = (EXAMPLES_DIR / "clinical_triage.seek").read_text(encoding="utf-8")
    symbols, diagnostics = _analyze(source)

    assert diagnostics == []
    assert symbols.decision_name == "ClinicalTriage"
    assert symbols.otherwise == "ESCALATE"


def test_semantic_detects_all_invalid_semantics_demo_errors() -> None:
    source = (EXAMPLES_DIR / "invalid_semantics.seek").read_text(encoding="utf-8")
    _, diagnostics = _analyze(source)

    errors = [d for d in diagnostics if d.severity == "error"]
    codes = {e.code for e in errors}

    assert "SEM006" in codes  # Duplicate KNOW declaration
    assert "SEM008" in codes  # Duplicate NEED declaration
    assert "SEM009" in codes  # Identifier in both KNOW and NEED
    assert "SEM010" in codes  # Duplicate SOURCE declaration
    assert "SEM017" in codes  # Undefined PROVIDES reference
    assert "SEM018" in codes  # Negative COST
    assert "SEM019" in codes  # RELIABILITY out of [0, 1]
    assert "SEM020" in codes  # Negative BUDGET
    assert "SEM021" in codes  # Non-positive DEADLINE duration
    assert "SEM022" in codes  # Unknown DEADLINE unit
    assert "SEM023" in codes  # Undefined SETTLE WHEN identifier
    assert "SEM027" in codes  # Unknown OTHERWISE directive


def test_semantic_detects_missing_required_sections_and_source_fields() -> None:
    source = (
        "DECISION Incomplete\n\n"
        "NEED:\n"
        "    IncidentLocation\n\n"
        "SOURCE BrokenSource:\n"
        "    PROVIDES IncidentLocation\n"
    )
    _, diagnostics = _analyze(source)
    codes = {d.code for d in diagnostics if d.severity == "error"}

    # Missing GOAL, BUDGET, DEADLINE, SETTLE WHEN, OTHERWISE
    assert "SEM003" in codes
    # Missing COST and RELIABILITY on BrokenSource
    assert "SEM012" in codes
    assert "SEM014" in codes


def test_semantic_detects_confidence_threshold_out_of_range() -> None:
    source = (
        "DECISION BadConfidence\n\n"
        "GOAL:\n    Test confidence range\n\n"
        "NEED:\n    MetricA\n\n"
        "SOURCE SrcA:\n"
        "    PROVIDES MetricA\n"
        "    COST 1\n"
        "    RELIABILITY 0.8\n\n"
        "BUDGET:\n    5\n\n"
        "DEADLINE:\n    10 seconds\n\n"
        "SETTLE WHEN:\n    DECISION_CONFIDENCE >= 1.5\n\n"
        "OTHERWISE:\n    ABORT\n"
    )
    _, diagnostics = _analyze(source)
    assert any(d.code == "SEM025" for d in diagnostics)


def test_semantic_warns_on_uncovered_need() -> None:
    source = (
        "DECISION PartialCoverage\n\n"
        "GOAL:\n    Check uncovered need warning\n\n"
        "NEED:\n"
        "    CoveredItem\n"
        "    UncoveredItem\n\n"
        "SOURCE SrcA:\n"
        "    PROVIDES CoveredItem\n"
        "    COST 2\n"
        "    RELIABILITY 0.9\n\n"
        "BUDGET:\n    10\n\n"
        "DEADLINE:\n    20 seconds\n\n"
        "SETTLE WHEN:\n    DECISION_CONFIDENCE >= 0.85\n\n"
        "OTHERWISE:\n    DEFER_TO_HUMAN\n"
    )
    _, diagnostics = _analyze(source)
    errors = [d for d in diagnostics if d.severity == "error"]
    warnings = [d for d in diagnostics if d.severity == "warning"]

    assert errors == []
    assert len(warnings) == 1
    assert warnings[0].code == "SEM101"
    assert "UncoveredItem" in warnings[0].message


def test_semantic_validates_source_duration_clauses() -> None:
    source = (
        "DECISION BadDuration\n\n"
        "GOAL:\n    Validate duration bounds and units\n\n"
        "NEED:\n    MetricA\n\n"
        "SOURCE SrcA:\n"
        "    PROVIDES MetricA\n"
        "    COST 1\n"
        "    RELIABILITY 0.95\n"
        "    DURATION -3 parsecs\n"
        "    DURATION 2 seconds\n\n"
        "BUDGET:\n    5\n\n"
        "DEADLINE:\n    10 seconds\n\n"
        "SETTLE WHEN:\n    DECISION_CONFIDENCE >= 0.90\n\n"
        "OTHERWISE:\n    ABORT\n"
    )
    _, diagnostics = _analyze(source)
    codes = {d.code for d in diagnostics if d.severity == "error"}
    assert "SEM028" in codes  # Duplicate DURATION
    assert "SEM029" in codes  # Negative DURATION
    assert "SEM030" in codes  # Unknown time unit

