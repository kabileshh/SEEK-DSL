"""Token definitions for the SEEK domain-specific language.

SEEK is an information-first decision programming language. This module defines
all lexical token types, keyword mappings, and the immutable Token structure
carrying precise 1-indexed line and column spans.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any


class TokenType(str, Enum):
    """Enumeration of every lexical token category in SEEK."""

    # Section & declaration keywords
    DECISION = "DECISION"
    GOAL = "GOAL"
    KNOW = "KNOW"
    NEED = "NEED"
    SOURCE = "SOURCE"
    PROVIDES = "PROVIDES"
    COST = "COST"
    RELIABILITY = "RELIABILITY"
    DURATION = "DURATION"
    BUDGET = "BUDGET"
    DEADLINE = "DEADLINE"
    SETTLE = "SETTLE"
    WHEN = "WHEN"
    OTHERWISE = "OTHERWISE"

    # Boolean / logical keywords
    AND = "AND"
    OR = "OR"
    TRUE = "TRUE"
    FALSE = "FALSE"

    # Identifiers & literals
    IDENTIFIER = "IDENTIFIER"
    INTEGER = "INTEGER"
    FLOAT = "FLOAT"
    STRING = "STRING"

    # Operators & punctuation
    COLON = "COLON"        # :
    EQUALS = "EQUALS"      # =
    EQ = "EQ"              # ==
    NEQ = "NEQ"            # !=
    GTE = "GTE"            # >=
    LTE = "LTE"            # <=
    GT = "GT"              # >
    LT = "LT"              # <
    MINUS = "MINUS"        # -
    PLUS = "PLUS"          # +
    COMMA = "COMMA"        # ,
    DOT = "DOT"            # .

    # Structural whitespace tokens (significant indentation)
    NEWLINE = "NEWLINE"
    INDENT = "INDENT"
    DEDENT = "DEDENT"
    EOF = "EOF"


KEYWORDS: dict[str, TokenType] = {
    "DECISION": TokenType.DECISION,
    "GOAL": TokenType.GOAL,
    "KNOW": TokenType.KNOW,
    "NEED": TokenType.NEED,
    "SOURCE": TokenType.SOURCE,
    "PROVIDES": TokenType.PROVIDES,
    "COST": TokenType.COST,
    "RELIABILITY": TokenType.RELIABILITY,
    "DURATION": TokenType.DURATION,
    "BUDGET": TokenType.BUDGET,
    "DEADLINE": TokenType.DEADLINE,
    "SETTLE": TokenType.SETTLE,
    "WHEN": TokenType.WHEN,
    "OTHERWISE": TokenType.OTHERWISE,
    "AND": TokenType.AND,
    "OR": TokenType.OR,
    "true": TokenType.TRUE,
    "false": TokenType.FALSE,
    "TRUE": TokenType.TRUE,
    "FALSE": TokenType.FALSE,
}

COMPARISON_OPERATORS: frozenset[TokenType] = frozenset(
    {
        TokenType.EQ,
        TokenType.NEQ,
        TokenType.GTE,
        TokenType.LTE,
        TokenType.GT,
        TokenType.LT,
    }
)


@dataclass(frozen=True)
class Token:
    """Single lexical token with exact 1-indexed source coordinates."""

    type: TokenType
    lexeme: str
    literal: Any
    line: int
    column: int
    end_column: int

    def to_dict(self) -> dict[str, Any]:
        """Serialize the token to a JSON-friendly dictionary."""
        return {
            "type": self.type.value,
            "lexeme": self.lexeme,
            "literal": self.literal,
            "line": self.line,
            "column": self.column,
            "end_column": self.end_column,
        }
