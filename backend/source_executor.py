"""Source execution interface and deterministic simulated source adapters (Milestone 2).

Keeps information-source execution strictly decoupled from decision planning.
Uses explicit, deterministic test fixtures and never invents acquired facts or
claims to contact real external APIs.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from planner import SourceSpec


@dataclass(frozen=True)
class SimulatedFixture:
    """Explicit deterministic test fixture describing a simulated source response."""

    source_name: str
    values: dict[str, Any] = field(default_factory=dict)
    duration_seconds: float | None = None
    should_fail: bool = False
    error: str | None = None
    cost_incurred: float | None = None
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_name": self.source_name,
            "values": dict(self.values),
            "duration_seconds": self.duration_seconds,
            "should_fail": self.should_fail,
            "error": self.error,
            "cost_incurred": self.cost_incurred,
            "description": self.description,
        }


@dataclass(frozen=True)
class SourceExecutionResult:
    """Structured result returned by executing a single information source."""

    source_name: str
    provides: list[str]
    acquired_values: dict[str, Any]
    reliability: float
    status: str  # "success" | "failed"
    duration_seconds: float
    cost_incurred: float
    error: str | None = None
    simulated: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_name": self.source_name,
            "provides": list(self.provides),
            "acquired_values": dict(self.acquired_values),
            "reliability": self.reliability,
            "status": self.status,
            "duration_seconds": round(self.duration_seconds, 6),
            "cost_incurred": round(self.cost_incurred, 6),
            "error": self.error,
            "simulated": self.simulated,
        }


class SourceAdapter(ABC):
    """Abstract interface for executing SEEK information sources."""

    @abstractmethod
    def execute(
        self, source: SourceSpec, known_facts: dict[str, Any]
    ) -> SourceExecutionResult:
        """Execute a single source and return a structured SourceExecutionResult."""


DEFAULT_SIMULATED_FIXTURES: dict[str, SimulatedFixture] = {
    "CameraScan": SimulatedFixture(
        source_name="CameraScan",
        values={"IncidentLocation": "I-280 Northbound, Exit 14B"},
        description="Simulated highway camera scan returning roadway incident coordinates.",
    ),
    "TrafficAPI": SimulatedFixture(
        source_name="TrafficAPI",
        values={"RoadAccessibility": "Right lane blocked; emergency shoulder open"},
        description="Simulated municipal traffic feed returning lane access state.",
    ),
    "Operator": SimulatedFixture(
        source_name="Operator",
        values={"Severity": "High (two-vehicle collision, medical dispatch advised)"},
        description="Simulated emergency dispatch operator assessment.",
    ),
    "DroneRecon": SimulatedFixture(
        source_name="DroneRecon",
        values={"IncidentLocation": "I-280 Northbound, Exit 14B (aerial confirmed)"},
        description="Simulated aerial drone telemetry for incident location.",
    ),
    "DispatchRelay": SimulatedFixture(
        source_name="DispatchRelay",
        values={"Severity": "High (confirmed by first caller)"},
        description="Simulated dispatch relay returning caller-reported severity.",
    ),
    "RoadSensors": SimulatedFixture(
        source_name="RoadSensors",
        values={"RoadAccessibility": "Shoulder accessible; moderate congestion"},
        description="Simulated inductive loop sensor readout for road accessibility.",
    ),
    "BedsideMonitor": SimulatedFixture(
        source_name="BedsideMonitor",
        values={"VitalSigns": "HR 112 bpm, BP 102/68 mmHg, SpO2 94%"},
        description="Simulated bedside telemetry monitor fixture.",
    ),
    "ElectronicHealthRecord": SimulatedFixture(
        source_name="ElectronicHealthRecord",
        values={"AllergyHistory": "No known drug allergies"},
        description="Simulated EHR allergy history fixture.",
    ),
    "WardCapacityService": SimulatedFixture(
        source_name="WardCapacityService",
        values={"BedAvailability": "ICU Bed 4 available"},
        description="Simulated hospital ward bed-capacity fixture.",
    ),
}


def build_fixture_registry(
    overrides: dict[str, dict[str, Any]] | None = None,
) -> dict[str, SimulatedFixture]:
    """Build a deterministic fixture map by merging explicit overrides onto defaults."""
    registry: dict[str, SimulatedFixture] = dict(DEFAULT_SIMULATED_FIXTURES)
    if not overrides:
        return registry

    for source_name, spec in overrides.items():
        if not isinstance(spec, dict):
            continue
        base = registry.get(source_name)
        merged_values = dict(base.values) if base else {}
        raw_values = spec.get("values")
        if isinstance(raw_values, dict):
            merged_values.update(raw_values)

        duration_val = spec.get(
            "duration_seconds", base.duration_seconds if base else None
        )
        cost_val = spec.get("cost_incurred", base.cost_incurred if base else None)
        should_fail = bool(
            spec.get("should_fail", base.should_fail if base else False)
        )
        error_val = spec.get("error", base.error if base else None)
        desc_val = str(spec.get("description", base.description if base else "Custom test fixture"))

        registry[source_name] = SimulatedFixture(
            source_name=source_name,
            values=merged_values,
            duration_seconds=float(duration_val) if duration_val is not None else None,
            should_fail=should_fail,
            error=str(error_val) if error_val is not None else None,
            cost_incurred=float(cost_val) if cost_val is not None else None,
            description=desc_val,
        )
    return registry


class SimulatedSourceAdapter(SourceAdapter):
    """Deterministic fixture-backed adapter for Milestone 2 source execution."""

    def __init__(
        self, fixtures: dict[str, SimulatedFixture] | None = None
    ) -> None:
        self.fixtures: dict[str, SimulatedFixture] = (
            dict(fixtures) if fixtures is not None else dict(DEFAULT_SIMULATED_FIXTURES)
        )

    def execute(
        self, source: SourceSpec, known_facts: dict[str, Any]
    ) -> SourceExecutionResult:
        fixture = self.fixtures.get(source.name)

        if fixture is None:
            return SourceExecutionResult(
                source_name=source.name,
                provides=list(source.provides),
                acquired_values={},
                reliability=source.reliability,
                status="failed",
                duration_seconds=source.duration_seconds,
                cost_incurred=0.0,
                error=(
                    f"No simulated test fixture registered for source '{source.name}'. "
                    "SEEK never invents unconfigured source values."
                ),
                simulated=True,
            )

        actual_duration = (
            fixture.duration_seconds
            if fixture.duration_seconds is not None
            else source.duration_seconds
        )

        if fixture.should_fail:
            incurred_cost = (
                fixture.cost_incurred if fixture.cost_incurred is not None else 0.0
            )
            return SourceExecutionResult(
                source_name=source.name,
                provides=list(source.provides),
                acquired_values={},
                reliability=source.reliability,
                status="failed",
                duration_seconds=actual_duration,
                cost_incurred=incurred_cost,
                error=fixture.error
                or f"Simulated source '{source.name}' failed during execution.",
                simulated=True,
            )

        missing_in_fixture = [
            fact for fact in source.provides if fact not in fixture.values
        ]
        if missing_in_fixture:
            return SourceExecutionResult(
                source_name=source.name,
                provides=list(source.provides),
                acquired_values={},
                reliability=source.reliability,
                status="failed",
                duration_seconds=actual_duration,
                cost_incurred=0.0,
                error=(
                    f"Simulated fixture for '{source.name}' does not define value(s) "
                    f"for declared PROVIDES fact(s): {', '.join(missing_in_fixture)}."
                ),
                simulated=True,
            )

        acquired = {fact: fixture.values[fact] for fact in source.provides}
        incurred_cost = (
            fixture.cost_incurred if fixture.cost_incurred is not None else source.cost
        )

        return SourceExecutionResult(
            source_name=source.name,
            provides=list(source.provides),
            acquired_values=acquired,
            reliability=source.reliability,
            status="success",
            duration_seconds=actual_duration,
            cost_incurred=incurred_cost,
            error=None,
            simulated=True,
        )


class SourceExecutor:
    """Thin coordinator that delegates source execution to a configured SourceAdapter."""

    def __init__(self, adapter: SourceAdapter | None = None) -> None:
        self.adapter: SourceAdapter = adapter or SimulatedSourceAdapter()

    def execute_source(
        self, source: SourceSpec, known_facts: dict[str, Any]
    ) -> SourceExecutionResult:
        """Execute a single planned source and return its structured result."""
        return self.adapter.execute(source, known_facts)
