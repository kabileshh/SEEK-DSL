"""SEEK Decision Runtime Orchestrator (Milestone 2).

Implements the deterministic execution lifecycle:
    PARSE -> VALIDATE -> PLAN -> EXECUTE -> UPDATE KNOWLEDGE -> REEVALUATE

Strictly deterministic pure-Python runtime:
- Never uses eval() or exec().
- Never invokes Gemini or any LLM.
- Associates each acquired required fact with its source reliability.
- Computes decision confidence as the minimum reliability across all required facts
  (missing required facts contribute 0.0 reliability and are never treated as reliable).
- Settles ONLY when ALL required facts are acquired AND SETTLE WHEN evaluates to true.
- Otherwise continues planning or executes the declared OTHERWISE fallback action.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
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
    count_ast_nodes,
)
from lexer import Diagnostic, Lexer
from parser import Parser
from planner import DecisionPlanner, EPSILON, SourceSpec
from semantic import SemanticAnalyzer, convert_to_seconds
from source_executor import (
    SimulatedFixture,
    SimulatedSourceAdapter,
    SourceExecutionResult,
    SourceExecutor,
    build_fixture_registry,
)


@dataclass(frozen=True)
class FactEvidence:
    """Evidence record binding an acquired required fact to its providing source."""

    fact: str
    value: Any
    source_name: str
    reliability: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "fact": self.fact,
            "value": self.value,
            "source_name": self.source_name,
            "reliability": self.reliability,
        }


def compute_decision_confidence(
    required_facts: list[str],
    evidence: dict[str, FactEvidence],
) -> tuple[float, float | None, float]:
    """Compute (decision_confidence, acquired_min_reliability, information_coverage).

    Confidence model:
    - Each acquired required fact carries the reliability of its supporting source.
    - Missing required facts are NEVER treated as reliable evidence (reliability = 0.0).
    - Decision confidence is the minimum reliability across all required facts:
        * 0.0 whenever any required fact is missing.
        * min(evidence[f].reliability for f in required_facts) when all required facts
          have been acquired.
    - Reliabilities are never averaged.
    """
    if not required_facts:
        return 0.0, None, 0.0

    acquired_reliabilities = [
        evidence[f].reliability for f in required_facts if f in evidence
    ]
    coverage = round(len(acquired_reliabilities) / len(required_facts), 6)
    acquired_min = (
        round(min(acquired_reliabilities), 6) if acquired_reliabilities else None
    )

    if len(acquired_reliabilities) < len(required_facts):
        return 0.0, acquired_min, coverage

    return round(min(acquired_reliabilities), 6), acquired_min, coverage


def evaluate_condition_ast(
    expr: ConditionExprNode,
    metrics: dict[str, Any],
    knowledge: dict[str, Any],
) -> tuple[bool, str]:
    """Safely evaluate a SETTLE WHEN AST condition without eval() or exec()."""
    if isinstance(expr, LogicalExprNode):
        left_val, left_desc = evaluate_condition_ast(expr.left, metrics, knowledge)
        right_val, right_desc = evaluate_condition_ast(expr.right, metrics, knowledge)
        if expr.operator == "AND":
            result = left_val and right_val
        else:
            result = left_val or right_val
        return result, f"({left_desc}) {expr.operator} ({right_desc}) => {result}"

    if isinstance(expr, ComparisonExprNode):
        lhs_name = expr.left.name
        if lhs_name in metrics:
            lhs_val = metrics[lhs_name]
        elif lhs_name in knowledge:
            lhs_val = knowledge[lhs_name]
        else:
            return False, f"{lhs_name} (unacquired) {expr.operator} {expr.right.raw} => False"

        if expr.right.value_type == "identifier":
            rhs_name = str(expr.right.value)
            if rhs_name in metrics:
                rhs_val = metrics[rhs_name]
            elif rhs_name in knowledge:
                rhs_val = knowledge[rhs_name]
            else:
                return False, f"{lhs_name} ({lhs_val!r}) {expr.operator} {rhs_name} (unacquired) => False"
        else:
            rhs_val = expr.right.value

        op = expr.operator
        try:
            if op == "==":
                res = lhs_val == rhs_val
            elif op == "!=":
                res = lhs_val != rhs_val
            elif op == ">=":
                res = float(lhs_val) >= float(rhs_val) - EPSILON
            elif op == "<=":
                res = float(lhs_val) <= float(rhs_val) + EPSILON
            elif op == ">":
                res = float(lhs_val) > float(rhs_val) + EPSILON
            elif op == "<":
                res = float(lhs_val) < float(rhs_val) - EPSILON
            else:
                res = False
        except (TypeError, ValueError):
            res = False

        lhs_fmt = f"{lhs_val:.2f}" if isinstance(lhs_val, float) else repr(lhs_val)
        return res, f"{lhs_name} ({lhs_fmt}) {op} {expr.right.raw} => {res}"

    return False, "Unsupported condition expression => False"


class SeekRuntime:
    """Deterministic runtime engine executing validated SEEK ASTs."""

    def __init__(
        self,
        planner: DecisionPlanner | None = None,
        executor: SourceExecutor | None = None,
    ) -> None:
        self.planner: DecisionPlanner = planner or DecisionPlanner()
        self.executor: SourceExecutor = executor or SourceExecutor(
            SimulatedSourceAdapter()
        )

    def run_source(
        self,
        source: str,
        fixture_overrides: dict[str, dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Run full PARSE -> VALIDATE -> PLAN -> EXECUTE -> REEVALUATE lifecycle."""
        started = time.perf_counter()

        # Stage 1: Lexer
        lexer = Lexer(source)
        tokens, lexer_errors = lexer.tokenize()
        lexer_passed = len(lexer_errors) == 0

        # Stage 2: Parser
        program: ProgramNode | None = None
        ast_dict: dict[str, Any] | None = None
        parser_errors: list[Diagnostic] = []
        parser_status = "skipped"
        node_count = 0

        if lexer_passed:
            parser = Parser(tokens)
            program, parser_errors = parser.parse()
            if program is not None:
                ast_dict = program.to_dict()
                node_count = count_ast_nodes(ast_dict)
            parser_status = "passed" if len(parser_errors) == 0 else "failed"

        # Stage 3: Semantic validation
        semantic_diagnostics: list[Diagnostic] = []
        symbol_table_dict: dict[str, Any] | None = None
        semantic_status = "skipped"

        if lexer_passed and len(parser_errors) == 0 and program is not None:
            analyzer = SemanticAnalyzer()
            symbols, semantic_diagnostics = analyzer.analyze(program)
            symbol_table_dict = symbols.to_dict()
            sem_errors = [d for d in semantic_diagnostics if d.severity == "error"]
            semantic_status = "passed" if len(sem_errors) == 0 else "failed"

        all_diagnostics = [*lexer_errors, *parser_errors, *semantic_diagnostics]
        all_diagnostics.sort(
            key=lambda d: (d.line, d.column, 0 if d.severity == "error" else 1)
        )
        error_count = sum(1 for d in all_diagnostics if d.severity == "error")
        warning_count = sum(1 for d in all_diagnostics if d.severity == "warning")

        base_stages = {
            "lexer": {
                "status": "passed" if lexer_passed else "failed",
                "token_count": len(tokens),
                "error_count": len(lexer_errors),
            },
            "parser": {
                "status": parser_status,
                "node_count": node_count,
                "error_count": len(parser_errors),
            },
            "semantic": {
                "status": semantic_status,
                "error_count": sum(
                    1 for d in semantic_diagnostics if d.severity == "error"
                ),
                "warning_count": sum(
                    1 for d in semantic_diagnostics if d.severity == "warning"
                ),
            },
        }

        if error_count > 0 or program is None or program.decision is None:
            elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
            return {
                "valid": False,
                "duration_ms": elapsed_ms,
                "parsing_status": parser_status,
                "semantic_status": semantic_status,
                "execution_status": "skipped",
                "final_outcome": "VALIDATION_FAILED",
                "outcome_reason": "Execution did not start because lexical, syntax, or semantic validation failed.",
                "fallback_action": None,
                "decision_name": None,
                "goal": None,
                "decision_confidence": 0.0,
                "acquired_evidence_min_reliability": None,
                "information_coverage": 0.0,
                "initial_knowledge": {},
                "acquired_knowledge": {},
                "evidence": {},
                "required_facts": [],
                "missing_facts": [],
                "selected_sources": [],
                "executed_sources": [],
                "budget": {
                    "initial": 0.0,
                    "spent": 0.0,
                    "remaining": 0.0,
                },
                "deadline": {
                    "initial_seconds": 0.0,
                    "elapsed_seconds": 0.0,
                    "remaining_seconds": 0.0,
                    "unit": "seconds",
                },
                "execution_trace": [],
                "summary": {
                    "error_count": error_count,
                    "warning_count": warning_count,
                    "token_count": len(tokens),
                    "ast_node_count": node_count,
                },
                "stages": {
                    **base_stages,
                    "runtime": {
                        "status": "skipped",
                        "outcome": "VALIDATION_FAILED",
                        "cycles": 0,
                    },
                },
                "tokens": [t.to_dict() for t in tokens],
                "ast": ast_dict,
                "symbol_table": symbol_table_dict,
                "diagnostics": [d.to_dict() for d in all_diagnostics],
            }

        # Execute validated AST using either custom fixture overrides or the configured executor
        executor = self.executor
        if fixture_overrides is not None:
            registry = build_fixture_registry(fixture_overrides)
            executor = SourceExecutor(SimulatedSourceAdapter(registry))

        exec_payload = self._execute_decision_ast(program.decision, executor)
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)

        return {
            "valid": True,
            "duration_ms": elapsed_ms,
            "parsing_status": parser_status,
            "semantic_status": semantic_status,
            **exec_payload,
            "summary": {
                "error_count": error_count,
                "warning_count": warning_count,
                "token_count": len(tokens),
                "ast_node_count": node_count,
            },
            "stages": {
                **base_stages,
                "runtime": {
                    "status": "passed"
                    if exec_payload["final_outcome"] == "SETTLED"
                    else "deferred",
                    "outcome": exec_payload["final_outcome"],
                    "cycles": exec_payload["cycles_executed"],
                },
            },
            "tokens": [t.to_dict() for t in tokens],
            "ast": ast_dict,
            "symbol_table": symbol_table_dict,
            "diagnostics": [d.to_dict() for d in all_diagnostics],
        }

    def execute_program(
        self,
        program: ProgramNode,
        fixtures: dict[str, SimulatedFixture] | None = None,
    ) -> dict[str, Any]:
        """Directly execute a validated ProgramNode (convenient for unit testing)."""
        if program.decision is None:
            raise ValueError("Cannot execute a ProgramNode without a DecisionNode.")
        executor = (
            SourceExecutor(SimulatedSourceAdapter(fixtures))
            if fixtures is not None
            else self.executor
        )
        return self._execute_decision_ast(program.decision, executor)

    # ------------------------------------------------------------------
    # Core AST execution loop
    # ------------------------------------------------------------------

    def _execute_decision_ast(
        self,
        decision: DecisionNode,
        executor: SourceExecutor,
    ) -> dict[str, Any]:
        goal_text = ""
        initial_knowledge: dict[str, Any] = {}
        required_facts: list[str] = []
        source_specs: list[SourceSpec] = []
        initial_budget = 0.0
        initial_deadline_seconds = 0.0
        deadline_unit = "seconds"
        settle_condition: ConditionExprNode | None = None
        fallback_action = "DEFER_TO_HUMAN"

        for section in decision.sections:
            if isinstance(section, GoalSectionNode):
                goal_text = section.description
            elif isinstance(section, KnowSectionNode):
                for entry in section.entries:
                    initial_knowledge[entry.name.name] = entry.value.value
            elif isinstance(section, NeedSectionNode):
                required_facts = [item.name for item in section.items]
            elif isinstance(section, SourceSectionNode):
                source_specs.append(self._extract_source_spec(section))
            elif isinstance(section, BudgetSectionNode):
                initial_budget = float(section.amount.value)
            elif isinstance(section, DeadlineSectionNode):
                deadline_unit = section.unit.name
                initial_deadline_seconds = convert_to_seconds(
                    section.duration.value, section.unit.name
                )
            elif isinstance(section, SettleWhenSectionNode):
                settle_condition = section.condition
            elif isinstance(section, OtherwiseSectionNode):
                fallback_action = section.action.name

        # Mutable runtime state
        knowledge: dict[str, Any] = dict(initial_knowledge)
        acquired_knowledge: dict[str, Any] = {}
        evidence: dict[str, FactEvidence] = {}
        attempted_sources: set[str] = set()
        selected_source_names: list[str] = []
        executed_results: list[SourceExecutionResult] = []

        remaining_budget = initial_budget
        remaining_deadline = initial_deadline_seconds
        spent_budget = 0.0
        elapsed_time = 0.0

        trace: list[dict[str, Any]] = []
        step_counter = 1

        def next_step() -> int:
            nonlocal step_counter
            val = step_counter
            step_counter += 1
            return val

        missing_facts = [f for f in required_facts if f not in evidence]
        confidence, acquired_min, coverage = compute_decision_confidence(
            required_facts, evidence
        )

        trace.append(
            {
                "step": next_step(),
                "phase": "INITIALIZE",
                "title": f"Initialized decision '{decision.name.name}'",
                "detail": (
                    f"Loaded {len(initial_knowledge)} initial known fact(s) and "
                    f"{len(required_facts)} required fact(s) under budget {round(initial_budget, 4)} "
                    f"and deadline {round(initial_deadline_seconds, 4)}s."
                ),
                "initial_knowledge": dict(initial_knowledge),
                "missing_facts": list(missing_facts),
                "decision_confidence": confidence,
                "remaining_budget": round(remaining_budget, 6),
                "remaining_deadline_seconds": round(remaining_deadline, 6),
            }
        )

        final_outcome = "DEFERRED"
        outcome_reason = ""
        cycles_executed = 0
        max_cycles = max(len(source_specs) + 2, 2)

        while cycles_executed < max_cycles:
            missing_facts = [f for f in required_facts if f not in evidence]
            confidence, acquired_min, coverage = compute_decision_confidence(
                required_facts, evidence
            )

            # Check whether settlement is already satisfied before planning another cycle
            if len(missing_facts) == 0 and settle_condition is not None:
                metrics = {
                    "DECISION_CONFIDENCE": confidence,
                    "TOTAL_COST": round(spent_budget, 6),
                    "ELAPSED_TIME": round(elapsed_time, 6),
                    "INFORMATION_COVERAGE": coverage,
                }
                cond_ok, cond_desc = evaluate_condition_ast(
                    settle_condition, metrics, knowledge
                )
                if cond_ok:
                    final_outcome = "SETTLED"
                    outcome_reason = (
                        f"All {len(required_facts)} required fact(s) acquired and "
                        f"SETTLE WHEN evaluated to true ({cond_desc})."
                    )
                    break
                else:
                    final_outcome = "DEFERRED"
                    outcome_reason = (
                        f"All {len(required_facts)} required fact(s) were acquired, "
                        f"but SETTLE WHEN evaluated to false ({cond_desc}). "
                        f"Invoking fallback '{fallback_action}'."
                    )
                    break

            cycles_executed += 1
            unattempted = [
                s for s in source_specs if s.name not in attempted_sources
            ]

            # PLAN
            plan = self.planner.plan(
                missing_facts=missing_facts,
                available_sources=unattempted,
                remaining_budget=remaining_budget,
                remaining_deadline_seconds=remaining_deadline,
            )

            trace.append(
                {
                    "step": next_step(),
                    "cycle": cycles_executed,
                    "phase": "PLAN",
                    "title": (
                        f"Cycle {cycles_executed}: Planned {', '.join(s.name for s in plan.selected_sources)}"
                        if plan.feasible
                        else f"Cycle {cycles_executed}: No feasible source plan"
                    ),
                    "detail": plan.selection_reason
                    if plan.feasible
                    else (plan.no_plan_reason or "No feasible plan available."),
                    "missing_facts": list(missing_facts),
                    "considered_sources": [c.to_dict() for c in plan.considered_sources],
                    "selected_sources": [s.name for s in plan.selected_sources],
                    "planned_cost": plan.planned_cost,
                    "planned_duration_seconds": plan.planned_duration_seconds,
                    "candidate_combinations_evaluated": plan.candidate_combinations_evaluated,
                    "rejected_combinations_count": plan.rejected_combinations_count,
                    "remaining_budget": round(remaining_budget, 6),
                    "remaining_deadline_seconds": round(remaining_deadline, 6),
                }
            )

            if not plan.feasible or not plan.selected_sources:
                final_outcome = "DEFERRED"
                outcome_reason = (
                    f"{plan.no_plan_reason or 'No feasible source plan remains.'} "
                    f"Missing required fact(s): {', '.join(missing_facts)}. "
                    f"Invoking fallback '{fallback_action}'."
                )
                break

            # EXECUTE planned sources sequentially (deterministic order)
            deadline_exceeded_during_exec = False
            budget_exceeded_during_exec = False

            for spec in plan.selected_sources:
                if spec.name in attempted_sources:
                    continue
                attempted_sources.add(spec.name)
                selected_source_names.append(spec.name)

                exec_result = executor.execute_source(spec, knowledge)
                executed_results.append(exec_result)

                spent_budget = round(spent_budget + exec_result.cost_incurred, 6)
                remaining_budget = round(initial_budget - spent_budget, 6)
                elapsed_time = round(elapsed_time + exec_result.duration_seconds, 6)
                remaining_deadline = round(initial_deadline_seconds - elapsed_time, 6)

                newly_acquired: dict[str, Any] = {}
                if exec_result.status == "success":
                    for fact_name, fact_val in exec_result.acquired_values.items():
                        knowledge[fact_name] = fact_val
                        acquired_knowledge[fact_name] = fact_val
                        newly_acquired[fact_name] = fact_val

                        if fact_name in required_facts:
                            prev = evidence.get(fact_name)
                            if prev is None or exec_result.reliability > prev.reliability:
                                evidence[fact_name] = FactEvidence(
                                    fact=fact_name,
                                    value=fact_val,
                                    source_name=exec_result.source_name,
                                    reliability=exec_result.reliability,
                                )

                trace.append(
                    {
                        "step": next_step(),
                        "cycle": cycles_executed,
                        "phase": "EXECUTE",
                        "title": (
                            f"Executed '{exec_result.source_name}' (succeeded)"
                            if exec_result.status == "success"
                            else f"Executed '{exec_result.source_name}' (failed)"
                        ),
                        "detail": (
                            f"Acquired {', '.join(f'{k}={v!r}' for k, v in newly_acquired.items())} "
                            f"at reliability {exec_result.reliability:.2f} "
                            f"(cost {exec_result.cost_incurred}, duration {exec_result.duration_seconds}s)."
                            if exec_result.status == "success"
                            else f"Source failed: {exec_result.error} "
                            f"(cost {exec_result.cost_incurred}, duration {exec_result.duration_seconds}s)."
                        ),
                        "source_result": exec_result.to_dict(),
                        "newly_acquired": newly_acquired,
                        "remaining_budget": remaining_budget,
                        "remaining_deadline_seconds": remaining_deadline,
                    }
                )

                if remaining_deadline < -EPSILON:
                    deadline_exceeded_during_exec = True
                    break
                if remaining_budget < -EPSILON:
                    budget_exceeded_during_exec = True
                    break

            # UPDATE KNOWLEDGE & REEVALUATE
            missing_facts = [f for f in required_facts if f not in evidence]
            confidence, acquired_min, coverage = compute_decision_confidence(
                required_facts, evidence
            )

            metrics = {
                "DECISION_CONFIDENCE": confidence,
                "TOTAL_COST": round(spent_budget, 6),
                "ELAPSED_TIME": round(elapsed_time, 6),
                "INFORMATION_COVERAGE": coverage,
            }

            if settle_condition is not None:
                cond_ok, cond_desc = evaluate_condition_ast(
                    settle_condition, metrics, knowledge
                )
            else:
                cond_ok, cond_desc = False, "No SETTLE WHEN condition declared => False"

            can_settle = (
                len(missing_facts) == 0
                and cond_ok
                and not deadline_exceeded_during_exec
                and not budget_exceeded_during_exec
            )

            if len(missing_facts) > 0:
                reeval_detail = (
                    f"Cannot settle yet: {len(missing_facts)} required fact(s) still missing "
                    f"({', '.join(missing_facts)}). Decision confidence is {confidence:.2f}"
                    + (
                        f" (acquired evidence min reliability: {acquired_min:.2f}, coverage: {coverage:.0%})."
                        if acquired_min is not None
                        else "."
                    )
                )
            elif deadline_exceeded_during_exec:
                reeval_detail = (
                    f"Deadline exceeded during execution ({elapsed_time}s > {initial_deadline_seconds}s)."
                )
            elif budget_exceeded_during_exec:
                reeval_detail = (
                    f"Budget exceeded during execution ({spent_budget} > {initial_budget})."
                )
            elif cond_ok:
                reeval_detail = (
                    f"All {len(required_facts)} required fact(s) acquired and SETTLE WHEN satisfied: {cond_desc}."
                )
            else:
                reeval_detail = (
                    f"All {len(required_facts)} required fact(s) acquired, but SETTLE WHEN failed: {cond_desc}."
                )

            trace.append(
                {
                    "step": next_step(),
                    "cycle": cycles_executed,
                    "phase": "REEVALUATE",
                    "title": (
                        "Settlement criteria satisfied"
                        if can_settle
                        else "Settlement criteria not yet met"
                    ),
                    "detail": reeval_detail,
                    "missing_facts": list(missing_facts),
                    "acquired_knowledge": dict(acquired_knowledge),
                    "decision_confidence": confidence,
                    "acquired_evidence_min_reliability": acquired_min,
                    "information_coverage": coverage,
                    "settle_condition_met": cond_ok,
                    "settle_condition_evaluation": cond_desc,
                    "can_settle": can_settle,
                    "remaining_budget": remaining_budget,
                    "remaining_deadline_seconds": remaining_deadline,
                }
            )

            if can_settle:
                final_outcome = "SETTLED"
                outcome_reason = (
                    f"Settled decision '{decision.name.name}': all {len(required_facts)} required fact(s) "
                    f"acquired with decision confidence {confidence:.2f} ({cond_desc}) "
                    f"within budget ({spent_budget}/{initial_budget}) and deadline ({elapsed_time}s/{initial_deadline_seconds}s)."
                )
                break

            if deadline_exceeded_during_exec:
                final_outcome = "DEFERRED"
                outcome_reason = (
                    f"Deadline exceeded during source execution ({elapsed_time}s elapsed vs "
                    f"{initial_deadline_seconds}s limit). Invoking fallback '{fallback_action}'."
                )
                break

            if budget_exceeded_during_exec:
                final_outcome = "DEFERRED"
                outcome_reason = (
                    f"Budget exceeded during source execution ({spent_budget} spent vs "
                    f"{initial_budget} budget). Invoking fallback '{fallback_action}'."
                )
                break

            # If all required facts are already present but SETTLE WHEN failed, do not loop infinitely
            if len(missing_facts) == 0 and not cond_ok:
                final_outcome = "DEFERRED"
                outcome_reason = (
                    f"All required fact(s) acquired, but SETTLE WHEN condition was not satisfied "
                    f"({cond_desc}). Invoking fallback '{fallback_action}'."
                )
                break

        # Final outcome trace entry
        trace.append(
            {
                "step": next_step(),
                "phase": "OUTCOME",
                "title": (
                    f"SETTLED — {decision.name.name}"
                    if final_outcome == "SETTLED"
                    else f"DEFERRED — {fallback_action}"
                ),
                "detail": outcome_reason,
                "final_outcome": final_outcome,
                "fallback_action": None if final_outcome == "SETTLED" else fallback_action,
                "decision_confidence": confidence,
                "remaining_budget": remaining_budget,
                "remaining_deadline_seconds": remaining_deadline,
            }
        )

        return {
            "execution_status": "completed",
            "final_outcome": final_outcome,
            "outcome_reason": outcome_reason,
            "fallback_action": None if final_outcome == "SETTLED" else fallback_action,
            "decision_name": decision.name.name,
            "goal": goal_text,
            "decision_confidence": confidence,
            "acquired_evidence_min_reliability": acquired_min,
            "information_coverage": coverage,
            "initial_knowledge": initial_knowledge,
            "acquired_knowledge": acquired_knowledge,
            "evidence": {k: v.to_dict() for k, v in evidence.items()},
            "required_facts": required_facts,
            "missing_facts": missing_facts,
            "selected_sources": selected_source_names,
            "executed_sources": [r.to_dict() for r in executed_results],
            "budget": {
                "initial": round(initial_budget, 6),
                "spent": round(spent_budget, 6),
                "remaining": round(remaining_budget, 6),
            },
            "deadline": {
                "initial_seconds": round(initial_deadline_seconds, 6),
                "elapsed_seconds": round(elapsed_time, 6),
                "remaining_seconds": round(remaining_deadline, 6),
                "unit": deadline_unit,
            },
            "cycles_executed": cycles_executed,
            "execution_trace": trace,
        }

    @staticmethod
    def _extract_source_spec(section: SourceSectionNode) -> SourceSpec:
        provides: list[str] = []
        cost = 0.0
        reliability = 0.0
        duration_seconds = 0.0

        for attr in section.attributes:
            if isinstance(attr, ProvidesClauseNode):
                provides.append(attr.target.name)
            elif isinstance(attr, CostClauseNode):
                cost = float(attr.amount.value)
            elif isinstance(attr, ReliabilityClauseNode):
                reliability = float(attr.score.value)
            elif isinstance(attr, DurationClauseNode):
                duration_seconds = convert_to_seconds(
                    attr.duration.value, attr.unit.name
                )

        return SourceSpec(
            name=section.name.name,
            provides=tuple(provides),
            cost=cost,
            reliability=reliability,
            duration_seconds=duration_seconds,
        )


def run_seek_program(
    source: str,
    fixture_overrides: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Convenience entry point to execute a SEEK program from source text."""
    return SeekRuntime().run_source(source, fixture_overrides=fixture_overrides)
