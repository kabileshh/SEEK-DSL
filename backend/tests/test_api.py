"""Integration tests for the FastAPI backend endpoints (Stage 1 & Milestone 2)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)
EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


def test_health_endpoint() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["language"] == "SEEK"
    assert body["stage"] == 2
    assert "planner" in body["capabilities"]
    assert "runtime" in body["capabilities"]


def test_examples_endpoint() -> None:
    response = client.get("/api/examples")
    assert response.status_code == 200
    examples = response.json()["examples"]
    ids = {e["id"] for e in examples}
    assert "emergency_response" in ids
    assert "emergency_response_settled" in ids
    assert "invalid_syntax" in ids
    assert "invalid_semantics" in ids


def test_fixtures_endpoint() -> None:
    response = client.get("/api/fixtures")
    assert response.status_code == 200
    fixtures = response.json()["fixtures"]
    names = {f["source_name"] for f in fixtures}
    assert {"CameraScan", "TrafficAPI", "Operator"}.issubset(names)


def test_validate_endpoint_accepts_valid_seek_program() -> None:
    source = (EXAMPLES_DIR / "emergency_response.seek").read_text(encoding="utf-8")
    response = client.post("/api/validate", json={"source": source})
    assert response.status_code == 200
    data = response.json()

    assert data["valid"] is True
    assert data["stages"]["lexer"]["status"] == "passed"
    assert data["stages"]["parser"]["status"] == "passed"
    assert data["stages"]["semantic"]["status"] == "passed"
    assert data["diagnostics"] == []
    assert data["ast"]["node_type"] == "Program"
    assert data["ast"]["decision"]["name"]["name"] == "EmergencyResponse"


def test_validate_endpoint_reports_semantic_errors() -> None:
    source = (EXAMPLES_DIR / "invalid_semantics.seek").read_text(encoding="utf-8")
    response = client.post("/api/validate", json={"source": source})
    assert response.status_code == 200
    data = response.json()

    assert data["valid"] is False
    assert data["stages"]["lexer"]["status"] == "passed"
    assert data["stages"]["parser"]["status"] == "passed"
    assert data["stages"]["semantic"]["status"] == "failed"
    assert len(data["diagnostics"]) >= 10


def test_validate_endpoint_reports_syntax_errors_with_positions() -> None:
    source = (EXAMPLES_DIR / "invalid_syntax.seek").read_text(encoding="utf-8")
    response = client.post("/api/validate", json={"source": source})
    assert response.status_code == 200
    data = response.json()

    assert data["valid"] is False
    assert data["stages"]["lexer"]["status"] == "passed"
    assert data["stages"]["parser"]["status"] == "failed"
    assert data["stages"]["semantic"]["status"] == "skipped"
    assert all(
        d["line"] >= 1 and d["column"] >= 1 for d in data["diagnostics"]
    )


def test_run_endpoint_executes_and_defers_canonical_emergency_response() -> None:
    source = (EXAMPLES_DIR / "emergency_response.seek").read_text(encoding="utf-8")
    response = client.post("/api/run", json={"source": source})
    assert response.status_code == 200
    data = response.json()

    assert data["valid"] is True
    assert data["parsing_status"] == "passed"
    assert data["semantic_status"] == "passed"
    assert data["execution_status"] == "completed"
    assert data["final_outcome"] == "DEFERRED"
    assert data["fallback_action"] == "DEFER_TO_HUMAN"
    assert data["selected_sources"] == ["CameraScan", "TrafficAPI"]
    assert data["budget"]["remaining"] == 5.0
    assert data["deadline"]["remaining_seconds"] == 24.0
    assert len(data["execution_trace"]) >= 5


def test_run_endpoint_executes_and_settles_competing_sources_program() -> None:
    source = (EXAMPLES_DIR / "emergency_response_settled.seek").read_text(encoding="utf-8")
    response = client.post("/api/run", json={"source": source})
    assert response.status_code == 200
    data = response.json()

    assert data["valid"] is True
    assert data["execution_status"] == "completed"
    assert data["final_outcome"] == "SETTLED"
    assert data["decision_confidence"] == 0.90
    assert data["selected_sources"] == ["CameraScan", "DispatchRelay", "TrafficAPI"]


def test_run_endpoint_skips_execution_on_invalid_program() -> None:
    source = (EXAMPLES_DIR / "invalid_semantics.seek").read_text(encoding="utf-8")
    response = client.post("/api/run", json={"source": source})
    assert response.status_code == 200
    data = response.json()

    assert data["valid"] is False
    assert data["execution_status"] == "skipped"
    assert data["final_outcome"] == "VALIDATION_FAILED"
    assert data["execution_trace"] == []
    assert len(data["diagnostics"]) >= 10
