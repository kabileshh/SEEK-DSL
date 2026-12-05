"""Unit tests for backend/parser.py and backend/ast_nodes.py."""

from __future__ import annotations

from pathlib import Path

from ast_nodes import (
    BudgetSectionNode,
    ComparisonExprNode,
    CostClauseNode,
    DeadlineSectionNode,
    GoalSectionNode,
    KnowSectionNode,
    LogicalExprNode,
    NeedSectionNode,
    OtherwiseSectionNode,
    ProvidesClauseNode,
    ReliabilityClauseNode,
    SettleWhenSectionNode,
    SourceSectionNode,
)
from lexer import Lexer
from parser import Parser

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


def _parse(source: str):
    tokens, lex_errors = Lexer(source).tokenize()
    assert lex_errors == [], f"Unexpected lexer errors: {lex_errors}"
    return Parser(tokens).parse()


def test_parse_emergency_response_ast_structure() -> None:
    source = (EXAMPLES_DIR / "emergency_response.seek").read_text(encoding="utf-8")
    program, errors = _parse(source)

    assert errors == []
    assert program is not None
    assert program.decision is not None
    assert program.decision.name.name == "EmergencyResponse"

    sections = program.decision.sections
    assert len(sections) == 10

    assert isinstance(sections[0], GoalSectionNode)
    assert sections[0].description == "Select the safest response team"

    assert isinstance(sections[1], KnowSectionNode)
    assert len(sections[1].entries) == 1
    assert sections[1].entries[0].name.name == "IncidentType"
    assert sections[1].entries[0].value.value == "Accident"

    assert isinstance(sections[2], NeedSectionNode)
    assert [i.name for i in sections[2].items] == [
        "IncidentLocation",
        "Severity",
        "RoadAccessibility",
    ]

    sources = [s for s in sections if isinstance(s, SourceSectionNode)]
    assert [s.name.name for s in sources] == ["CameraScan", "TrafficAPI", "Operator"]
    assert isinstance(sources[0].attributes[0], ProvidesClauseNode)
    assert sources[0].attributes[0].target.name == "IncidentLocation"
    assert isinstance(sources[0].attributes[1], CostClauseNode)
    assert sources[0].attributes[1].amount.value == 5
    assert isinstance(sources[0].attributes[2], ReliabilityClauseNode)
    assert sources[0].attributes[2].score.value == 0.95

    budget = next(s for s in sections if isinstance(s, BudgetSectionNode))
    assert budget.amount.value == 12

    deadline = next(s for s in sections if isinstance(s, DeadlineSectionNode))
    assert deadline.duration.value == 30
    assert deadline.unit.name == "seconds"

    settle = next(s for s in sections if isinstance(s, SettleWhenSectionNode))
    assert isinstance(settle.condition, ComparisonExprNode)
    assert settle.condition.left.name == "DECISION_CONFIDENCE"
    assert settle.condition.operator == ">="
    assert settle.condition.right.value == 0.90

    otherwise = next(s for s in sections if isinstance(s, OtherwiseSectionNode))
    assert otherwise.action.name == "DEFER_TO_HUMAN"


def test_parse_compound_settle_condition() -> None:
    source = (EXAMPLES_DIR / "clinical_triage.seek").read_text(encoding="utf-8")
    program, errors = _parse(source)

    assert errors == []
    assert program is not None and program.decision is not None
    settle = next(
        s for s in program.decision.sections if isinstance(s, SettleWhenSectionNode)
    )
    assert isinstance(settle.condition, LogicalExprNode)
    assert settle.condition.operator == "AND"
    assert isinstance(settle.condition.left, ComparisonExprNode)
    assert isinstance(settle.condition.right, ComparisonExprNode)


def test_parse_negative_numbers_preserved_for_semantic_pass() -> None:
    source = (
        "DECISION SignedTest\n\n"
        "GOAL:\n    Test negative values\n\n"
        "NEED:\n    Signal\n\n"
        "SOURCE Sensor:\n"
        "    PROVIDES Signal\n"
        "    COST -5\n"
        "    RELIABILITY -0.2\n\n"
        "BUDGET:\n    -10\n\n"
        "DEADLINE:\n    10 seconds\n\n"
        "SETTLE WHEN:\n    DECISION_CONFIDENCE >= 0.8\n\n"
        "OTHERWISE:\n    ABORT\n"
    )
    program, errors = _parse(source)
    assert errors == []
    assert program is not None and program.decision is not None
    src = next(s for s in program.decision.sections if isinstance(s, SourceSectionNode))
    cost = next(a for a in src.attributes if isinstance(a, CostClauseNode))
    rel = next(a for a in src.attributes if isinstance(a, ReliabilityClauseNode))
    assert cost.amount.value == -5
    assert rel.score.value == -0.2


def test_parse_reports_exact_syntax_errors_on_invalid_program() -> None:
    source = (EXAMPLES_DIR / "invalid_syntax.seek").read_text(encoding="utf-8")
    _, errors = _parse(source)

    assert len(errors) >= 4
    codes = {e.code for e in errors}
    assert "SYN009" in codes  # Missing ':' after GOAL
    assert "SYN012" in codes  # Missing '=' in KNOW
    assert "SYN026" in codes  # Non-numeric COST 'five'
    assert "SYN018" in codes  # Missing time unit in DEADLINE
    assert "SYN023" in codes  # Missing comparison operator in SETTLE WHEN

    # Verify accurate line & column reporting
    goal_err = next(e for e in errors if e.code == "SYN009")
    assert goal_err.line == 3
    assert goal_err.column >= 1


def test_parse_empty_program_and_missing_decision_header() -> None:
    program, errors = _parse("   \n\n")
    assert program is None
    assert len(errors) == 1
    assert errors[0].code == "SYN001"

    _, errors2 = _parse("GOAL:\n    Missing header\n")
    assert any(e.code == "SYN003" and e.line == 1 and e.column == 1 for e in errors2)
