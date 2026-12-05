"""Standard-library CLI runner for the SEEK Stage 1 analyzer.

Reads SEEK source code from stdin (or returns examples with `--examples`) and
prints JSON to stdout using the exact same tokens/lexer/parser/semantic modules.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from analyzer import analyze_seek_source

EXAMPLES_DIR = BACKEND_DIR / "examples"
EXAMPLE_METADATA = [
    (
        "emergency_response",
        "Emergency Response",
        "valid",
        "emergency_response.seek",
        "Canonical SEEK program selecting the safest response team under budget and deadline constraints.",
    ),
    (
        "clinical_triage",
        "Clinical Triage",
        "valid",
        "clinical_triage.seek",
        "Valid SEEK program with compound SETTLE WHEN condition and multiple information sources.",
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
    if len(sys.argv) > 1 and sys.argv[1] == "--examples":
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

    raw = sys.stdin.read()
    payload = json.loads(raw) if raw.strip() else {"source": ""}
    source = payload.get("source", "")
    if not isinstance(source, str):
        raise SystemExit("Invalid input: 'source' must be a string.")
    result = analyze_seek_source(source)
    sys.stdout.write(json.dumps(result))


if __name__ == "__main__":
    main()
