"""Stage 1 SEEK analysis pipeline (Lexer -> Parser -> Semantic Analyzer).

Strictly deterministic static compiler front-end. Performs no eval/exec,
no LLM calls, no decision planning, and no information-source execution.
"""

from __future__ import annotations

import time
from typing import Any

from ast_nodes import count_ast_nodes
from lexer import Diagnostic, Lexer
from parser import Parser
from semantic import SemanticAnalyzer


def analyze_seek_source(source: str) -> dict[str, Any]:
    """Run lexical analysis, recursive-descent parsing, and semantic validation."""
    started = time.perf_counter()

    # Stage 1: Lexical analysis
    lexer = Lexer(source)
    tokens, lexer_errors = lexer.tokenize()
    lexer_passed = len(lexer_errors) == 0

    # Stage 2: Parsing (run when lexer produces no fatal errors; still attempt parse if tokens exist)
    ast_dict: dict[str, Any] | None = None
    parser_errors: list[Diagnostic] = []
    parser_status = "skipped"
    node_count = 0
    program = None

    if lexer_passed:
        parser = Parser(tokens)
        program, parser_errors = parser.parse()
        if program is not None:
            ast_dict = program.to_dict()
            node_count = count_ast_nodes(ast_dict)
        parser_status = "passed" if len(parser_errors) == 0 else "failed"

    # Stage 3: Static semantic analysis (run when parsing produced an AST and no syntax errors)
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
    all_diagnostics.sort(key=lambda d: (d.line, d.column, 0 if d.severity == "error" else 1))

    error_count = sum(1 for d in all_diagnostics if d.severity == "error")
    warning_count = sum(1 for d in all_diagnostics if d.severity == "warning")
    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)

    return {
        "valid": error_count == 0,
        "duration_ms": elapsed_ms,
        "summary": {
            "error_count": error_count,
            "warning_count": warning_count,
            "token_count": len(tokens),
            "ast_node_count": node_count,
        },
        "stages": {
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
        },
        "tokens": [t.to_dict() for t in tokens],
        "ast": ast_dict,
        "symbol_table": symbol_table_dict,
        "diagnostics": [d.to_dict() for d in all_diagnostics],
    }
