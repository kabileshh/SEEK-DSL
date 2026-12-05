# SEEK Studio — Decision Language Interpreter & Runtime (Stage 1 + Milestone 2)

SEEK Studio is a full-stack IDE, compiler front-end, and deterministic decision runtime for **SEEK**, an information-first decision programming language.

It runs strictly deterministic Python modules—with **no `eval()`/`exec()`**, **no Gemini or external LLM decision logic**, and **explicit fixture-backed simulated sources** (never inventing unconfigured facts).

## Project Structure

```text
.
├── backend/
│   ├── tokens.py            # TokenType enum (including DURATION), keyword table, Token dataclass
│   ├── lexer.py             # Indentation-aware scanner emitting INDENT/DEDENT tokens
│   ├── ast_nodes.py         # Typed AST node dataclasses with SourceSpan & JSON serialization
│   ├── parser.py            # Recursive-descent LL(k) parser with section-level error recovery
│   ├── semantic.py          # Multi-pass static semantic analyzer & time-unit normalization
│   ├── analyzer.py          # Stage 1 static analysis pipeline (Lexer -> Parser -> Semantic)
│   ├── planner.py           # Milestone 2 deterministic combinatorial decision planner
│   ├── source_executor.py   # SourceAdapter interface & explicit fixture-backed SimulatedSourceAdapter
│   ├── runtime.py           # Milestone 2 runtime orchestrator (PARSE->VALIDATE->PLAN->EXECUTE->REEVALUATE)
│   ├── main.py              # FastAPI server (/api/health, /api/validate, /api/run, /api/examples, /api/fixtures)
│   ├── cli.py               # Stdlib CLI runner invoking the exact same Python modules
│   ├── requirements.txt     # FastAPI, Uvicorn, Pydantic, Pytest, HTTPX
│   ├── examples/            # Valid & invalid .seek test programs
│   └── tests/               # Pytest suite (44 tests covering lexer, parser, semantic, planner, runtime, API)
├── docs/
│   └── GRAMMAR.md           # Formal EBNF grammar, AST hierarchy, planner algorithm, and confidence model
├── src/
│   ├── App.tsx              # SEEK Studio IDE shell
│   ├── types/seek.ts        # Shared TypeScript types for validation & runtime endpoints
│   └── components/          # TopBar, CodeEditor, PipelineSummary, RuntimeView, AstViewer, DiagnosticsPanel, TokenTable, SymbolTableView, GrammarView, ExamplesView
├── server.ts                # Express host (port 3000) managing FastAPI subprocess + Vite
└── package.json
```

## Grammar, Planner & Confidence Documentation

See [`docs/GRAMMAR.md`](docs/GRAMMAR.md) for the formal EBNF grammar, AST node hierarchy, deterministic planner tie-breaking algorithm and limitations, confidence formula, and diagnostic codes (`LEX*`, `SYN*`, `SEM*`).

## Running the Backend (FastAPI)

Install Python dependencies:

```bash
pip install -r backend/requirements.txt
```

Start FastAPI directly:

```bash
cd backend
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### API Endpoints

- `GET /api/health` — Readiness and Stage 2 runtime capabilities.
- `GET /api/examples` — Curated valid and invalid SEEK programs.
- `GET /api/fixtures` — Explicit deterministic simulated source fixtures registered in the runtime.
- `POST /api/validate` (and `/api/analyze`) — Stage 1 lexical, syntactic, and semantic validation only.
- `POST /api/run` (and `/api/execute`) — Full Milestone 2 execution (`PARSE -> VALIDATE -> PLAN -> EXECUTE -> UPDATE KNOWLEDGE -> REEVALUATE`) returning parsing/validation/execution status, acquired knowledge, selected sources, confidence, outcome (`SETTLED` / `DEFERRED`), remaining budget/time, and full step-by-step execution trace.

## Running the Full-Stack Studio

```bash
npm install
npm run dev
```

## Running Tests

```bash
pytest -v backend/tests
```

*(If using the local `backend/.pydeps` target directory: `PYTHONPATH=backend/.pydeps:backend python3 -m pytest -v backend/tests`.)*
