# SEEK Language Grammar & AST Specification (Stage 1)

SEEK is an information-first decision programming language. A SEEK program declares a decision goal, known facts, required information items, available information sources with cost and reliability attributes, resource limits (`BUDGET`, `DEADLINE`), stopping criteria (`SETTLE WHEN`), and a fallback policy (`OTHERWISE`).

## 1. Lexical Structure

SEEK uses significant indentation (similar to Python). The scanner (`backend/lexer.py`) tracks an indentation stack and emits explicit `NEWLINE`, `INDENT`, and `DEDENT` tokens alongside keywords, identifiers, literals, and operators.

- **Comments**: `#` through end of line (ignored by the parser).
- **Keywords**: `DECISION`, `GOAL`, `KNOW`, `NEED`, `SOURCE`, `PROVIDES`, `COST`, `RELIABILITY`, `BUDGET`, `DEADLINE`, `SETTLE`, `WHEN`, `OTHERWISE`, `AND`, `OR`, `true`, `false`.
- **Identifiers**: `[A-Za-z_][A-Za-z0-9_]*`
- **Numeric literals**: `INTEGER` (`[0-9]+`) and `FLOAT` (`[0-9]+\.[0-9]+`). Signed values are parsed via unary `+` / `-` tokens so negative numbers reach semantic validation cleanly.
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
                     | "RELIABILITY" signed_number NEWLINE ;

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
      │    └── ReliabilityClauseNode (score: LiteralNode)
      ├── BudgetSectionNode (amount: LiteralNode)
      ├── DeadlineSectionNode (duration: LiteralNode, unit: IdentifierNode)
      ├── SettleWhenSectionNode (condition: ConditionExprNode)
      │    ├── ComparisonExprNode (left: IdentifierNode, operator: str, right: LiteralNode)
      │    └── LogicalExprNode (operator: "AND"|"OR", left: ConditionExprNode, right: ConditionExprNode)
      └── OtherwiseSectionNode (action: IdentifierNode)
```

## 4. Static Semantic Validation Rules

Implemented in `backend/semantic.py` across three validation passes over the AST:

1. **Decision & Section Completeness (`SEM001`–`SEM005`)**:
   - Valid `DECISION <Name>` header.
   - Required sections present: `GOAL`, `NEED`, `BUDGET`, `DEADLINE`, `SETTLE WHEN`, `OTHERWISE`, and at least one `SOURCE`.
   - Singleton sections (`GOAL`, `KNOW`, `NEED`, `BUDGET`, `DEADLINE`, `SETTLE WHEN`, `OTHERWISE`) cannot be duplicated.
2. **Declaration Uniqueness (`SEM006`–`SEM010`)**:
   - Duplicate `KNOW` keys, duplicate `NEED` identifiers, `KNOW`/`NEED` name collisions, and duplicate `SOURCE` names are rejected.
3. **Source Contracts & Reference Resolution (`SEM011`–`SEM017`, `SEM101`)**:
   - Every `SOURCE` must declare `PROVIDES`, `COST`, and `RELIABILITY` (without duplicate `COST` or `RELIABILITY` clauses).
   - Every `PROVIDES` identifier must reference a symbol declared in `NEED`.
   - Any `NEED` item not provided by any `SOURCE` produces warning `SEM101`.
4. **Domain & Range Checks (`SEM018`–`SEM022`)**:
   - `COST >= 0`
   - `0.0 <= RELIABILITY <= 1.0`
   - `BUDGET >= 0`
   - `DEADLINE` duration `> 0` with a recognized time unit (`ms`, `seconds`, `minutes`, `hours`, `days`, etc.).
5. **Settlement & Fallback Validation (`SEM023`–`SEM027`)**:
   - Left/right identifiers in `SETTLE WHEN` must be built-in metrics (`DECISION_CONFIDENCE`, `TOTAL_COST`, `ELAPSED_TIME`, `INFORMATION_COVERAGE`) or declared `KNOW`/`NEED` symbols.
   - `DECISION_CONFIDENCE` and `INFORMATION_COVERAGE` thresholds must lie in `[0.0, 1.0]`.
   - `OTHERWISE` action must be a supported fallback directive (`DEFER_TO_HUMAN`, `ESCALATE`, `ABORT`, `RETRY`, `USE_DEFAULT`, `REQUEST_MORE_BUDGET`).
