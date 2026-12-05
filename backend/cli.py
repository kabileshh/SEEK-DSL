"""Standard-library CLI runner for the SEEK Stage 1 analyzer and Milestone 2 runtime.

Reads JSON from stdin (`{"source": "...", "fixtures": ...}`) and writes JSON to
stdout using the exact same Python modules (`analyzer.py`, `runtime.py`).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from analyzer import analyze_seek_source
from runtime import run_seek_program
from source_executor import DEFAULT_SIMULATED_FIXTURES

EXAMPLES_DIR = BACKEND_DIR / "examples"
EXAMPLE_METADATA = [
    (
        "emergency_response",
        "Emergency Response (Budget Deferral)",
        "valid",
        "emergency_response.seek",
        "Canonical SEEK program where budget (12) cannot cover all 3 required facts (cost 15), demonstrating deterministic deferral to human.",
    ),
    (
        "emergency_response_settled",
        "Emergency Response (Competing Sources)",
        "valid",
        "emergency_response_settled.seek",
        "Competing sources for location and severity under budget and deadline constraints, settling deterministically once all facts are acquired.",
    ),
    (
        "clinical_triage",
        "Clinical Triage (Settled)",
        "valid",
        "clinical_triage.seek",
        "Valid SEEK program with compound SETTLE WHEN condition (confidence and coverage) settling within budget and deadline.",
    ),
    (
        "invalid_syntax",
        "Syntax Errors Demo",
        "invalid",
        "invalid_syntax.seek",
        "Invalid program demonstrating missing colons, malformed clauses, and line/column syntax diagnostics.",
    ),
    (
        "invalid_semantics",
        "Semantic Errors Demo",
        "invalid",
        "invalid_semantics.seek",
        "Invalid program triggering undefined references, duplicate names, negative cost, and out-of-range reliability.",
    ),
]


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "--validate"

    if mode == "--examples":
        examples = []
        for ex_id, name, cat, filename, desc in EXAMPLE_METADATA:
            path = EXAMPLES_DIR / filename
            if path.is_file():
                examples.append(
                    {
                        "id": ex_id,
                        "name": name,
                        "category": cat,
                        "description": desc,
                        "source": path.read_text(encoding="utf-8"),
                    }
                )
        sys.stdout.write(json.dumps({"examples": examples}))
        return

    if mode == "--fixtures":
        sys.stdout.write(
            json.dumps(
                {
                    "fixtures": [
                        f.to_dict()
                        for _, f in sorted(DEFAULT_SIMULATED_FIXTURES.items())
                    ]
                }
            )
        )
        return

    raw = sys.stdin.read()
    payload = json.loads(raw) if raw.strip() else {"source": ""}
    source = payload.get("source", "")
    if not isinstance(source, str):
        raise SystemExit("Invalid input: 'source' must be a string.")

    if mode == "--run":
        fixtures = payload.get("fixtures")
        result = run_seek_program(
            source,
            fixture_overrides=fixtures if isinstance(fixtures, dict) else None,
        )
    else:
        result = analyze_seek_source(source)

    sys.stdout.write(json.dumps(result))


if __name__ == "__main__":
    main()
