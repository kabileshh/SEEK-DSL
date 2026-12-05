"""Recursive-descent parser for the SEEK domain-specific language.

Consumes the indentation-aware Token stream produced by `lexer.py` and builds a
structured ProgramNode AST defined in `ast_nodes.py`. Implements panic-mode
section-level error recovery so multiple syntax errors can be surfaced cleanly
with exact 1-indexed line and column locations.
"""

from __future__ import annotations

from ast_nodes import (
    BudgetSectionNode,
    ComparisonExprNode,
    ConditionExprNode,
    CostClauseNode,
    DeadlineSectionNode,
    DecisionNode,
    DurationClauseNode,
    GoalSectionNode,
    IdentifierNode,
    KnowEntryNode,
    KnowSectionNode,
    LiteralNode,
    LogicalExprNode,
    NeedSectionNode,
    OtherwiseSectionNode,
    ProgramNode,
    ProvidesClauseNode,
    ReliabilityClauseNode,
    SectionNode,
    SettleWhenSectionNode,
    SourceAttributeNode,
    SourceSectionNode,
    SourceSpan,
)
from lexer import Diagnostic
from tokens import COMPARISON_OPERATORS, Token, TokenType

SECTION_START_TOKENS: frozenset[TokenType] = frozenset(
    {
        TokenType.GOAL,
        TokenType.KNOW,
        TokenType.NEED,
        TokenType.SOURCE,
        TokenType.BUDGET,
        TokenType.DEADLINE,
        TokenType.SETTLE,
        TokenType.OTHERWISE,
    }
)


class _ParseAbort(Exception):
    """Internal control-flow signal for local panic-mode error recovery."""


class Parser:
    """Recursive-descent LL(k) parser for SEEK."""

    def __init__(self, tokens: list[Token]) -> None:
        self.tokens: list[Token] = tokens
        self.pos: int = 0
        self.errors: list[Diagnostic] = []

    def parse(self) -> tuple[ProgramNode | None, list[Diagnostic]]:
        """Parse the token stream into a ProgramNode and list of syntax errors."""
        self._skip_newlines()

        if self._check(TokenType.EOF):
            eof = self._peek()
            self._error(
                code="SYN001",
                token=eof,
                message="Empty SEEK program; expected a 'DECISION <Name>' declaration.",
                hint="Start the file with 'DECISION <DecisionName>'.",
            )
            return None, self.errors

        start_token = self._peek()
        decision = self._parse_decision()

        self._skip_newlines()
        if not self._check(TokenType.EOF):
            extra = self._peek()
            self._error(
                code="SYN002",
                token=extra,
                message=f"Unexpected token {extra.lexeme!r} after decision body.",
                hint="A SEEK file may contain a single top-level DECISION block.",
            )

        end_token = self._previous() if self.pos > 0 else start_token
        program = ProgramNode(
            decision=decision,
            span=SourceSpan(
                line=start_token.line,
                column=start_token.column,
                end_line=end_token.line,
                end_column=end_token.end_column,
            ),
        )
        return program, self.errors

    # ------------------------------------------------------------------
    # Top-level DECISION and section dispatch
    # ------------------------------------------------------------------

    def _parse_decision(self) -> DecisionNode | None:
        if not self._check(TokenType.DECISION):
            tok = self._peek()
            self._error(
                code="SYN003",
                token=tok,
                message=f"Expected 'DECISION' declaration at top of program, found {self._describe(tok)}.",
                hint="Begin the program with 'DECISION <Name>'.",
            )
            # Attempt recovery: skip until DECISION or section start
            while not self._check(TokenType.EOF) and not self._check(
                TokenType.DECISION
            ) and self._peek().type not in SECTION_START_TOKENS:
                self._advance()
            if not self._check(TokenType.DECISION):
                return None

        dec_tok = self._advance()  # consume DECISION

        if not self._check(TokenType.IDENTIFIER):
            tok = self._peek()
            self._error(
                code="SYN004",
                token=tok,
                message=f"Expected decision identifier after 'DECISION', found {self._describe(tok)}.",
                hint="Example: DECISION EmergencyResponse",
            )
            name_node = IdentifierNode(
                name="<missing>",
                span=self._span_of(tok),
            )
            self._sync_to_next_line()
        else:
            name_tok = self._advance()
            name_node = IdentifierNode(
                name=name_tok.lexeme,
                span=self._span_of(name_tok),
            )
            if self._check(TokenType.COLON):
                colon_tok = self._advance()
                self._error(
                    code="SYN005",
                    token=colon_tok,
                    message="Unexpected ':' after DECISION name.",
                    hint="Write 'DECISION <Name>' without a trailing colon.",
                )
            if not self._check(TokenType.NEWLINE) and not self._check(TokenType.EOF):
                bad = self._peek()
                self._error(
                    code="SYN006",
                    token=bad,
                    message=f"Unexpected token {bad.lexeme!r} on DECISION header line.",
                    hint="Place sections such as GOAL: on a new line below DECISION.",
                )
                self._sync_to_next_line()
            else:
                self._skip_newlines()

        sections: list[SectionNode] = []
        while not self._check(TokenType.EOF):
            self._skip_newlines()
            if self._check(TokenType.EOF):
                break

            if self._check(TokenType.DECISION):
                dup = self._peek()
                self._error(
                    code="SYN007",
                    token=dup,
                    message="Multiple DECISION declarations are not allowed in a single SEEK file.",
                    hint="Keep one DECISION declaration per file.",
                )
                self._sync_to_next_section()
                continue

            if self._peek().type not in SECTION_START_TOKENS:
                bad = self._peek()
                self._error(
                    code="SYN008",
                    token=bad,
                    message=f"Expected a section header (GOAL, KNOW, NEED, SOURCE, BUDGET, DEADLINE, SETTLE WHEN, OTHERWISE), found {self._describe(bad)}.",
                    hint="Top-level declarations must begin with a valid SEEK section keyword.",
                )
                self._sync_to_next_section()
                continue

            try:
                section = self._parse_section()
                if section is not None:
                    sections.append(section)
            except _ParseAbort:
                self._sync_to_next_section()

        end_tok = self._previous()
        return DecisionNode(
            name=name_node,
            sections=sections,
            span=SourceSpan(
                line=dec_tok.line,
                column=dec_tok.column,
                end_line=end_tok.line,
                end_column=end_tok.end_column,
            ),
        )

    def _parse_section(self) -> SectionNode | None:
        tok_type = self._peek().type
        if tok_type == TokenType.GOAL:
            return self._parse_goal_section()
        if tok_type == TokenType.KNOW:
            return self._parse_know_section()
        if tok_type == TokenType.NEED:
            return self._parse_need_section()
        if tok_type == TokenType.SOURCE:
            return self._parse_source_section()
        if tok_type == TokenType.BUDGET:
            return self._parse_budget_section()
        if tok_type == TokenType.DEADLINE:
            return self._parse_deadline_section()
        if tok_type == TokenType.SETTLE:
            return self._parse_settle_section()
        if tok_type == TokenType.OTHERWISE:
            return self._parse_otherwise_section()
        return None

    # ------------------------------------------------------------------
    # GOAL:
    # ------------------------------------------------------------------

    def _parse_goal_section(self) -> GoalSectionNode:
        start_tok = self._advance()  # GOAL
        self._expect_block_open("GOAL")

        lines: list[str] = []
        quoted = False
        self._skip_newlines()

        if self._check(TokenType.DEDENT) or self._check(TokenType.EOF):
            self._error(
                code="SYN010",
                token=self._peek(),
                message="GOAL section cannot be empty.",
                hint="Provide an indented goal description below GOAL:.",
            )
            self._match(TokenType.DEDENT)
            return GoalSectionNode(
                description="",
                quoted=False,
                span=self._span_from(start_tok, self._previous()),
            )

        while not self._check(TokenType.DEDENT) and not self._check(TokenType.EOF):
            line_tokens: list[Token] = []
            while (
                not self._check(TokenType.NEWLINE)
                and not self._check(TokenType.DEDENT)
                and not self._check(TokenType.EOF)
            ):
                line_tokens.append(self._advance())

            if len(line_tokens) == 1 and line_tokens[0].type == TokenType.STRING and not lines:
                quoted = True
                lines.append(str(line_tokens[0].literal))
            elif line_tokens:
                lines.append(" ".join(t.lexeme for t in line_tokens))
            self._skip_newlines()

        end_tok = self._expect_dedent("GOAL")
        return GoalSectionNode(
            description=" ".join(lines).strip(),
            quoted=quoted,
            span=self._span_from(start_tok, end_tok),
        )

    # ------------------------------------------------------------------
    # KNOW:
    # ------------------------------------------------------------------

    def _parse_know_section(self) -> KnowSectionNode:
        start_tok = self._advance()  # KNOW
        self._expect_block_open("KNOW")

        entries: list[KnowEntryNode] = []
        self._skip_newlines()

        while not self._check(TokenType.DEDENT) and not self._check(TokenType.EOF):
            entry_start = self._peek()
            if not self._check(TokenType.IDENTIFIER):
                self._error(
                    code="SYN011",
                    token=entry_start,
                    message=f"Expected fact identifier in KNOW block, found {self._describe(entry_start)}.",
                    hint='Example: IncidentType = "Accident"',
                )
                self._sync_to_next_line()
                continue

            ident_tok = self._advance()
            ident_node = IdentifierNode(
                name=ident_tok.lexeme,
                span=self._span_of(ident_tok),
            )

            if not self._match(TokenType.EQUALS):
                bad = self._peek()
                self._error(
                    code="SYN012",
                    token=bad,
                    message=f"Expected '=' after KNOW identifier '{ident_tok.lexeme}', found {self._describe(bad)}.",
                    hint=f'Write: {ident_tok.lexeme} = "value"',
                )
                self._sync_to_next_line()
                continue

            value_node = self._parse_literal(context="KNOW assignment")
            if value_node is None:
                self._sync_to_next_line()
                continue

            self._expect_line_end("KNOW entry")
            entries.append(
                KnowEntryNode(
                    name=ident_node,
                    value=value_node,
                    span=SourceSpan(
                        line=ident_tok.line,
                        column=ident_tok.column,
                        end_line=value_node.span.end_line,
                        end_column=value_node.span.end_column,
                    ),
                )
            )
            self._skip_newlines()

        end_tok = self._expect_dedent("KNOW")
        return KnowSectionNode(
            entries=entries,
            span=self._span_from(start_tok, end_tok),
        )

    # ------------------------------------------------------------------
    # NEED:
    # ------------------------------------------------------------------

    def _parse_need_section(self) -> NeedSectionNode:
        start_tok = self._advance()  # NEED
        self._expect_block_open("NEED")

        items: list[IdentifierNode] = []
        self._skip_newlines()

        while not self._check(TokenType.DEDENT) and not self._check(TokenType.EOF):
            tok = self._peek()
            if not self._check(TokenType.IDENTIFIER):
                self._error(
                    code="SYN013",
                    token=tok,
                    message=f"Expected information item identifier in NEED block, found {self._describe(tok)}.",
                    hint="List one identifier per line inside NEED:.",
                )
                self._sync_to_next_line()
                continue

            ident_tok = self._advance()
            items.append(
                IdentifierNode(
                    name=ident_tok.lexeme,
                    span=self._span_of(ident_tok),
                )
            )
            self._expect_line_end("NEED entry")
            self._skip_newlines()

        end_tok = self._expect_dedent("NEED")
        return NeedSectionNode(
            items=items,
            span=self._span_from(start_tok, end_tok),
        )

    # ------------------------------------------------------------------
    # SOURCE <Name>:
    # ------------------------------------------------------------------

    def _parse_source_section(self) -> SourceSectionNode:
        start_tok = self._advance()  # SOURCE

        if not self._check(TokenType.IDENTIFIER):
            bad = self._peek()
            self._error(
                code="SYN014",
                token=bad,
                message=f"Expected source name identifier after 'SOURCE', found {self._describe(bad)}.",
                hint="Example: SOURCE CameraScan:",
            )
            raise _ParseAbort()

        name_tok = self._advance()
        name_node = IdentifierNode(
            name=name_tok.lexeme,
            span=self._span_of(name_tok),
        )

        self._expect_block_open(f"SOURCE {name_tok.lexeme}")

        attributes: list[SourceAttributeNode] = []
        self._skip_newlines()

        while not self._check(TokenType.DEDENT) and not self._check(TokenType.EOF):
            attr_tok = self._peek()

            if attr_tok.type == TokenType.PROVIDES:
                kw = self._advance()
                if not self._check(TokenType.IDENTIFIER):
                    bad = self._peek()
                    self._error(
                        code="SYN015",
                        token=bad,
                        message=f"Expected information identifier after 'PROVIDES', found {self._describe(bad)}.",
                        hint="Example: PROVIDES IncidentLocation",
                    )
                    self._sync_to_next_line()
                    continue
                target_tok = self._advance()
                target_node = IdentifierNode(
                    name=target_tok.lexeme,
                    span=self._span_of(target_tok),
                )
                self._expect_line_end("PROVIDES clause")
                attributes.append(
                    ProvidesClauseNode(
                        target=target_node,
                        span=self._span_from(kw, target_tok),
                    )
                )

            elif attr_tok.type == TokenType.COST:
                kw = self._advance()
                num = self._parse_signed_number(context="COST")
                if num is None:
                    self._sync_to_next_line()
                    continue
                self._expect_line_end("COST clause")
                attributes.append(
                    CostClauseNode(
                        amount=num,
                        span=SourceSpan(
                            line=kw.line,
                            column=kw.column,
                            end_line=num.span.end_line,
                            end_column=num.span.end_column,
                        ),
                    )
                )

            elif attr_tok.type == TokenType.RELIABILITY:
                kw = self._advance()
                num = self._parse_signed_number(context="RELIABILITY")
                if num is None:
                    self._sync_to_next_line()
                    continue
                self._expect_line_end("RELIABILITY clause")
                attributes.append(
                    ReliabilityClauseNode(
                        score=num,
                        span=SourceSpan(
                            line=kw.line,
                            column=kw.column,
                            end_line=num.span.end_line,
                            end_column=num.span.end_column,
                        ),
                    )
                )

            elif attr_tok.type == TokenType.DURATION:
                kw = self._advance()
                num = self._parse_signed_number(context="DURATION")
                if num is None:
                    self._sync_to_next_line()
                    continue
                if not self._check(TokenType.IDENTIFIER):
                    bad = self._peek()
                    self._error(
                        code="SYN032",
                        token=bad,
                        message=f"Expected time unit (e.g. seconds, ms) after DURATION value in SOURCE '{name_tok.lexeme}', found {self._describe(bad)}.",
                        hint="Example: DURATION 4 seconds",
                    )
                    self._sync_to_next_line()
                    continue
                unit_tok = self._advance()
                unit_node = IdentifierNode(
                    name=unit_tok.lexeme,
                    span=self._span_of(unit_tok),
                )
                self._expect_line_end("DURATION clause")
                attributes.append(
                    DurationClauseNode(
                        duration=num,
                        unit=unit_node,
                        span=SourceSpan(
                            line=kw.line,
                            column=kw.column,
                            end_line=unit_tok.line,
                            end_column=unit_tok.end_column,
                        ),
                    )
                )

            else:
                self._error(
                    code="SYN016",
                    token=attr_tok,
                    message=f"Unexpected attribute {self._describe(attr_tok)} in SOURCE '{name_tok.lexeme}'.",
                    hint="Valid SOURCE clauses are PROVIDES, COST, RELIABILITY, and DURATION.",
                )
                self._sync_to_next_line()

            self._skip_newlines()

        end_tok = self._expect_dedent(f"SOURCE {name_tok.lexeme}")
        return SourceSectionNode(
            name=name_node,
            attributes=attributes,
            span=self._span_from(start_tok, end_tok),
        )

    # ------------------------------------------------------------------
    # BUDGET:
    # ------------------------------------------------------------------

    def _parse_budget_section(self) -> BudgetSectionNode:
        start_tok = self._advance()  # BUDGET
        self._expect_block_open("BUDGET")
        self._skip_newlines()

        amount = self._parse_signed_number(context="BUDGET")
        if amount is None:
            self._sync_to_block_end()
            return BudgetSectionNode(
                amount=LiteralNode(
                    value_type="integer",
                    value=0,
                    raw="0",
                    span=self._span_of(start_tok),
                ),
                span=self._span_from(start_tok, self._previous()),
            )

        self._expect_line_end("BUDGET value")
        self._skip_newlines()

        if not self._check(TokenType.DEDENT) and not self._check(TokenType.EOF):
            extra = self._peek()
            self._error(
                code="SYN017",
                token=extra,
                message=f"Unexpected extra entry {self._describe(extra)} in BUDGET block.",
                hint="BUDGET accepts a single numeric limit.",
            )
            self._sync_to_block_end()
            return BudgetSectionNode(
                amount=amount,
                span=self._span_from(start_tok, self._previous()),
            )

        end_tok = self._expect_dedent("BUDGET")
        return BudgetSectionNode(
            amount=amount,
            span=self._span_from(start_tok, end_tok),
        )

    # ------------------------------------------------------------------
    # DEADLINE:
    # ------------------------------------------------------------------

    def _parse_deadline_section(self) -> DeadlineSectionNode | None:
        start_tok = self._advance()  # DEADLINE
        self._expect_block_open("DEADLINE")
        self._skip_newlines()

        duration = self._parse_signed_number(context="DEADLINE")
        if duration is None:
            self._sync_to_block_end()
            return None

        if not self._check(TokenType.IDENTIFIER):
            bad = self._peek()
            self._error(
                code="SYN018",
                token=bad,
                message=f"Expected time unit (e.g. seconds, minutes) after DEADLINE value, found {self._describe(bad)}.",
                hint="Example: 30 seconds",
            )
            self._sync_to_block_end()
            return None

        unit_tok = self._advance()
        unit_node = IdentifierNode(
            name=unit_tok.lexeme,
            span=self._span_of(unit_tok),
        )
        self._expect_line_end("DEADLINE value")
        self._skip_newlines()

        if not self._check(TokenType.DEDENT) and not self._check(TokenType.EOF):
            extra = self._peek()
            self._error(
                code="SYN019",
                token=extra,
                message=f"Unexpected extra entry {self._describe(extra)} in DEADLINE block.",
                hint="DEADLINE accepts a single '<number> <unit>' specification.",
            )
            self._sync_to_block_end()
            return DeadlineSectionNode(
                duration=duration,
                unit=unit_node,
                span=self._span_from(start_tok, self._previous()),
            )

        end_tok = self._expect_dedent("DEADLINE")
        return DeadlineSectionNode(
            duration=duration,
            unit=unit_node,
            span=self._span_from(start_tok, end_tok),
        )

    # ------------------------------------------------------------------
    # SETTLE WHEN:
    # ------------------------------------------------------------------

    def _parse_settle_section(self) -> SettleWhenSectionNode | None:
        start_tok = self._advance()  # SETTLE
        if not self._match(TokenType.WHEN):
            bad = self._peek()
            self._error(
                code="SYN020",
                token=bad,
                message=f"Expected 'WHEN' after 'SETTLE', found {self._describe(bad)}.",
                hint="Write 'SETTLE WHEN:' followed by an indented condition.",
            )
            raise _ParseAbort()

        self._expect_block_open("SETTLE WHEN")
        self._skip_newlines()

        condition = self._parse_condition()
        if condition is None:
            self._sync_to_block_end()
            return None

        self._expect_line_end("SETTLE WHEN condition")
        self._skip_newlines()

        if not self._check(TokenType.DEDENT) and not self._check(TokenType.EOF):
            extra = self._peek()
            self._error(
                code="SYN021",
                token=extra,
                message=f"Unexpected extra line {self._describe(extra)} in SETTLE WHEN block.",
                hint="Combine multiple conditions on one line using AND / OR.",
            )
            self._sync_to_block_end()
            return SettleWhenSectionNode(
                condition=condition,
                span=self._span_from(start_tok, self._previous()),
            )

        end_tok = self._expect_dedent("SETTLE WHEN")
        return SettleWhenSectionNode(
            condition=condition,
            span=self._span_from(start_tok, end_tok),
        )

    def _parse_condition(self) -> ConditionExprNode | None:
        """condition ::= comparison (('AND' | 'OR') comparison)*"""
        left = self._parse_comparison()
        if left is None:
            return None

        expr: ConditionExprNode = left
        while self._check(TokenType.AND) or self._check(TokenType.OR):
            op_tok = self._advance()
            right = self._parse_comparison()
            if right is None:
                return None
            expr = LogicalExprNode(
                operator=op_tok.lexeme,
                left=expr,
                right=right,
                span=SourceSpan(
                    line=expr.span.line,
                    column=expr.span.column,
                    end_line=right.span.end_line,
                    end_column=right.span.end_column,
                ),
            )
        return expr

    def _parse_comparison(self) -> ComparisonExprNode | None:
        """comparison ::= IDENTIFIER comp_op literal"""
        if not self._check(TokenType.IDENTIFIER):
            bad = self._peek()
            self._error(
                code="SYN022",
                token=bad,
                message=f"Expected metric or identifier on left side of condition, found {self._describe(bad)}.",
                hint="Example: DECISION_CONFIDENCE >= 0.90",
            )
            return None

        left_tok = self._advance()
        left_node = IdentifierNode(
            name=left_tok.lexeme,
            span=self._span_of(left_tok),
        )

        if self._peek().type not in COMPARISON_OPERATORS:
            bad = self._peek()
            self._error(
                code="SYN023",
                token=bad,
                message=f"Expected comparison operator (>=, <=, >, <, ==, !=) after '{left_tok.lexeme}', found {self._describe(bad)}.",
                hint="Example: DECISION_CONFIDENCE >= 0.90",
            )
            return None

        op_tok = self._advance()
        right_node = self._parse_literal(context="SETTLE WHEN comparison")
        if right_node is None:
            return None

        return ComparisonExprNode(
            left=left_node,
            operator=op_tok.lexeme,
            right=right_node,
            span=SourceSpan(
                line=left_tok.line,
                column=left_tok.column,
                end_line=right_node.span.end_line,
                end_column=right_node.span.end_column,
            ),
        )

    # ------------------------------------------------------------------
    # OTHERWISE:
    # ------------------------------------------------------------------

    def _parse_otherwise_section(self) -> OtherwiseSectionNode | None:
        start_tok = self._advance()  # OTHERWISE
        self._expect_block_open("OTHERWISE")
        self._skip_newlines()

        if not self._check(TokenType.IDENTIFIER):
            bad = self._peek()
            self._error(
                code="SYN024",
                token=bad,
                message=f"Expected fallback action identifier inside OTHERWISE block, found {self._describe(bad)}.",
                hint="Example: DEFER_TO_HUMAN",
            )
            self._sync_to_block_end()
            return None

        action_tok = self._advance()
        action_node = IdentifierNode(
            name=action_tok.lexeme,
            span=self._span_of(action_tok),
        )
        self._expect_line_end("OTHERWISE action")
        self._skip_newlines()

        if not self._check(TokenType.DEDENT) and not self._check(TokenType.EOF):
            extra = self._peek()
            self._error(
                code="SYN025",
                token=extra,
                message=f"Unexpected extra entry {self._describe(extra)} in OTHERWISE block.",
                hint="OTHERWISE accepts a single fallback action directive.",
            )
            self._sync_to_block_end()
            return OtherwiseSectionNode(
                action=action_node,
                span=self._span_from(start_tok, self._previous()),
            )

        end_tok = self._expect_dedent("OTHERWISE")
        return OtherwiseSectionNode(
            action=action_node,
            span=self._span_from(start_tok, end_tok),
        )

    # ------------------------------------------------------------------
    # Literals & primitive helpers
    # ------------------------------------------------------------------

    def _parse_signed_number(self, context: str) -> LiteralNode | None:
        sign = 1
        start_tok = self._peek()
        prefix = ""

        if self._check(TokenType.MINUS):
            prefix = "-"
            sign = -1
            self._advance()
        elif self._check(TokenType.PLUS):
            prefix = "+"
            self._advance()

        num_tok = self._peek()
        if num_tok.type == TokenType.INTEGER:
            self._advance()
            return LiteralNode(
                value_type="integer",
                value=sign * int(num_tok.literal),
                raw=f"{prefix}{num_tok.lexeme}",
                span=self._span_from(start_tok, num_tok),
            )
        if num_tok.type == TokenType.FLOAT:
            self._advance()
            return LiteralNode(
                value_type="float",
                value=sign * float(num_tok.literal),
                raw=f"{prefix}{num_tok.lexeme}",
                span=self._span_from(start_tok, num_tok),
            )

        self._error(
            code="SYN026",
            token=num_tok,
            message=f"Expected numeric value for {context}, found {self._describe(num_tok)}.",
            hint=f"Provide an integer or decimal number for {context}.",
        )
        return None

    def _parse_literal(self, context: str) -> LiteralNode | None:
        tok = self._peek()
        if tok.type in (TokenType.MINUS, TokenType.PLUS, TokenType.INTEGER, TokenType.FLOAT):
            return self._parse_signed_number(context)
        if tok.type == TokenType.STRING:
            self._advance()
            return LiteralNode(
                value_type="string",
                value=tok.literal,
                raw=tok.lexeme,
                span=self._span_of(tok),
            )
        if tok.type in (TokenType.TRUE, TokenType.FALSE):
            self._advance()
            return LiteralNode(
                value_type="boolean",
                value=bool(tok.literal),
                raw=tok.lexeme,
                span=self._span_of(tok),
            )
        if tok.type == TokenType.IDENTIFIER:
            self._advance()
            return LiteralNode(
                value_type="identifier",
                value=tok.lexeme,
                raw=tok.lexeme,
                span=self._span_of(tok),
            )

        self._error(
            code="SYN027",
            token=tok,
            message=f"Expected literal value in {context}, found {self._describe(tok)}.",
            hint='Provide a string ("..."), number, or boolean literal.',
        )
        return None

    def _expect_block_open(self, section_label: str) -> None:
        if not self._match(TokenType.COLON):
            bad = self._peek()
            self._error(
                code="SYN009",
                token=bad,
                message=f"Expected ':' after '{section_label}', found {self._describe(bad)}.",
                hint=f"Terminate the section header with a colon: '{section_label}:'",
            )
            raise _ParseAbort()

        if not self._check(TokenType.NEWLINE):
            bad = self._peek()
            self._error(
                code="SYN028",
                token=bad,
                message=f"Expected newline after '{section_label}:', found {self._describe(bad)}.",
                hint=f"Place the body of '{section_label}:' indented on the next line.",
            )
            raise _ParseAbort()
        self._skip_newlines()

        if not self._match(TokenType.INDENT):
            bad = self._peek()
            self._error(
                code="SYN029",
                token=bad,
                message=f"Expected an indented block under '{section_label}:', found {self._describe(bad)}.",
                hint="Indent the section body by 4 spaces.",
            )
            raise _ParseAbort()

    def _expect_dedent(self, section_label: str) -> Token:
        if self._match(TokenType.DEDENT):
            return self._previous()
        if self._check(TokenType.EOF):
            return self._previous()
        bad = self._peek()
        self._error(
            code="SYN030",
            token=bad,
            message=f"Expected end of '{section_label}' block, found {self._describe(bad)}.",
        )
        return self._previous()

    def _expect_line_end(self, context: str) -> None:
        if self._check(TokenType.NEWLINE) or self._check(TokenType.DEDENT) or self._check(TokenType.EOF):
            return
        bad = self._peek()
        self._error(
            code="SYN031",
            token=bad,
            message=f"Unexpected trailing token {bad.lexeme!r} at end of {context}.",
            hint="Put each statement on its own line.",
        )
        self._sync_to_next_line()

    # ------------------------------------------------------------------
    # Error recovery & token cursor utilities
    # ------------------------------------------------------------------

    def _sync_to_next_line(self) -> None:
        while (
            not self._check(TokenType.NEWLINE)
            and not self._check(TokenType.DEDENT)
            and not self._check(TokenType.EOF)
        ):
            self._advance()
        self._skip_newlines()

    def _sync_to_block_end(self) -> None:
        depth = 1
        while not self._check(TokenType.EOF) and depth > 0:
            if self._check(TokenType.INDENT):
                depth += 1
            elif self._check(TokenType.DEDENT):
                depth -= 1
            self._advance()

    def _sync_to_next_section(self) -> None:
        depth = 0
        if not self._check(TokenType.EOF):
            if self._check(TokenType.INDENT):
                depth += 1
            self._advance()

        while not self._check(TokenType.EOF):
            if self._check(TokenType.INDENT):
                depth += 1
                self._advance()
                continue
            if self._check(TokenType.DEDENT):
                if depth > 0:
                    depth -= 1
                self._advance()
                continue
            if depth == 0 and self._peek().type in SECTION_START_TOKENS:
                return
            self._advance()

    def _skip_newlines(self) -> None:
        while self._match(TokenType.NEWLINE):
            pass

    def _check(self, token_type: TokenType) -> bool:
        return self._peek().type == token_type

    def _match(self, token_type: TokenType) -> bool:
        if self._check(token_type):
            self._advance()
            return True
        return False

    def _peek(self) -> Token:
        return self.tokens[self.pos]

    def _previous(self) -> Token:
        return self.tokens[max(0, self.pos - 1)]

    def _advance(self) -> Token:
        tok = self.tokens[self.pos]
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return tok

    def _span_of(self, tok: Token) -> SourceSpan:
        return SourceSpan(
            line=tok.line,
            column=tok.column,
            end_line=tok.line,
            end_column=tok.end_column,
        )

    def _span_from(self, start: Token, end: Token) -> SourceSpan:
        return SourceSpan(
            line=start.line,
            column=start.column,
            end_line=end.line,
            end_column=end.end_column,
        )

    def _describe(self, tok: Token) -> str:
        if tok.type == TokenType.EOF:
            return "end of file"
        if tok.type == TokenType.NEWLINE:
            return "end of line"
        if tok.type == TokenType.INDENT:
            return "indentation"
        if tok.type == TokenType.DEDENT:
            return "dedentation"
        return f"{tok.lexeme!r} ({tok.type.value})"

    def _error(
        self,
        code: str,
        token: Token,
        message: str,
        hint: str | None = None,
    ) -> None:
        self.errors.append(
            Diagnostic(
                stage="parser",
                severity="error",
                code=code,
                message=message,
                line=token.line,
                column=token.column,
                end_column=max(token.end_column, token.column + 1),
                hint=hint,
            )
        )
