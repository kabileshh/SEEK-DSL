"""Unit tests for backend/lexer.py and backend/tokens.py."""

from __future__ import annotations

from pathlib import Path

from lexer import Lexer
from tokens import TokenType

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


def test_lex_emergency_response_example() -> None:
    source = (EXAMPLES_DIR / "emergency_response.seek").read_text(encoding="utf-8")
    tokens, errors = Lexer(source).tokenize()

    assert errors == []
    assert tokens[0].type == TokenType.DECISION
    assert tokens[0].line == 1
    assert tokens[0].column == 1
    assert tokens[1].type == TokenType.IDENTIFIER
    assert tokens[1].lexeme == "EmergencyResponse"
    assert tokens[-1].type == TokenType.EOF

    token_types = [t.type for t in tokens]
    assert TokenType.GOAL in token_types
    assert TokenType.KNOW in token_types
    assert TokenType.NEED in token_types
    assert token_types.count(TokenType.SOURCE) == 3
    assert TokenType.BUDGET in token_types
    assert TokenType.DEADLINE in token_types
    assert TokenType.SETTLE in token_types
    assert TokenType.WHEN in token_types
    assert TokenType.OTHERWISE in token_types
    assert TokenType.GTE in token_types
    assert TokenType.INDENT in token_types
    assert TokenType.DEDENT in token_types


def test_lex_string_escapes_and_numbers() -> None:
    source = 'KNOW:\n    Label = "Line1\\n\\"Quoted\\""\n    Count = 42\n    Ratio = 0.95\n'
    tokens, errors = Lexer(source).tokenize()

    assert errors == []
    strings = [t for t in tokens if t.type == TokenType.STRING]
    ints = [t for t in tokens if t.type == TokenType.INTEGER]
    floats = [t for t in tokens if t.type == TokenType.FLOAT]

    assert len(strings) == 1
    assert strings[0].literal == 'Line1\n"Quoted"'
    assert ints[0].literal == 42
    assert floats[0].literal == 0.95


def test_lex_comments_and_blank_lines_ignored() -> None:
    source = (
        "# Leading comment\n\n"
        "DECISION Test # inline comment\n"
        "GOAL:\n"
        "    # indented comment\n"
        "    Decide safely\n"
    )
    tokens, errors = Lexer(source).tokenize()
    assert errors == []
    assert tokens[0].type == TokenType.DECISION
    assert tokens[0].line == 3


def test_lex_reports_unterminated_string_with_line_and_column() -> None:
    source = 'DECISION Bad\nKNOW:\n    IncidentType = "Accident\n'
    _, errors = Lexer(source).tokenize()

    assert len(errors) == 1
    err = errors[0]
    assert err.code == "LEX005"
    assert err.line == 3
    assert err.column == 20


def test_lex_reports_unexpected_character_and_bad_number() -> None:
    source = "DECISION Bad\nBUDGET:\n    12.3.4\n    @\n"
    _, errors = Lexer(source).tokenize()

    codes = {e.code for e in errors}
    assert "LEX007" in codes
    assert "LEX004" in codes
    assert errors[0].line == 3
    assert errors[0].column == 5


def test_lex_reports_inconsistent_dedent() -> None:
    source = "NEED:\n    ItemA\n  ItemB\n"
    _, errors = Lexer(source).tokenize()

    assert any(e.code == "LEX002" and e.line == 3 for e in errors)
