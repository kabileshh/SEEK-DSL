"""Integration tests for the FastAPI backend endpoints."""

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
    assert body["stage"] == 1


def test_examples_endpoint() -> None:
    response = client.get("/api/examples")
    assert response.status_code == 200
    examples = response.json()["examples"]
    ids = {e["id"] for e in examples}
    assert "emergency_response" in ids
    assert "invalid_syntax" in ids
    assert "invalid_semantics" in ids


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
