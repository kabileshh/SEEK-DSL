"""FastAPI backend for SEEK Studio (Stage 1: Interpreter Foundation).

Exposes REST endpoints to validate SEEK source code through the lexical,
syntactic, and static semantic analysis pipeline.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

# Ensure sibling modules (tokens, lexer, ast_nodes, parser, semantic, analyzer) resolve
# regardless of the working directory used to launch uvicorn or pytest.
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from analyzer import analyze_seek_source

EXAMPLES_DIR = BACKEND_DIR / "examples"

app = FastAPI(
    title="SEEK Language Interpreter API",
    description="Stage 1 static analysis API for the SEEK decision programming language (Lexer, Parser, Semantic Analyzer).",
    version="0.1.0",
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


EXAMPLE_METADATA: list[dict[str, str]] = [
    {
        "id": "emergency_response",
        "name": "Emergency Response",
        "category": "valid",
        "filename": "emergency_response.seek",
        "description": "Canonical SEEK program selecting the safest response team under budget and deadline constraints.",
    },
    {
        "id": "clinical_triage",
        "name": "Clinical Triage",
        "category": "valid",
        "filename": "clinical_triage.seek",
        "description": "Valid SEEK program with compound SETTLE WHEN condition and multiple information sources.",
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
        "stage": 1,
        "capabilities": ["lexer", "parser", "semantic_analyzer"],
    }


@app.get("/api/examples")
def get_examples() -> dict[str, Any]:
    """Return curated valid and invalid SEEK sample programs."""
    return {"examples": load_examples()}


@app.post("/api/validate")
@app.post("/api/analyze")
def validate_seek(request: ValidateRequest) -> dict[str, Any]:
    """Lex, parse, and statically validate SEEK source code."""
    return analyze_seek_source(request.source)
