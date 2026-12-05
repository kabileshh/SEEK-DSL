"""FastAPI backend for SEEK Studio (Stage 1 Static Analyzer + Milestone 2 Runtime).

Exposes REST endpoints to validate SEEK source code and execute validated SEEK
programs through the deterministic planner, fixture-backed source executor, and
decision runtime.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

# Ensure sibling modules resolve regardless of working directory.
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from analyzer import analyze_seek_source
from runtime import run_seek_program
from source_executor import DEFAULT_SIMULATED_FIXTURES

EXAMPLES_DIR = BACKEND_DIR / "examples"

app = FastAPI(
    title="SEEK Language Interpreter & Runtime API",
    description=(
        "Deterministic compiler front-end (Lexer, Parser, Semantic Analyzer) and "
        "decision runtime (Planner, Source Executor, Confidence & Settlement Engine) "
        "for the SEEK domain-specific language."
    ),
    version="0.2.0",
)

# Restrict CORS to local development origins; production requests arrive via the same-origin proxy.
allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "SEEK_ALLOWED_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class ValidateRequest(BaseModel):
    """Payload containing SEEK source code to lex, parse, and validate."""

    source: str = Field(
        ...,
        max_length=200_000,
        description="SEEK DSL source code to analyze (max 200,000 characters).",
    )


class RunRequest(BaseModel):
    """Payload containing SEEK source code and optional simulated fixture overrides."""

    source: str = Field(
        ...,
        max_length=200_000,
        description="SEEK DSL source code to parse, validate, plan, and execute.",
    )
    fixtures: dict[str, dict[str, Any]] | None = Field(
        default=None,
        description="Optional explicit test fixture overrides keyed by source name.",
    )


EXAMPLE_METADATA: list[dict[str, str]] = [
    {
        "id": "emergency_response",
        "name": "Emergency Response (Budget Deferral)",
        "category": "valid",
        "filename": "emergency_response.seek",
        "description": "Canonical SEEK program where budget (12) cannot cover all 3 required facts (cost 15), demonstrating deterministic deferral to human.",
    },
    {
        "id": "emergency_response_settled",
        "name": "Emergency Response (Competing Sources)",
        "category": "valid",
        "filename": "emergency_response_settled.seek",
        "description": "Competing sources for location and severity under budget and deadline constraints, settling deterministically once all facts are acquired.",
    },
    {
        "id": "clinical_triage",
        "name": "Clinical Triage (Settled)",
        "category": "valid",
        "filename": "clinical_triage.seek",
        "description": "Valid SEEK program with compound SETTLE WHEN condition (confidence and coverage) settling within budget and deadline.",
    },
    {
        "id": "invalid_syntax",
        "name": "Syntax Errors Demo",
        "category": "invalid",
        "filename": "invalid_syntax.seek",
        "description": "Invalid program demonstrating missing colons, malformed clauses, and line/column syntax diagnostics.",
    },
    {
        "id": "invalid_semantics",
        "name": "Semantic Errors Demo",
        "category": "invalid",
        "filename": "invalid_semantics.seek",
        "description": "Invalid program triggering undefined references, duplicate names, negative cost, and out-of-range reliability.",
    },
]


def load_examples() -> list[dict[str, str]]:
    """Read curated valid and invalid SEEK example files from backend/examples."""
    loaded: list[dict[str, str]] = []
    for meta in EXAMPLE_METADATA:
        file_path = EXAMPLES_DIR / meta["filename"]
        if file_path.is_file():
            loaded.append(
                {
                    "id": meta["id"],
                    "name": meta["name"],
                    "category": meta["category"],
                    "description": meta["description"],
                    "source": file_path.read_text(encoding="utf-8"),
                }
            )
    return loaded


@app.get("/api/health")
def health_check() -> dict[str, Any]:
    """Service readiness endpoint."""
    return {
        "status": "ok",
        "language": "SEEK",
        "stage": 2,
        "capabilities": [
            "lexer",
            "parser",
            "semantic_analyzer",
            "planner",
            "source_executor",
            "runtime",
        ],
    }


@app.get("/api/examples")
def get_examples() -> dict[str, Any]:
    """Return curated valid and invalid SEEK sample programs."""
    return {"examples": load_examples()}


@app.get("/api/fixtures")
def get_fixtures() -> dict[str, Any]:
    """Return the explicit deterministic simulated test fixtures registered in the runtime."""
    return {
        "fixtures": [
            fixture.to_dict()
            for _, fixture in sorted(DEFAULT_SIMULATED_FIXTURES.items())
        ]
    }


@app.post("/api/validate")
@app.post("/api/analyze")
def validate_seek(request: ValidateRequest) -> dict[str, Any]:
    """Lex, parse, and statically validate SEEK source code (Stage 1)."""
    return analyze_seek_source(request.source)


@app.post("/api/run")
@app.post("/api/execute")
def run_seek(request: RunRequest) -> dict[str, Any]:
    """Parse, validate, plan, execute simulated sources, and settle/defer a SEEK program."""
    return run_seek_program(request.source, fixture_overrides=request.fixtures)
