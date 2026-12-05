"""Unit tests for backend/planner.py (deterministic combinatorial decision planner)."""

from __future__ import annotations

from planner import DecisionPlanner, SourceSpec


def test_planner_selects_sources_within_budget() -> None:
    planner = DecisionPlanner()
    sources = [
        SourceSpec("CameraScan", ("IncidentLocation",), cost=5, reliability=0.95, duration_seconds=4),
        SourceSpec("TrafficAPI", ("RoadAccessibility",), cost=2, reliability=0.90, duration_seconds=2),
        SourceSpec("Operator", ("Severity",), cost=8, reliability=0.99, duration_seconds=8),
    ]

    # Budget 12 cannot buy all 3 (total 15).
    # Feasible 2-fact pairs:
    # - CameraScan + TrafficAPI: cov=2, min_rel=0.90, cost=7, dur=6
    # - Operator + TrafficAPI: cov=2, min_rel=0.90, cost=10, dur=10
    plan = planner.plan(
        missing_facts=["IncidentLocation", "Severity", "RoadAccessibility"],
        available_sources=sources,
        remaining_budget=12,
        remaining_deadline_seconds=30,
    )

    assert plan.feasible is True
    assert [s.name for s in plan.selected_sources] == ["CameraScan", "TrafficAPI"]
    assert plan.planned_cost == 7
    assert plan.planned_duration_seconds == 6
    assert set(plan.covered_missing_facts) == {"IncidentLocation", "RoadAccessibility"}


def test_planner_selects_sources_within_deadline() -> None:
    planner = DecisionPlanner()
    sources = [
        SourceSpec("SlowHighRel", ("Severity",), cost=3, reliability=0.99, duration_seconds=25),
        SourceSpec("FastGoodRel", ("Severity",), cost=4, reliability=0.91, duration_seconds=6),
    ]

    plan = planner.plan(
        missing_facts=["Severity"],
        available_sources=sources,
        remaining_budget=20,
        remaining_deadline_seconds=10,
    )

    assert plan.feasible is True
    assert [s.name for s in plan.selected_sources] == ["FastGoodRel"]
    assert plan.planned_duration_seconds == 6

    rejected_map = {c.source_name: c for c in plan.considered_sources}
    assert rejected_map["SlowHighRel"].status == "rejected"
    assert "deadline" in rejected_map["SlowHighRel"].reason.lower()


def test_planner_tie_breaking_hierarchy() -> None:
    planner = DecisionPlanner()

    # 1. Highest minimum reliability wins when coverage is equal
    plan_rel = planner.plan(
        missing_facts=["FactA"],
        available_sources=[
            SourceSpec("CheapLow", ("FactA",), cost=1, reliability=0.80, duration_seconds=1),
            SourceSpec("PriceyHigh", ("FactA",), cost=9, reliability=0.96, duration_seconds=9),
        ],
        remaining_budget=10,
        remaining_deadline_seconds=20,
    )
    assert [s.name for s in plan_rel.selected_sources] == ["PriceyHigh"]

    # 2. Lowest total cost wins when coverage and min reliability are equal
    plan_cost = planner.plan(
        missing_facts=["FactA"],
        available_sources=[
            SourceSpec("Expensive", ("FactA",), cost=8, reliability=0.95, duration_seconds=2),
            SourceSpec("Affordable", ("FactA",), cost=4, reliability=0.95, duration_seconds=5),
        ],
        remaining_budget=10,
        remaining_deadline_seconds=20,
    )
    assert [s.name for s in plan_cost.selected_sources] == ["Affordable"]

    # 3. Shortest duration wins when coverage, min reliability, and cost are equal
    plan_dur = planner.plan(
        missing_facts=["FactA"],
        available_sources=[
            SourceSpec("Slower", ("FactA",), cost=4, reliability=0.95, duration_seconds=7),
            SourceSpec("Faster", ("FactA",), cost=4, reliability=0.95, duration_seconds=2),
        ],
        remaining_budget=10,
        remaining_deadline_seconds=20,
    )
    assert [s.name for s in plan_dur.selected_sources] == ["Faster"]

    # 4. Lexicographic source name tie-breaker when all numeric metrics match
    plan_name = planner.plan(
        missing_facts=["FactA"],
        available_sources=[
            SourceSpec("ZetaSensor", ("FactA",), cost=4, reliability=0.95, duration_seconds=3),
            SourceSpec("AlphaSensor", ("FactA",), cost=4, reliability=0.95, duration_seconds=3),
        ],
        remaining_budget=10,
        remaining_deadline_seconds=20,
    )
    assert [s.name for s in plan_name.selected_sources] == ["AlphaSensor"]


def test_planner_rejects_when_budget_or_deadline_exhausted() -> None:
    planner = DecisionPlanner()
    sources = [
        SourceSpec("Operator", ("Severity",), cost=8, reliability=0.99, duration_seconds=5),
    ]

    no_budget = planner.plan(
        missing_facts=["Severity"],
        available_sources=sources,
        remaining_budget=5,
        remaining_deadline_seconds=20,
    )
    assert no_budget.feasible is False
    assert no_budget.selected_sources == []
    assert no_budget.no_plan_reason is not None
    assert "budget" in no_budget.no_plan_reason.lower()

    no_time = planner.plan(
        missing_facts=["Severity"],
        available_sources=sources,
        remaining_budget=20,
        remaining_deadline_seconds=2,
    )
    assert no_time.feasible is False
    assert no_time.no_plan_reason is not None
    assert "deadline" in no_time.no_plan_reason.lower()


def test_planner_determinism_independent_of_input_order() -> None:
    planner = DecisionPlanner()
    sources_a = [
        SourceSpec("CameraScan", ("IncidentLocation",), cost=5, reliability=0.95, duration_seconds=4),
        SourceSpec("DroneRecon", ("IncidentLocation",), cost=7, reliability=0.98, duration_seconds=9),
        SourceSpec("TrafficAPI", ("RoadAccessibility",), cost=2, reliability=0.90, duration_seconds=2),
        SourceSpec("Operator", ("Severity",), cost=8, reliability=0.99, duration_seconds=8),
        SourceSpec("DispatchRelay", ("Severity",), cost=4, reliability=0.92, duration_seconds=3),
    ]
    sources_b = list(reversed(sources_a))

    plan_a = planner.plan(
        missing_facts=["IncidentLocation", "Severity", "RoadAccessibility"],
        available_sources=sources_a,
        remaining_budget=15,
        remaining_deadline_seconds=20,
    )
    plan_b = planner.plan(
        missing_facts=["IncidentLocation", "Severity", "RoadAccessibility"],
        available_sources=sources_b,
        remaining_budget=15,
        remaining_deadline_seconds=20,
    )

    assert plan_a.to_dict() == plan_b.to_dict()
    assert [s.name for s in plan_a.selected_sources] == [
        "CameraScan",
        "DispatchRelay",
        "TrafficAPI",
    ]
