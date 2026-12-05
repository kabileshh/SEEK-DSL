"""Static semantic analyzer for the SEEK language.

Walks the AST produced by `parser.py` to enforce declaration completeness,
identifier resolution, uniqueness constraints, numeric domain bounds, time unit
validity, and fallback directive validity.

Stage 1 strictly performs static semantic validation — it does NOT perform
decision planning or execute information sources.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ast_nodes import (
    BudgetSectionNode,
    ComparisonExprNode,
    ConditionExprNode,
    CostClauseNode,
    DeadlineSectionNode,
    DecisionNode,
    DurationClauseNode,
    GoalSectionNode,
    KnowSectionNode,
    LogicalExprNode,
    NeedSectionNode,
    OtherwiseSectionNode,
    ProgramNode,
    ProvidesClauseNode,
    ReliabilityClauseNode,
    SettleWhenSectionNode,
    SourceSectionNode,
    SourceSpan,
)
from lexer import Diagnostic

TIME_UNIT_TO_SECONDS: dict[str, float] = {
    "ms": 0.001,
    "millisecond": 0.001,
    "milliseconds": 0.001,
    "s": 1.0,
    "sec": 1.0,
    "secs": 1.0,
    "second": 1.0,
    "seconds": 1.0,
    "m": 60.0,
    "min": 60.0,
    "mins": 60.0,
    "minute": 60.0,
    "minutes": 60.0,
    "h": 3600.0,
    "hr": 3600.0,
    "hrs": 3600.0,
    "hour": 3600.0,
    "hours": 3600.0,
    "d": 86400.0,
    "day": 86400.0,
    "days": 86400.0,
}

VALID_TIME_UNITS: frozenset[str] = frozenset(TIME_UNIT_TO_SECONDS.keys())


def convert_to_seconds(value: float | int, unit: str) -> float:
    """Convert a duration value with a valid SEEK time unit into seconds."""
    factor = TIME_UNIT_TO_SECONDS[unit.lower()]
    return round(float(value) * factor, 6)

BUILTIN_METRICS: frozenset[str] = frozenset(
    {
        "DECISION_CONFIDENCE",
        "TOTAL_COST",
        "ELAPSED_TIME",
        "INFORMATION_COVERAGE",
    }
)

VALID_FALLBACK_ACTIONS: frozenset[str] = frozenset(
    {
        "DEFER_TO_HUMAN",
        "ESCALATE",
        "ABORT",
        "RETRY",
        "USE_DEFAULT",
        "REQUEST_MORE_BUDGET",
    }
)


@dataclass
class SymbolTable:
    """Validated symbol table extracted from a SEEK decision program."""

    decision_name: str = ""
    goal: str | None = None
    know: dict[str, dict[str, Any]] = field(default_factory=dict)
    need: list[str] = field(default_factory=list)
    sources: dict[str, dict[str, Any]] = field(default_factory=dict)
    budget: float | int | None = None
    deadline: dict[str, Any] | None = None
    otherwise: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "decision_name": self.decision_name,
            "goal": self.goal,
            "know": self.know,
            "need": self.need,
            "sources": self.sources,
            "budget": self.budget,
            "deadline": self.deadline,
            "otherwise": self.otherwise,
        }


class SemanticAnalyzer:
    """Multi-pass static semantic validator for SEEK ASTs."""

    def __init__(self) -> None:
        self.diagnostics: list[Diagnostic] = []
        self.symbols: SymbolTable = SymbolTable()

    def analyze(self, program: ProgramNode | None) -> tuple[SymbolTable, list[Diagnostic]]:
        """Validate a parsed ProgramNode and return (symbol_table, diagnostics)."""
        self.diagnostics = []
        self.symbols = SymbolTable()

        if program is None or program.decision is None:
            self._error(
                code="SEM001",
                message="Malformed program: missing valid DECISION declaration.",
                span=SourceSpan(1, 1, 1, 2),
                hint="Declare a decision header such as 'DECISION EmergencyResponse'.",
            )
            return self.symbols, self.diagnostics

        decision = program.decision
        self._validate_decision_header(decision)
        self._validate_sections(decision)
        return self.symbols, self.diagnostics

    def _validate_decision_header(self, decision: DecisionNode) -> None:
        name = decision.name.name
        if not name or name == "<missing>":
            self._error(
                code="SEM001",
                message="Malformed DECISION declaration: missing decision name.",
                span=decision.name.span,
                hint="Provide a valid identifier after DECISION.",
            )
            return
        self.symbols.decision_name = name

    def _validate_sections(self, decision: DecisionNode) -> None:
        goals: list[GoalSectionNode] = []
        knows: list[KnowSectionNode] = []
        needs: list[NeedSectionNode] = []
        sources: list[SourceSectionNode] = []
        budgets: list[BudgetSectionNode] = []
        deadlines: list[DeadlineSectionNode] = []
        settles: list[SettleWhenSectionNode] = []
        otherwises: list[OtherwiseSectionNode] = []

        for section in decision.sections:
            if isinstance(section, GoalSectionNode):
                goals.append(section)
            elif isinstance(section, KnowSectionNode):
                knows.append(section)
            elif isinstance(section, NeedSectionNode):
                needs.append(section)
            elif isinstance(section, SourceSectionNode):
                sources.append(section)
            elif isinstance(section, BudgetSectionNode):
                budgets.append(section)
            elif isinstance(section, DeadlineSectionNode):
                deadlines.append(section)
            elif isinstance(section, SettleWhenSectionNode):
                settles.append(section)
            elif isinstance(section, OtherwiseSectionNode):
                otherwises.append(section)

        # Check required & singleton section constraints
        self._check_singleton_section("GOAL", goals, decision.span, required=True)
        self._check_singleton_section("KNOW", knows, decision.span, required=False)
        self._check_singleton_section("NEED", needs, decision.span, required=True)
        self._check_singleton_section("BUDGET", budgets, decision.span, required=True)
        self._check_singleton_section("DEADLINE", deadlines, decision.span, required=True)
        self._check_singleton_section("SETTLE WHEN", settles, decision.span, required=True)
        self._check_singleton_section("OTHERWISE", otherwises, decision.span, required=True)

        # Pass 1: Declarations (GOAL, KNOW, NEED)
        if goals:
            self._validate_goal(goals[0])

        know_names: dict[str, SourceSpan] = {}
        if knows:
            self._validate_know(knows[0], know_names)

        need_names: dict[str, SourceSpan] = {}
        if needs:
            self._validate_need(needs[0], know_names, need_names)

        # Pass 2: Sources & reference resolution against NEED
        provided_items: set[str] = set()
        if not sources:
            self._error(
                code="SEM002",
                message="Decision declares no SOURCE blocks; at least one information source is required.",
                span=decision.span,
                hint="Add one or more 'SOURCE <Name>:' blocks providing the needed information.",
            )
        else:
            self._validate_sources(sources, need_names, provided_items)

        # Check whether every NEED item has at least one covering SOURCE
        for need_item, span in need_names.items():
            if need_item not in provided_items:
                self._warning(
                    code="SEM101",
                    message=f"Needed information '{need_item}' is not provided by any declared SOURCE.",
                    span=span,
                    hint=f"Add a SOURCE block with 'PROVIDES {need_item}'.",
                )

        # Pass 3: Constraints & settlement rules (BUDGET, DEADLINE, SETTLE WHEN, OTHERWISE)
        if budgets:
            self._validate_budget(budgets[0])
        if deadlines:
            self._validate_deadline(deadlines[0])
        if settles:
            self._validate_settle_when(settles[0], know_names, need_names)
        if otherwises:
            self._validate_otherwise(otherwises[0])

    def _check_singleton_section(
        self,
        label: str,
        occurrences: list[Any],
        decision_span: SourceSpan,
        required: bool,
    ) -> None:
        if required and len(occurrences) == 0:
            self._error(
                code="SEM003",
                message=f"Missing required '{label}' section in DECISION.",
                span=decision_span,
                hint=f"Add a '{label}:' section to complete the decision specification.",
            )
        elif len(occurrences) > 1:
            for extra in occurrences[1:]:
                self._error(
                    code="SEM004",
                    message=f"Duplicate '{label}' section; '{label}' may only be declared once per DECISION.",
                    span=extra.span,
                    hint=f"Merge or remove the duplicate '{label}:' block.",
                )

    def _validate_goal(self, goal: GoalSectionNode) -> None:
        if not goal.description.strip():
            self._error(
                code="SEM005",
                message="GOAL section must contain a non-empty objective description.",
                span=goal.span,
                hint="Describe the decision goal on an indented line below GOAL:.",
            )
            return
        self.symbols.goal = goal.description

    def _validate_know(
        self,
        know: KnowSectionNode,
        know_names: dict[str, SourceSpan],
    ) -> None:
        if not know.entries:
            self._warning(
                code="SEM102",
                message="KNOW section is empty.",
                span=know.span,
                hint="Add known facts (e.g., IncidentType = \"Accident\") or omit the KNOW section.",
            )
            return

        for entry in know.entries:
            ident = entry.name.name
            if ident in know_names:
                first = know_names[ident]
                self._error(
                    code="SEM006",
                    message=f"Duplicate KNOW declaration '{ident}' (already declared on line {first.line}).",
                    span=entry.name.span,
                    hint="Each known fact identifier must be unique.",
                )
                continue
            know_names[ident] = entry.name.span
            self.symbols.know[ident] = {
                "value": entry.value.value,
                "type": entry.value.value_type,
                "line": entry.name.span.line,
            }

    def _validate_need(
        self,
        need: NeedSectionNode,
        know_names: dict[str, SourceSpan],
        need_names: dict[str, SourceSpan],
    ) -> None:
        if not need.items:
            self._error(
                code="SEM007",
                message="NEED section must declare at least one required information item.",
                span=need.span,
                hint="List one or more information identifiers inside NEED:.",
            )
            return

        for item in need.items:
            ident = item.name
            if ident in need_names:
                first = need_names[ident]
                self._error(
                    code="SEM008",
                    message=f"Duplicate NEED declaration '{ident}' (already declared on line {first.line}).",
                    span=item.span,
                    hint="Remove the duplicate information identifier from NEED.",
                )
                continue
            if ident in know_names:
                first = know_names[ident]
                self._error(
                    code="SEM009",
                    message=f"Identifier '{ident}' is declared in both KNOW (line {first.line}) and NEED.",
                    span=item.span,
                    hint="Remove it from NEED if it is already known, or rename one of the identifiers.",
                )
                continue
            need_names[ident] = item.span
            self.symbols.need.append(ident)

    def _validate_sources(
        self,
        sources: list[SourceSectionNode],
        need_names: dict[str, SourceSpan],
        provided_items: set[str],
    ) -> None:
        seen_sources: dict[str, SourceSpan] = {}

        for src in sources:
            src_name = src.name.name
            if src_name in seen_sources:
                first = seen_sources[src_name]
                self._error(
                    code="SEM010",
                    message=f"Duplicate SOURCE declaration '{src_name}' (already declared on line {first.line}).",
                    span=src.name.span,
                    hint="Give each information source a unique name.",
                )
                continue
            seen_sources[src_name] = src.name.span

            provides_list: list[ProvidesClauseNode] = []
            cost_list: list[CostClauseNode] = []
            reliability_list: list[ReliabilityClauseNode] = []
            duration_list: list[DurationClauseNode] = []

            for attr in src.attributes:
                if isinstance(attr, ProvidesClauseNode):
                    provides_list.append(attr)
                elif isinstance(attr, CostClauseNode):
                    cost_list.append(attr)
                elif isinstance(attr, ReliabilityClauseNode):
                    reliability_list.append(attr)
                elif isinstance(attr, DurationClauseNode):
                    duration_list.append(attr)

            # Check required clauses on SOURCE
            if not provides_list:
                self._error(
                    code="SEM011",
                    message=f"SOURCE '{src_name}' is missing a required 'PROVIDES' clause.",
                    span=src.name.span,
                    hint="Specify which NEED item this source provides (e.g., PROVIDES IncidentLocation).",
                )
            if not cost_list:
                self._error(
                    code="SEM012",
                    message=f"SOURCE '{src_name}' is missing a required 'COST' clause.",
                    span=src.name.span,
                    hint="Add a non-negative COST clause (e.g., COST 5).",
                )
            elif len(cost_list) > 1:
                for dup_cost in cost_list[1:]:
                    self._error(
                        code="SEM013",
                        message=f"Duplicate COST clause in SOURCE '{src_name}'.",
                        span=dup_cost.span,
                        hint="Declare COST only once per SOURCE.",
                    )

            if not reliability_list:
                self._error(
                    code="SEM014",
                    message=f"SOURCE '{src_name}' is missing a required 'RELIABILITY' clause.",
                    span=src.name.span,
                    hint="Add a RELIABILITY value between 0.0 and 1.0 (e.g., RELIABILITY 0.95).",
                )
            elif len(reliability_list) > 1:
                for dup_rel in reliability_list[1:]:
                    self._error(
                        code="SEM015",
                        message=f"Duplicate RELIABILITY clause in SOURCE '{src_name}'.",
                        span=dup_rel.span,
                        hint="Declare RELIABILITY only once per SOURCE.",
                    )

            if len(duration_list) > 1:
                for dup_dur in duration_list[1:]:
                    self._error(
                        code="SEM028",
                        message=f"Duplicate DURATION clause in SOURCE '{src_name}'.",
                        span=dup_dur.span,
                        hint="Declare DURATION at most once per SOURCE.",
                    )

            # Validate PROVIDES targets
            seen_provides_in_src: set[str] = set()
            valid_provides: list[str] = []
            for p in provides_list:
                target = p.target.name
                if target in seen_provides_in_src:
                    self._error(
                        code="SEM016",
                        message=f"Duplicate PROVIDES '{target}' inside SOURCE '{src_name}'.",
                        span=p.target.span,
                        hint="List each provided information item once per SOURCE.",
                    )
                    continue
                seen_provides_in_src.add(target)

                if target not in need_names:
                    self._error(
                        code="SEM017",
                        message=f"Undefined reference '{target}' in SOURCE '{src_name}' PROVIDES clause; not declared in NEED.",
                        span=p.target.span,
                        hint=f"Declare '{target}' in the NEED section or fix the spelling.",
                    )
                else:
                    provided_items.add(target)
                    valid_provides.append(target)

            # Validate COST >= 0
            cost_val: float | int | None = None
            if cost_list:
                raw_cost = cost_list[0].amount.value
                if isinstance(raw_cost, (int, float)) and raw_cost < 0:
                    self._error(
                        code="SEM018",
                        message=f"Invalid negative COST ({raw_cost}) in SOURCE '{src_name}'; cost must be >= 0.",
                        span=cost_list[0].amount.span,
                        hint="Use a zero or positive numeric cost.",
                    )
                else:
                    cost_val = raw_cost

            # Validate RELIABILITY in [0.0, 1.0]
            rel_val: float | int | None = None
            if reliability_list:
                raw_rel = reliability_list[0].score.value
                if isinstance(raw_rel, (int, float)) and (raw_rel < 0.0 or raw_rel > 1.0):
                    self._error(
                        code="SEM019",
                        message=f"Invalid RELIABILITY ({raw_rel}) in SOURCE '{src_name}'; reliability must be between 0.0 and 1.0.",
                        span=reliability_list[0].score.span,
                        hint="Express reliability as a probability between 0.0 and 1.0 (e.g., 0.95).",
                    )
                else:
                    rel_val = raw_rel

            # Validate optional DURATION >= 0 and valid time unit
            dur_dict: dict[str, Any] | None = None
            dur_seconds: float = 0.0
            if duration_list:
                raw_dur = duration_list[0].duration.value
                raw_unit = duration_list[0].unit.name
                dur_valid = True
                if isinstance(raw_dur, (int, float)) and raw_dur < 0:
                    dur_valid = False
                    self._error(
                        code="SEM029",
                        message=f"Invalid negative DURATION ({raw_dur}) in SOURCE '{src_name}'; duration must be >= 0.",
                        span=duration_list[0].duration.span,
                        hint="Use a zero or positive execution duration (e.g., DURATION 4 seconds).",
                    )
                if raw_unit.lower() not in VALID_TIME_UNITS:
                    dur_valid = False
                    self._error(
                        code="SEM030",
                        message=f"Unknown time unit '{raw_unit}' in SOURCE '{src_name}' DURATION clause.",
                        span=duration_list[0].unit.span,
                        hint="Supported time units include milliseconds, seconds, minutes, hours, and days.",
                    )
                if dur_valid and isinstance(raw_dur, (int, float)):
                    dur_seconds = convert_to_seconds(raw_dur, raw_unit)
                    dur_dict = {
                        "duration": raw_dur,
                        "unit": raw_unit,
                        "seconds": dur_seconds,
                    }

            self.symbols.sources[src_name] = {
                "provides": valid_provides,
                "cost": cost_val,
                "reliability": rel_val,
                "duration": dur_dict,
                "duration_seconds": dur_seconds,
                "line": src.name.span.line,
            }

    def _validate_budget(self, budget: BudgetSectionNode) -> None:
        val = budget.amount.value
        if isinstance(val, (int, float)) and val < 0:
            self._error(
                code="SEM020",
                message=f"Invalid negative BUDGET ({val}); budget must be >= 0.",
                span=budget.amount.span,
                hint="Specify a non-negative budget limit.",
            )
            return
        self.symbols.budget = val

    def _validate_deadline(self, deadline: DeadlineSectionNode) -> None:
        dur = deadline.duration.value
        unit = deadline.unit.name

        if isinstance(dur, (int, float)) and dur <= 0:
            self._error(
                code="SEM021",
                message=f"Invalid DEADLINE duration ({dur}); deadline must be strictly greater than 0.",
                span=deadline.duration.span,
                hint="Specify a positive duration such as '30 seconds'.",
            )

        if unit.lower() not in VALID_TIME_UNITS:
            self._error(
                code="SEM022",
                message=f"Unknown time unit '{unit}' in DEADLINE.",
                span=deadline.unit.span,
                hint="Supported time units include milliseconds, seconds, minutes, hours, and days.",
            )

        self.symbols.deadline = {"duration": dur, "unit": unit}

    def _validate_settle_when(
        self,
        settle: SettleWhenSectionNode,
        know_names: dict[str, SourceSpan],
        need_names: dict[str, SourceSpan],
    ) -> None:
        self._validate_condition(settle.condition, know_names, need_names)

    def _validate_condition(
        self,
        expr: ConditionExprNode,
        know_names: dict[str, SourceSpan],
        need_names: dict[str, SourceSpan],
    ) -> None:
        if isinstance(expr, LogicalExprNode):
            self._validate_condition(expr.left, know_names, need_names)
            self._validate_condition(expr.right, know_names, need_names)
            return

        if isinstance(expr, ComparisonExprNode):
            lhs = expr.left.name
            if (
                lhs not in BUILTIN_METRICS
                and lhs not in know_names
                and lhs not in need_names
            ):
                self._error(
                    code="SEM023",
                    message=f"Undefined identifier '{lhs}' in SETTLE WHEN condition.",
                    span=expr.left.span,
                    hint="Use a built-in metric (e.g., DECISION_CONFIDENCE) or a declared KNOW/NEED identifier.",
                )

            if lhs == "DECISION_CONFIDENCE":
                if expr.right.value_type not in ("integer", "float"):
                    self._error(
                        code="SEM024",
                        message=f"DECISION_CONFIDENCE must be compared against a numeric probability, found {expr.right.value_type}.",
                        span=expr.right.span,
                        hint="Example: DECISION_CONFIDENCE >= 0.90",
                    )
                else:
                    threshold = float(expr.right.value)
                    if threshold < 0.0 or threshold > 1.0:
                        self._error(
                            code="SEM025",
                            message=f"Invalid DECISION_CONFIDENCE threshold ({threshold}); must be between 0.0 and 1.0.",
                            span=expr.right.span,
                            hint="Provide a confidence threshold in [0.0, 1.0], such as 0.90.",
                        )

            if lhs == "INFORMATION_COVERAGE":
                if expr.right.value_type in ("integer", "float"):
                    val = float(expr.right.value)
                    if val < 0.0 or val > 1.0:
                        self._error(
                            code="SEM025",
                            message=f"Invalid INFORMATION_COVERAGE threshold ({val}); must be between 0.0 and 1.0.",
                            span=expr.right.span,
                        )

            if expr.right.value_type == "identifier":
                rhs_ident = str(expr.right.value)
                if (
                    rhs_ident not in BUILTIN_METRICS
                    and rhs_ident not in know_names
                    and rhs_ident not in need_names
                ):
                    self._error(
                        code="SEM026",
                        message=f"Undefined identifier '{rhs_ident}' on right side of SETTLE WHEN comparison.",
                        span=expr.right.span,
                        hint="Quote string values or reference a declared identifier.",
                    )

    def _validate_otherwise(self, otherwise: OtherwiseSectionNode) -> None:
        action = otherwise.action.name
        if action not in VALID_FALLBACK_ACTIONS:
            allowed = ", ".join(sorted(VALID_FALLBACK_ACTIONS))
            self._error(
                code="SEM027",
                message=f"Unknown fallback directive '{action}' in OTHERWISE section.",
                span=otherwise.action.span,
                hint=f"Supported directives: {allowed}.",
            )
            return
        self.symbols.otherwise = action

    # ------------------------------------------------------------------
    # Diagnostic helpers
    # ------------------------------------------------------------------

    def _error(
        self,
        code: str,
        message: str,
        span: SourceSpan,
        hint: str | None = None,
    ) -> None:
        self.diagnostics.append(
            Diagnostic(
                stage="semantic",
                severity="error",
                code=code,
                message=message,
                line=span.line,
                column=span.column,
                end_column=max(span.end_column, span.column + 1),
                hint=hint,
            )
        )

    def _warning(
        self,
        code: str,
        message: str,
        span: SourceSpan,
        hint: str | None = None,
    ) -> None:
        self.diagnostics.append(
            Diagnostic(
                stage="semantic",
                severity="warning",
                code=code,
                message=message,
                line=span.line,
                column=span.column,
                end_column=max(span.end_column, span.column + 1),
                hint=hint,
            )
        )
