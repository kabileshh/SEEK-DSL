"""Abstract Syntax Tree (AST) node definitions for the SEEK language.

Every AST node is an immutable dataclass carrying a SourceSpan (1-indexed start
and end line/column coordinates) and a recursive `to_dict()` method for structured
serialization to the API and IDE AST viewer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Union


@dataclass(frozen=True)
class SourceSpan:
    """1-indexed half-open source coordinate span."""

    line: int
    column: int
    end_line: int
    end_column: int

    def to_dict(self) -> dict[str, int]:
        return {
            "line": self.line,
            "column": self.column,
            "end_line": self.end_line,
            "end_column": self.end_column,
        }


@dataclass(frozen=True)
class LiteralNode:
    """Typed literal expression (string, integer, float, boolean, or identifier reference)."""

    value_type: str  # "string" | "integer" | "float" | "boolean" | "identifier"
    value: Any
    raw: str
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "Literal",
            "value_type": self.value_type,
            "value": self.value,
            "raw": self.raw,
            "span": self.span.to_dict(),
        }


@dataclass(frozen=True)
class IdentifierNode:
    """Named identifier reference or declaration with source span."""

    name: str
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "Identifier",
            "name": self.name,
            "span": self.span.to_dict(),
        }


@dataclass(frozen=True)
class GoalSectionNode:
    """GOAL section specifying the decision objective."""

    description: str
    quoted: bool
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "GoalSection",
            "description": self.description,
            "quoted": self.quoted,
            "span": self.span.to_dict(),
        }


@dataclass(frozen=True)
class KnowEntryNode:
    """Single key = literal fact inside a KNOW section."""

    name: IdentifierNode
    value: LiteralNode
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "KnowEntry",
            "name": self.name.to_dict(),
            "value": self.value.to_dict(),
            "span": self.span.to_dict(),
        }


@dataclass(frozen=True)
class KnowSectionNode:
    """KNOW section listing pre-existing facts."""

    entries: list[KnowEntryNode]
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "KnowSection",
            "entries": [entry.to_dict() for entry in self.entries],
            "span": self.span.to_dict(),
        }


@dataclass(frozen=True)
class NeedSectionNode:
    """NEED section listing required information items."""

    items: list[IdentifierNode]
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "NeedSection",
            "items": [item.to_dict() for item in self.items],
            "span": self.span.to_dict(),
        }


@dataclass(frozen=True)
class ProvidesClauseNode:
    """PROVIDES <Identifier> attribute inside a SOURCE block."""

    target: IdentifierNode
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "ProvidesClause",
            "target": self.target.to_dict(),
            "span": self.span.to_dict(),
        }


@dataclass(frozen=True)
class CostClauseNode:
    """COST <Number> attribute inside a SOURCE block."""

    amount: LiteralNode
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "CostClause",
            "amount": self.amount.to_dict(),
            "span": self.span.to_dict(),
        }


@dataclass(frozen=True)
class ReliabilityClauseNode:
    """RELIABILITY <Number> attribute inside a SOURCE block."""

    score: LiteralNode
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "ReliabilityClause",
            "score": self.score.to_dict(),
            "span": self.span.to_dict(),
        }


@dataclass(frozen=True)
class DurationClauseNode:
    """Optional DURATION <Number> <Unit> attribute inside a SOURCE block."""

    duration: LiteralNode
    unit: IdentifierNode
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "DurationClause",
            "duration": self.duration.to_dict(),
            "unit": self.unit.to_dict(),
            "span": self.span.to_dict(),
        }


SourceAttributeNode = Union[
    ProvidesClauseNode, CostClauseNode, ReliabilityClauseNode, DurationClauseNode
]


@dataclass(frozen=True)
class SourceSectionNode:
    """SOURCE <Name>: declaration block."""

    name: IdentifierNode
    attributes: list[SourceAttributeNode]
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "SourceSection",
            "name": self.name.to_dict(),
            "attributes": [attr.to_dict() for attr in self.attributes],
            "span": self.span.to_dict(),
        }


@dataclass(frozen=True)
class BudgetSectionNode:
    """BUDGET section declaring the maximum information acquisition budget."""

    amount: LiteralNode
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "BudgetSection",
            "amount": self.amount.to_dict(),
            "span": self.span.to_dict(),
        }


@dataclass(frozen=True)
class DeadlineSectionNode:
    """DEADLINE section declaring the time limit and time unit."""

    duration: LiteralNode
    unit: IdentifierNode
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "DeadlineSection",
            "duration": self.duration.to_dict(),
            "unit": self.unit.to_dict(),
            "span": self.span.to_dict(),
        }


@dataclass(frozen=True)
class ComparisonExprNode:
    """Binary comparison expression (e.g., DECISION_CONFIDENCE >= 0.90)."""

    left: IdentifierNode
    operator: str
    right: LiteralNode
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "ComparisonExpr",
            "left": self.left.to_dict(),
            "operator": self.operator,
            "right": self.right.to_dict(),
            "span": self.span.to_dict(),
        }


@dataclass(frozen=True)
class LogicalExprNode:
    """Compound boolean expression joined by AND / OR."""

    operator: str  # "AND" | "OR"
    left: ConditionExprNode
    right: ConditionExprNode
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "LogicalExpr",
            "operator": self.operator,
            "left": self.left.to_dict(),
            "right": self.right.to_dict(),
            "span": self.span.to_dict(),
        }


ConditionExprNode = Union[ComparisonExprNode, LogicalExprNode]


@dataclass(frozen=True)
class SettleWhenSectionNode:
    """SETTLE WHEN section declaring stopping criteria."""

    condition: ConditionExprNode
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "SettleWhenSection",
            "condition": self.condition.to_dict(),
            "span": self.span.to_dict(),
        }


@dataclass(frozen=True)
class OtherwiseSectionNode:
    """OTHERWISE section declaring the fallback action."""

    action: IdentifierNode
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "OtherwiseSection",
            "action": self.action.to_dict(),
            "span": self.span.to_dict(),
        }


SectionNode = Union[
    GoalSectionNode,
    KnowSectionNode,
    NeedSectionNode,
    SourceSectionNode,
    BudgetSectionNode,
    DeadlineSectionNode,
    SettleWhenSectionNode,
    OtherwiseSectionNode,
]


@dataclass(frozen=True)
class DecisionNode:
    """Top-level DECISION declaration and its ordered list of section nodes."""

    name: IdentifierNode
    sections: list[SectionNode] = field(default_factory=list)
    span: SourceSpan = field(
        default_factory=lambda: SourceSpan(1, 1, 1, 1)
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "Decision",
            "name": self.name.to_dict(),
            "sections": [sec.to_dict() for sec in self.sections],
            "span": self.span.to_dict(),
        }


@dataclass(frozen=True)
class ProgramNode:
    """Root AST node for a SEEK compilation unit."""

    decision: DecisionNode | None
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_type": "Program",
            "decision": self.decision.to_dict() if self.decision else None,
            "span": self.span.to_dict(),
        }


def count_ast_nodes(node_dict: dict[str, Any] | None) -> int:
    """Recursively count the number of AST nodes in a serialized AST dictionary."""
    if not node_dict:
        return 0
    total = 1 if "node_type" in node_dict else 0
    for value in node_dict.values():
        if isinstance(value, dict):
            total += count_ast_nodes(value)
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    total += count_ast_nodes(item)
    return total
