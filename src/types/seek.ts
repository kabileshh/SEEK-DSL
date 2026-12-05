export type StageStatus = 'passed' | 'failed' | 'skipped';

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
      line: number;
    }
  >;
  budget: number | null;
  deadline: { duration: number; unit: string } | null;
  otherwise: string | null;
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
  };
  tokens: SeekToken[];
  ast: AstNodeRecord | null;
  symbol_table: SymbolTable | null;
  diagnostics: SeekDiagnostic[];
}

export interface SeekExample {
  id: string;
  name: string;
  category: 'valid' | 'invalid';
  description: string;
  source: string;
}

export type ActiveView = 'workspace' | 'grammar' | 'examples';
export type InspectorTab = 'ast' | 'diagnostics' | 'tokens' | 'symbols';
