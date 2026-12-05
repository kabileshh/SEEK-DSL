const EBNF_GRAMMAR = `program            ::= { NEWLINE } decision_decl { NEWLINE } EOF ;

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
goal_body          ::= STRING NEWLINE | { non_newline_token }+ NEWLINE ;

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
literal            ::= signed_number | STRING | "true" | "false" | IDENTIFIER ;`;

const AST_HIERARCHY = `ProgramNode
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
      │    └── ComparisonExprNode | LogicalExprNode
      └── OtherwiseSectionNode (action: IdentifierNode)`;

const SEMANTIC_RULES = [
  {
    code: 'SEM001–SEM004',
    rule: 'Decision & Section Completeness',
    detail:
      'Verifies valid DECISION header, required sections (GOAL, NEED, BUDGET, DEADLINE, SETTLE WHEN, OTHERWISE), and prohibits duplicate singleton blocks.',
  },
  {
    code: 'SEM006–SEM010',
    rule: 'Declaration Uniqueness',
    detail:
      'Detects duplicate KNOW keys, duplicate NEED items, KNOW/NEED name collisions, and duplicate SOURCE declarations.',
  },
  {
    code: 'SEM011–SEM017',
    rule: 'Source Contracts & Reference Resolution',
    detail:
      'Requires PROVIDES, COST, and RELIABILITY on every SOURCE and validates that every PROVIDES target is declared in NEED.',
  },
  {
    code: 'SEM018–SEM022',
    rule: 'Numeric Bounds & Time Units',
    detail:
      'Enforces COST >= 0, RELIABILITY in [0.0, 1.0], BUDGET >= 0, DEADLINE duration > 0, and recognized time units.',
  },
  {
    code: 'SEM023–SEM030',
    rule: 'Settlement, Fallback & Source Duration',
    detail:
      'Checks SETTLE WHEN identifiers and confidence bounds, valid OTHERWISE directives, and optional SOURCE DURATION bounds (>= 0) and units.',
  },
];

export function GrammarView() {
  return (
    <main className="flex-1 overflow-auto bg-slate-50">
      <div className="max-w-5xl mx-auto px-8 py-10 space-y-10">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            SEEK Language & Runtime Specification
          </h1>
          <p className="text-sm text-slate-600 mt-1.5 max-w-2xl leading-relaxed">
            Formal EBNF grammar, Abstract Syntax Tree hierarchy, static validation rules, and Milestone 2 deterministic planner and confidence specifications.
          </p>
        </div>

        <section className="space-y-3">
          <h2 className="text-base font-semibold text-slate-900">
            01. Formal EBNF Grammar
          </h2>
          <div className="bg-white border border-slate-200 rounded-lg p-5 overflow-x-auto">
            <pre className="font-mono text-xs leading-6 text-slate-800 whitespace-pre">
              {EBNF_GRAMMAR}
            </pre>
          </div>
        </section>

        <section className="space-y-3">
          <h2 className="text-base font-semibold text-slate-900">
            02. Abstract Syntax Tree Structure
          </h2>
          <div className="bg-white border border-slate-200 rounded-lg p-5 overflow-x-auto">
            <pre className="font-mono text-xs leading-6 text-slate-800 whitespace-pre">
              {AST_HIERARCHY}
            </pre>
          </div>
        </section>

        <section className="space-y-3">
          <h2 className="text-base font-semibold text-slate-900">
            03. Static Semantic Validation Rules
          </h2>
          <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
            <table className="w-full text-left border-collapse">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600">
                <tr>
                  <th className="py-2.5 px-4 w-36">Codes</th>
                  <th className="py-2.5 px-4 w-64">Check</th>
                  <th className="py-2.5 px-4">Description</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 text-sm">
                {SEMANTIC_RULES.map((item) => (
                  <tr key={item.code}>
                    <td className="py-3 px-4 font-mono text-xs font-semibold text-blue-700 align-top">
                      {item.code}
                    </td>
                    <td className="py-3 px-4 font-medium text-slate-900 align-top">
                      {item.rule}
                    </td>
                    <td className="py-3 px-4 text-slate-600 text-xs leading-relaxed align-top">
                      {item.detail}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="space-y-3">
          <h2 className="text-base font-semibold text-slate-900">
            04. Deterministic Planner & Confidence Model
          </h2>
          <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4 text-xs text-slate-700 leading-relaxed">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                Combinatorial Planner Ranking Order
              </h3>
              <p className="mt-1">
                Given missing required facts, unattempted sources, remaining budget, and remaining deadline, the planner enumerates feasible non-redundant source combinations and ranks them strictly by:
              </p>
              <ol className="list-decimal list-inside mt-2 space-y-1 font-mono text-slate-800">
                <li>Reject any combination exceeding remaining budget or deadline.</li>
                <li>Maximize count of missing required facts covered.</li>
                <li>Maximize minimum source reliability in the combination.</li>
                <li>Minimize total acquisition cost.</li>
                <li>Minimize total sequential execution duration.</li>
                <li>Break remaining ties deterministically by sorted source names.</li>
              </ol>
              <p className="mt-2 text-slate-500">
                Limitation: This Milestone 2 planner optimizes deterministic worst-case reliability and coverage under sequential duration sums; it does not compute Bayesian expected value of information (VOI) or parallel execution schedules.
              </p>
            </div>

            <div className="pt-3 border-t border-slate-200">
              <h3 className="text-sm font-semibold text-slate-900">
                Confidence & Settlement Rule
              </h3>
              <p className="mt-1">
                Each acquired required fact inherits the reliability of its supporting source. Missing facts contribute 0.0 reliability and are never treated as reliable evidence. Decision confidence equals the minimum reliability across all required facts (never averaged). SEEK settles only when all required facts have been acquired and the SETTLE WHEN AST condition evaluates to true; otherwise it replans or executes the OTHERWISE fallback.
              </p>
            </div>
          </div>
        </section>
      </div>
    </main>
  );
}
