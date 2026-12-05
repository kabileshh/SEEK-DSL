export type StageStatus = 'passed' | 'failed' | 'skipped' | 'deferred';

export interface SeekToken {
  type: string;
  lexeme: string;
  literal: string | number | boolean | null;
  line: number;
  column: number;
  end_column: number;
}

export interface SourceSpan {
  line: number;
  column: number;
  end_line: number;
  end_column: number;
}

export interface SeekDiagnostic {
  stage: 'lexer' | 'parser' | 'semantic';
  severity: 'error' | 'warning';
  code: string;
  message: string;
  line: number;
  column: number;
  end_column: number;
  hint?: string;
}

export interface AstNodeRecord {
  node_type: string;
  span?: SourceSpan;
  [key: string]: unknown;
}

export interface SymbolTable {
  decision_name: string;
  goal: string | null;
  know: Record<string, { value: unknown; type: string; line: number }>;
  need: string[];
  sources: Record<
    string,
    {
      provides: string[];
      cost: number | null;
      reliability: number | null;
      duration?: { duration: number; unit: string; seconds: number } | null;
      duration_seconds?: number;
      line: number;
    }
  >;
  budget: number | null;
  deadline: { duration: number; unit: string } | null;
  otherwise: string | null;
}

export interface SourceEvaluationRecord {
  source_name: string;
  status: 'selected' | 'rejected';
  reason: string;
  provides_missing: string[];
  cost: number;
  reliability: number;
  duration_seconds: number;
}

export interface SourceExecutionResult {
  source_name: string;
  provides: string[];
  acquired_values: Record<string, unknown>;
  reliability: number;
  status: 'success' | 'failed';
  duration_seconds: number;
  cost_incurred: number;
  error: string | null;
  simulated: boolean;
}

export interface FactEvidence {
  fact: string;
  value: unknown;
  source_name: string;
  reliability: number;
}

export interface ExecutionTraceStep {
  step: number;
  cycle?: number;
  phase: 'INITIALIZE' | 'PLAN' | 'EXECUTE' | 'REEVALUATE' | 'OUTCOME';
  title: string;
  detail: string;
  initial_knowledge?: Record<string, unknown>;
  missing_facts?: string[];
  considered_sources?: SourceEvaluationRecord[];
  selected_sources?: string[];
  planned_cost?: number;
  planned_duration_seconds?: number;
  candidate_combinations_evaluated?: number;
  rejected_combinations_count?: number;
  source_result?: SourceExecutionResult;
  newly_acquired?: Record<string, unknown>;
  acquired_knowledge?: Record<string, unknown>;
  decision_confidence?: number;
  acquired_evidence_min_reliability?: number | null;
  information_coverage?: number;
  settle_condition_met?: boolean;
  settle_condition_evaluation?: string;
  can_settle?: boolean;
  final_outcome?: string;
  fallback_action?: string | null;
  remaining_budget?: number;
  remaining_deadline_seconds?: number;
}

export interface ValidationResponse {
  valid: boolean;
  duration_ms: number;
  summary: {
    error_count: number;
    warning_count: number;
    token_count: number;
    ast_node_count: number;
  };
  stages: {
    lexer: {
      status: StageStatus;
      token_count: number;
      error_count: number;
    };
    parser: {
      status: StageStatus;
      node_count: number;
      error_count: number;
    };
    semantic: {
      status: StageStatus;
      error_count: number;
      warning_count: number;
    };
    runtime?: {
      status: StageStatus;
      outcome: string;
      cycles: number;
    };
  };
  tokens: SeekToken[];
  ast: AstNodeRecord | null;
  symbol_table: SymbolTable | null;
  diagnostics: SeekDiagnostic[];
}

export interface RuntimeResponse extends ValidationResponse {
  parsing_status: StageStatus;
  semantic_status: StageStatus;
  execution_status: 'completed' | 'skipped';
  final_outcome: 'SETTLED' | 'DEFERRED' | 'VALIDATION_FAILED';
  outcome_reason: string;
  fallback_action: string | null;
  decision_name: string | null;
  goal: string | null;
  decision_confidence: number;
  acquired_evidence_min_reliability: number | null;
  information_coverage: number;
  initial_knowledge: Record<string, unknown>;
  acquired_knowledge: Record<string, unknown>;
  evidence: Record<string, FactEvidence>;
  required_facts: string[];
  missing_facts: string[];
  selected_sources: string[];
  executed_sources: SourceExecutionResult[];
  budget: {
    initial: number;
    spent: number;
    remaining: number;
  };
  deadline: {
    initial_seconds: number;
    elapsed_seconds: number;
    remaining_seconds: number;
    unit: string;
  };
  cycles_executed?: number;
  execution_trace: ExecutionTraceStep[];
}

export interface SeekExample {
  id: string;
  name: string;
  category: 'valid' | 'invalid';
  description: string;
  source: string;
}

export type ActiveView = 'workspace' | 'grammar' | 'examples';
export type InspectorTab = 'runtime' | 'ast' | 'diagnostics' | 'tokens' | 'symbols';
