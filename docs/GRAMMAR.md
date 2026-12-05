# SEEK Language Grammar, AST & Runtime Specification (Stage 1 + Milestone 2)

SEEK is an information-first decision programming language. A SEEK program declares a decision goal, known facts, required information items, available information sources with cost, reliability, and optional execution duration attributes, resource limits (`BUDGET`, `DEADLINE`), stopping criteria (`SETTLE WHEN`), and a fallback policy (`OTHERWISE`).

## 1. Lexical Structure

SEEK uses significant indentation. The scanner (`backend/lexer.py`) tracks an indentation stack and emits explicit `NEWLINE`, `INDENT`, and `DEDENT` tokens alongside keywords, identifiers, literals, and operators.

- **Comments**: `#` through end of line.
- **Keywords**: `DECISION`, `GOAL`, `KNOW`, `NEED`, `SOURCE`, `PROVIDES`, `COST`, `RELIABILITY`, `DURATION`, `BUDGET`, `DEADLINE`, `SETTLE`, `WHEN`, `OTHERWISE`, `AND`, `OR`, `true`, `false`.
- **Identifiers**: `[A-Za-z_][A-Za-z0-9_]*`
- **Numeric literals**: `INTEGER` (`[0-9]+`) and `FLOAT` (`[0-9]+\.[0-9]+`). Signed values use unary `+` / `-` tokens.
- **String literals**: Double-quoted strings with standard escapes (`\n`, `\t`, `\r`, `\"`, `\\`).
- **Operators & punctuation**: `:`, `=`, `==`, `!=`, `>=`, `<=`, `>`, `<`, `-`, `+`, `,`, `.`.

## 2. Formal EBNF Grammar

```ebnf
program            ::= { NEWLINE } decision_decl { NEWLINE } EOF ;

decision_decl      ::= "DECISION" IDENTIFIER NEWLINE { section } ;

section            ::= goal_section
                     | know_section
                     | need_section
                     | source_section
                     | budget_section
                     | deadline_section
                     | settle_section
                     | otherwise_section ;

goal_section       ::= "GOAL" ":" NEWLINE INDENT goal_body DEDENT ;
goal_body          ::= STRING NEWLINE
                     | { non_newline_token }+ NEWLINE ;

know_section       ::= "KNOW" ":" NEWLINE INDENT { know_entry } DEDENT ;
know_entry         ::= IDENTIFIER "=" literal NEWLINE ;

need_section       ::= "NEED" ":" NEWLINE INDENT { IDENTIFIER NEWLINE } DEDENT ;

source_section     ::= "SOURCE" IDENTIFIER ":" NEWLINE INDENT { source_attr } DEDENT ;
source_attr        ::= "PROVIDES" IDENTIFIER NEWLINE
                     | "COST" signed_number NEWLINE
                     | "RELIABILITY" signed_number NEWLINE
                     | "DURATION" signed_number IDENTIFIER NEWLINE ;

budget_section     ::= "BUDGET" ":" NEWLINE INDENT signed_number NEWLINE DEDENT ;

deadline_section   ::= "DEADLINE" ":" NEWLINE INDENT signed_number IDENTIFIER NEWLINE DEDENT ;

settle_section     ::= "SETTLE" "WHEN" ":" NEWLINE INDENT condition_expr NEWLINE DEDENT ;
condition_expr     ::= comparison_expr { ( "AND" | "OR" ) comparison_expr } ;
comparison_expr    ::= IDENTIFIER comp_op literal ;
comp_op            ::= "==" | "!=" | ">=" | "<=" | ">" | "<" ;

otherwise_section  ::= "OTHERWISE" ":" NEWLINE INDENT IDENTIFIER NEWLINE DEDENT ;

signed_number      ::= [ "+" | "-" ] ( INTEGER | FLOAT ) ;
literal            ::= signed_number | STRING | "true" | "false" | IDENTIFIER ;
```

`DURATION` on `SOURCE` is optional for backward compatibility with Stage 1 programs; when omitted, the source's declared duration defaults to `0.0 seconds`.

## 3. Abstract Syntax Tree (AST) Structure

Every node in `backend/ast_nodes.py` is an immutable `@dataclass` carrying a 1-indexed `SourceSpan(line, column, end_line, end_column)` and a `to_dict()` serializer.

```text
ProgramNode
 └── DecisionNode (name: IdentifierNode, sections: SectionNode[])
      ├── GoalSectionNode (description: str, quoted: bool)
      ├── KnowSectionNode (entries: KnowEntryNode[])
      │    └── KnowEntryNode (name: IdentifierNode, value: LiteralNode)
      ├── NeedSectionNode (items: IdentifierNode[])
      ├── SourceSectionNode (name: IdentifierNode, attributes: SourceAttributeNode[])
      │    ├── ProvidesClauseNode (target: IdentifierNode)
      │    ├── CostClauseNode (amount: LiteralNode)
      │    ├── ReliabilityClauseNode (score: LiteralNode)
      │    └── DurationClauseNode (duration: LiteralNode, unit: IdentifierNode)  [optional]
      ├── BudgetSectionNode (amount: LiteralNode)
      ├── DeadlineSectionNode (duration: LiteralNode, unit: IdentifierNode)
      ├── SettleWhenSectionNode (condition: ConditionExprNode)
      │    ├── ComparisonExprNode (left: IdentifierNode, operator: str, right: LiteralNode)
      │    └── LogicalExprNode (operator: "AND"|"OR", left: ConditionExprNode, right: ConditionExprNode)
      └── OtherwiseSectionNode (action: IdentifierNode)
```

## 4. Static Semantic Validation Rules (`backend/semantic.py`)

- `SEM001`–`SEM005`: Decision header and required/singleton section completeness.
- `SEM006`–`SEM010`: Declaration uniqueness across `KNOW`, `NEED`, and `SOURCE` (plus `KNOW`/`NEED` collision check).
- `SEM011`–`SEM017`, `SEM101`: Required `PROVIDES`, `COST`, and `RELIABILITY` clauses on `SOURCE`, reference resolution against `NEED`, and uncovered-need warnings.
- `SEM018`–`SEM022`: Non-negative `COST`/`BUDGET`, `RELIABILITY` in `[0.0, 1.0]`, positive `DEADLINE`, and valid time units.
- `SEM023`–`SEM027`: `SETTLE WHEN` identifier resolution, `[0.0, 1.0]` confidence bounds, and valid `OTHERWISE` fallback directives.
- `SEM028`–`SEM030`: Optional `SOURCE` `DURATION` uniqueness, non-negative value (`>= 0`), and valid time unit.

## 5. Deterministic Planner Algorithm & Limitations (`backend/planner.py`)

On each planning cycle, `DecisionPlanner.plan()` receives the currently missing required facts, unattempted sources, remaining budget, and remaining deadline (normalized to seconds):

1. Filter out sources that provide no currently missing facts or individually exceed remaining budget or deadline (recording explicit rejection reasons).
2. Prune sources strictly dominated for an identical missing-fact set (equal or better reliability, cost, and duration). Dominated backups automatically become eligible on a later cycle if the superior source fails during execution.
3. Enumerate all non-empty, minimal-redundant combinations whose additive cost fits within `remaining_budget` and whose sequential duration sum fits within `remaining_deadline_seconds`.
4. Rank feasible combinations strictly by the deterministic tuple:
   1. **Greatest number of missing required facts covered** (descending)
   2. **Highest minimum source reliability** (descending)
   3. **Lowest total cost** (ascending)
   4. **Shortest total execution duration** (ascending)
   5. **Sorted tuple of source names** (ascending deterministic tie-breaker)

### Limitations
- This Milestone 2 planner optimizes deterministic fact coverage and worst-case reliability under additive cost and sequential execution time.
- It does **not** compute Bayesian expected value of information (VOI), probabilistic failure-adjusted utility, parallel source execution schedules, or optimal real-world decisions.

## 6. Confidence Model & Execution Lifecycle (`backend/runtime.py`)

Lifecycle: `PARSE -> VALIDATE -> PLAN -> EXECUTE -> UPDATE KNOWLEDGE -> REEVALUATE`.

- **Evidence binding**: Each acquired required fact (`f ∈ NEED`) is bound to the reliability of its supporting source.
- **Decision confidence formula**:
  - Missing required facts have reliability `0.0` and are never treated as reliable evidence.
  - If any required fact is missing: `DECISION_CONFIDENCE = 0.0`.
  - Once all required facts are acquired: `DECISION_CONFIDENCE = min(evidence[f].reliability for f in NEED)`.
  - Reliabilities are never averaged.
- **Settlement rule**: SEEK settles **only** when `len(missing_facts) == 0` **AND** the `SETTLE WHEN` AST condition evaluates to `True` (evaluated directly over AST nodes without `eval()` or `exec()`).
- **Termination & Fallback**: The runtime tracks attempted sources to prevent infinite loops and stops cleanly when settled, when no feasible plan remains, when budget or deadline is exhausted, or when source failures leave no viable alternative—invoking the declared `OTHERWISE` fallback directive (e.g., `DEFER_TO_HUMAN`).
