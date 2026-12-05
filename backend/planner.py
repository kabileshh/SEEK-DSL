"""Deterministic decision planner for the SEEK runtime (Milestone 2).

Evaluates feasible combinations of available information sources against the
remaining budget and remaining deadline using an explicit lexicographic ranking
algorithm:

1. Reject any combination exceeding remaining budget or remaining deadline.
2. Prefer combinations covering the greatest number of missing required facts.
3. Break ties by highest minimum source reliability.
4. Break ties by lowest total cost.
5. Break ties by shortest total execution duration.
6. Final deterministic tie-breaker: sorted tuple of source names.

Limitations:
- This planner optimizes coverage and worst-case source reliability under additive
  cost and sequential duration constraints.
- It does not estimate Bayesian expected value of information (VOI), parallel
  execution schedules, or probabilistic source failure models.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

EPSILON = 1e-9


@dataclass(frozen=True)
class SourceSpec:
    """Normalized immutable source specification extracted from the SEEK AST."""

    name: str
    provides: tuple[str, ...]
    cost: float
    reliability: float
    duration_seconds: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "provides": list(self.provides),
            "cost": self.cost,
            "reliability": self.reliability,
            "duration_seconds": self.duration_seconds,
        }


@dataclass(frozen=True)
class SourceEvaluation:
    """Explainability record for each source considered during planning."""

    source_name: str
    status: str  # "selected" | "rejected"
    reason: str
    provides_missing: list[str]
    cost: float
    reliability: float
    duration_seconds: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_name": self.source_name,
            "status": self.status,
            "reason": self.reason,
            "provides_missing": self.provides_missing,
            "cost": self.cost,
            "reliability": self.reliability,
            "duration_seconds": self.duration_seconds,
        }


@dataclass(frozen=True)
class PlanResult:
    """Output of a single deterministic planning cycle."""

    feasible: bool
    selected_sources: list[SourceSpec]
    covered_missing_facts: list[str]
    planned_cost: float
    planned_duration_seconds: float
    min_reliability: float | None
    considered_sources: list[SourceEvaluation]
    candidate_combinations_evaluated: int
    rejected_combinations_count: int
    selection_reason: str
    no_plan_reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "feasible": self.feasible,
            "selected_sources": [s.to_dict() for s in self.selected_sources],
            "selected_source_names": [s.name for s in self.selected_sources],
            "covered_missing_facts": self.covered_missing_facts,
            "planned_cost": round(self.planned_cost, 6),
            "planned_duration_seconds": round(self.planned_duration_seconds, 6),
            "min_reliability": self.min_reliability,
            "considered_sources": [c.to_dict() for c in self.considered_sources],
            "candidate_combinations_evaluated": self.candidate_combinations_evaluated,
            "rejected_combinations_count": self.rejected_combinations_count,
            "selection_reason": self.selection_reason,
            "no_plan_reason": self.no_plan_reason,
        }


class DecisionPlanner:
    """Deterministic combinatorial planner for SEEK information acquisition."""

    def plan(
        self,
        missing_facts: list[str],
        available_sources: list[SourceSpec],
        remaining_budget: float,
        remaining_deadline_seconds: float,
    ) -> PlanResult:
        """Select the highest-ranked feasible combination of sources for missing facts."""
        missing_set = set(missing_facts)
        ordered_sources = sorted(available_sources, key=lambda s: s.name)

        if not missing_set:
            return PlanResult(
                feasible=False,
                selected_sources=[],
                covered_missing_facts=[],
                planned_cost=0.0,
                planned_duration_seconds=0.0,
                min_reliability=None,
                considered_sources=[],
                candidate_combinations_evaluated=0,
                rejected_combinations_count=0,
                selection_reason="No missing required facts remain to plan for.",
                no_plan_reason="All required facts have already been acquired.",
            )

        pre_rejected: dict[str, tuple[SourceSpec, list[str], str]] = {}
        individually_feasible: list[tuple[SourceSpec, tuple[str, ...]]] = []
        any_relevant_source = False
        budget_blocked_count = 0
        deadline_blocked_count = 0

        for src in ordered_sources:
            useful = tuple(sorted(f for f in src.provides if f in missing_set))
            if not useful:
                pre_rejected[src.name] = (
                    src,
                    [],
                    "Provides no currently missing required facts.",
                )
                continue

            any_relevant_source = True
            exceeds_budget = src.cost > remaining_budget + EPSILON
            exceeds_deadline = (
                src.duration_seconds > remaining_deadline_seconds + EPSILON
            )

            if exceeds_budget and exceeds_deadline:
                budget_blocked_count += 1
                deadline_blocked_count += 1
                pre_rejected[src.name] = (
                    src,
                    list(useful),
                    f"Rejected: cost ({src.cost}) exceeds remaining budget ({round(remaining_budget, 4)}) and duration ({src.duration_seconds}s) exceeds remaining deadline ({round(remaining_deadline_seconds, 4)}s).",
                )
            elif exceeds_budget:
                budget_blocked_count += 1
                pre_rejected[src.name] = (
                    src,
                    list(useful),
                    f"Rejected: cost ({src.cost}) exceeds remaining budget ({round(remaining_budget, 4)}).",
                )
            elif exceeds_deadline:
                deadline_blocked_count += 1
                pre_rejected[src.name] = (
                    src,
                    list(useful),
                    f"Rejected: duration ({src.duration_seconds}s) exceeds remaining deadline ({round(remaining_deadline_seconds, 4)}s).",
                )
            else:
                individually_feasible.append((src, useful))

        # Prune strictly dominated sources that provide the exact same missing-fact set.
        # Note: if a superior source fails during execution, it is removed from
        # `available_sources` on the next cycle so previously dominated backups become eligible.
        candidates: list[tuple[SourceSpec, frozenset[str]]] = []
        grouped: dict[tuple[str, ...], list[SourceSpec]] = {}
        for src, useful in individually_feasible:
            grouped.setdefault(useful, []).append(src)

        for useful_key in sorted(grouped.keys()):
            group = grouped[useful_key]
            for src in group:
                dominator = self._find_dominator(src, group)
                if dominator is not None:
                    pre_rejected[src.name] = (
                        src,
                        list(useful_key),
                        f"Rejected: dominated by '{dominator.name}' for identical missing fact(s) ({', '.join(useful_key)}) with equal or better reliability, cost, and duration.",
                    )
                else:
                    candidates.append((src, frozenset(useful_key)))

        candidates.sort(key=lambda pair: pair[0].name)

        if not candidates:
            if not any_relevant_source:
                no_plan = (
                    "No remaining unattempted sources provide any of the missing required facts: "
                    + ", ".join(missing_facts)
                    + "."
                )
            elif budget_blocked_count > 0 and deadline_blocked_count == 0:
                no_plan = (
                    f"Remaining budget ({round(remaining_budget, 4)}) is insufficient for any source covering missing facts."
                )
            elif deadline_blocked_count > 0 and budget_blocked_count == 0:
                no_plan = (
                    f"Remaining deadline ({round(remaining_deadline_seconds, 4)}s) is insufficient for any source covering missing facts."
                )
            else:
                no_plan = (
                    f"No remaining source fits within remaining budget ({round(remaining_budget, 4)}) and deadline ({round(remaining_deadline_seconds, 4)}s)."
                )

            considered = [
                SourceEvaluation(
                    source_name=src.name,
                    status="rejected",
                    reason=pre_rejected[src.name][2],
                    provides_missing=pre_rejected[src.name][1],
                    cost=src.cost,
                    reliability=src.reliability,
                    duration_seconds=src.duration_seconds,
                )
                for src in ordered_sources
            ]
            return PlanResult(
                feasible=False,
                selected_sources=[],
                covered_missing_facts=[],
                planned_cost=0.0,
                planned_duration_seconds=0.0,
                min_reliability=None,
                considered_sources=considered,
                candidate_combinations_evaluated=0,
                rejected_combinations_count=len(pre_rejected),
                selection_reason="No feasible plan found.",
                no_plan_reason=no_plan,
            )

        best_rank: tuple[int, float, float, float, tuple[str, ...]] | None = None
        best_combo: list[SourceSpec] = []
        best_covered: set[str] = set()
        best_cost = 0.0
        best_duration = 0.0
        best_min_rel = 0.0

        feasible_combos_evaluated = 0
        rejected_combos = 0

        n = len(candidates)

        def dfs(
            idx: int,
            chosen: list[tuple[SourceSpec, frozenset[str]]],
            covered: set[str],
            total_cost: float,
            total_duration: float,
            min_rel: float,
        ) -> None:
            nonlocal best_rank, best_combo, best_covered, best_cost, best_duration, best_min_rel
            nonlocal feasible_combos_evaluated, rejected_combos

            if chosen:
                # Ensure no source in the chosen combination is strictly redundant
                # (every source must contribute at least one unique covered missing fact).
                if self._is_non_redundant(chosen):
                    feasible_combos_evaluated += 1
                    names_key = tuple(sorted(s.name for s, _ in chosen))
                    rank = (
                        -len(covered),
                        -round(min_rel, 9),
                        round(total_cost, 9),
                        round(total_duration, 9),
                        names_key,
                    )
                    if best_rank is None or rank < best_rank:
                        best_rank = rank
                        best_combo = sorted(
                            [s for s, _ in chosen], key=lambda s: s.name
                        )
                        best_covered = set(covered)
                        best_cost = total_cost
                        best_duration = total_duration
                        best_min_rel = min_rel

            for next_i in range(idx, n):
                src, provides_set = candidates[next_i]
                # Skip adding a source that covers zero newly missing facts
                if provides_set.issubset(covered):
                    continue

                next_cost = total_cost + src.cost
                next_duration = total_duration + src.duration_seconds
                if (
                    next_cost > remaining_budget + EPSILON
                    or next_duration > remaining_deadline_seconds + EPSILON
                ):
                    rejected_combos += 1
                    continue

                next_min_rel = src.reliability if not chosen else min(min_rel, src.reliability)
                chosen.append((src, provides_set))
                dfs(
                    next_i + 1,
                    chosen,
                    covered | provides_set,
                    next_cost,
                    next_duration,
                    next_min_rel,
                )
                chosen.pop()

        dfs(0, [], set(), 0.0, 0.0, 1.0)

        selected_names = {s.name for s in best_combo}
        covered_ordered = [f for f in missing_facts if f in best_covered]

        considered_records: list[SourceEvaluation] = []
        for src in ordered_sources:
            useful = [f for f in src.provides if f in missing_set]
            if src.name in selected_names:
                considered_records.append(
                    SourceEvaluation(
                        source_name=src.name,
                        status="selected",
                        reason=(
                            f"Selected in optimal feasible combination covering {', '.join(useful)} "
                            f"(cost {src.cost}, duration {src.duration_seconds}s, reliability {src.reliability:.2f})."
                        ),
                        provides_missing=useful,
                        cost=src.cost,
                        reliability=src.reliability,
                        duration_seconds=src.duration_seconds,
                    )
                )
            elif src.name in pre_rejected:
                considered_records.append(
                    SourceEvaluation(
                        source_name=src.name,
                        status="rejected",
                        reason=pre_rejected[src.name][2],
                        provides_missing=pre_rejected[src.name][1],
                        cost=src.cost,
                        reliability=src.reliability,
                        duration_seconds=src.duration_seconds,
                    )
                )
            else:
                reason = self._explain_non_selection(
                    src=src,
                    useful=useful,
                    best_covered=best_covered,
                    best_cost=best_cost,
                    best_duration=best_duration,
                    remaining_budget=remaining_budget,
                    remaining_deadline_seconds=remaining_deadline_seconds,
                )
                considered_records.append(
                    SourceEvaluation(
                        source_name=src.name,
                        status="rejected",
                        reason=reason,
                        provides_missing=useful,
                        cost=src.cost,
                        reliability=src.reliability,
                        duration_seconds=src.duration_seconds,
                    )
                )

        selection_reason = (
            f"Selected {len(best_combo)} source(s) ({', '.join(s.name for s in best_combo)}) "
            f"covering {len(covered_ordered)}/{len(missing_facts)} missing fact(s) "
            f"with min reliability {best_min_rel:.2f}, total cost {round(best_cost, 4)}, "
            f"and total duration {round(best_duration, 4)}s "
            f"(evaluated {feasible_combos_evaluated} feasible combination(s))."
        )

        return PlanResult(
            feasible=True,
            selected_sources=best_combo,
            covered_missing_facts=covered_ordered,
            planned_cost=round(best_cost, 6),
            planned_duration_seconds=round(best_duration, 6),
            min_reliability=round(best_min_rel, 6),
            considered_sources=considered_records,
            candidate_combinations_evaluated=feasible_combos_evaluated,
            rejected_combinations_count=rejected_combos,
            selection_reason=selection_reason,
            no_plan_reason=None,
        )

    @staticmethod
    def _find_dominator(
        target: SourceSpec, group: list[SourceSpec]
    ) -> SourceSpec | None:
        """Return another source in the same fact-group that strictly dominates target."""
        for other in group:
            if other.name == target.name:
                continue
            no_worse = (
                other.reliability >= target.reliability - EPSILON
                and other.cost <= target.cost + EPSILON
                and other.duration_seconds <= target.duration_seconds + EPSILON
            )
            strictly_better = (
                other.reliability > target.reliability + EPSILON
                or other.cost < target.cost - EPSILON
                or other.duration_seconds < target.duration_seconds - EPSILON
            )
            if no_worse and strictly_better:
                return other
        return None

    @staticmethod
    def _is_non_redundant(
        chosen: list[tuple[SourceSpec, frozenset[str]]]
    ) -> bool:
        """Return True iff every source in chosen uniquely covers at least one fact."""
        if len(chosen) <= 1:
            return True
        for i, (_, provides_i) in enumerate(chosen):
            others_union: set[str] = set()
            for j, (_, provides_j) in enumerate(chosen):
                if i != j:
                    others_union.update(provides_j)
            if provides_i.issubset(others_union):
                return False
        return True

    @staticmethod
    def _explain_non_selection(
        src: SourceSpec,
        useful: list[str],
        best_covered: set[str],
        best_cost: float,
        best_duration: float,
        remaining_budget: float,
        remaining_deadline_seconds: float,
    ) -> str:
        if set(useful).issubset(best_covered):
            return (
                f"Not selected: target fact(s) ({', '.join(useful)}) are already covered "
                f"by a higher-ranked source combination (better reliability, cost, or duration)."
            )
        if best_cost + src.cost > remaining_budget + EPSILON:
            return (
                f"Not selected: combining with chosen plan would cost {round(best_cost + src.cost, 4)}, "
                f"exceeding remaining budget ({round(remaining_budget, 4)})."
            )
        if best_duration + src.duration_seconds > remaining_deadline_seconds + EPSILON:
            return (
                f"Not selected: combining with chosen plan would take {round(best_duration + src.duration_seconds, 4)}s, "
                f"exceeding remaining deadline ({round(remaining_deadline_seconds, 4)}s)."
            )
        return (
            "Not selected: another feasible combination ranked higher under the "
            "coverage -> min reliability -> cost -> duration -> name objective."
        )
