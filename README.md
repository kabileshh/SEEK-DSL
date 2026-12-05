# SEEK Studio — Stage 1 Interpreter Foundation

SEEK Studio is a full-stack IDE and static language front-end for **SEEK**, an information-first decision programming language.

Stage 1 implements a deterministic compiler front-end in Python (`tokens.py`, `lexer.py`, `ast_nodes.py`, `parser.py`, `semantic.py`), exposed over FastAPI (`main.py`) and paired with a React + TypeScript IDE frontend. It performs **lexical analysis, recursive-descent parsing, and static semantic validation only** — with no `eval()`/`exec()`, no LLM calls, no decision planner, and no source execution.

## Project Structure

```text
.
├── backend/
│   ├── tokens.py            # TokenType enum, keyword table, Token dataclass
│   ├── lexer.py             # Indentation-aware scanner emitting INDENT/DEDENT tokens
│   ├── ast_nodes.py         # Typed AST node dataclasses with SourceSpan & JSON serialization
│   ├── parser.py            # Recursive-descent LL(k) parser with error recovery
│   ├── semantic.py          # Multi-pass static semantic analyzer & symbol table builder
│   ├── analyzer.py          # Stage 1 pipeline orchestrator (Lexer -> Parser -> Semantic)
│   ├── main.py              # FastAPI server (/api/health, /api/validate, /api/examples)
│   ├── cli.py               # Stdlib-only CLI bridge for the same Python modules
│   ├── requirements.txt     # FastAPI, Uvicorn, Pydantic, Pytest, HTTPX
│   ├── examples/            # Valid & invalid .seek test programs
│   └── tests/               # Pytest unit & FastAPI integration test suite
├── docs/
│   └── GRAMMAR.md           # Formal EBNF grammar, AST hierarchy, and semantic rules
├── src/
│   ├── App.tsx              # SEEK Studio IDE shell
│   ├── types/seek.ts        # Shared API & AST TypeScript types
│   └── components/          # TopBar, CodeEditor, PipelineSummary, AstViewer, DiagnosticsPanel, TokenTable, SymbolTableView, GrammarView, ExamplesView
├── server.ts                # Express host (port 3000) managing FastAPI subprocess + Vite
└── package.json
```

## Grammar & AST Documentation

See [`docs/GRAMMAR.md`](docs/GRAMMAR.md) for the complete EBNF grammar, AST node hierarchy, and semantic diagnostic codes (`LEX*`, `SYN*`, `SEM*`).

## Running the Backend (FastAPI)

Install Python dependencies:

```bash
pip install -r backend/requirements.txt
```

Start the FastAPI server directly:

```bash
cd backend
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### API Endpoints

- `GET /api/health` — Backend readiness and Stage 1 capabilities.
- `GET /api/examples` — Curated valid and invalid SEEK programs from `backend/examples/`.
- `POST /api/validate` — Accepts `{"source": "..."}` and returns stage statuses (`lexer`, `parser`, `semantic`), token stream, AST, symbol table, and line/column diagnostics.

## Running the Full-Stack Studio

Install Node dependencies and start the integrated server (launches FastAPI on port `8000` and serves SEEK Studio on port `3000`):

```bash
npm install
npm run dev
```

## Running Unit & API Tests

Run the full Python test suite covering the lexer, parser, semantic analyzer, and FastAPI endpoints:

```bash
pytest -v backend/tests
```
