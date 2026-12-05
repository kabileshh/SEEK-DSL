import { AlertTriangle, CheckCircle2, MinusCircle, XCircle } from 'lucide-react';
import type { StageStatus, ValidationResponse } from '../types/seek';

interface PipelineSummaryProps {
  result: ValidationResponse | null;
  isValidating: boolean;
  networkError: string | null;
}

function StageStatusIndicator({ status }: { status: StageStatus | 'pending' }) {
  if (status === 'passed') {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-700">
        <CheckCircle2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
        <span>Passed</span>
      </span>
    );
  }
  if (status === 'failed') {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-red-700">
        <XCircle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
        <span>Failed</span>
      </span>
    );
  }
  if (status === 'skipped') {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs font-medium text-amber-700">
        <MinusCircle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
        <span>Skipped</span>
      </span>
    );
  }
  return (
    <span className="text-xs font-medium text-slate-400">Waiting</span>
  );
}

export function PipelineSummary({
  result,
  isValidating,
  networkError,
}: PipelineSummaryProps) {
  if (networkError) {
    return (
      <div
        role="alert"
        className="px-5 py-3.5 bg-red-50 border-b border-red-200 flex items-start gap-2.5 text-sm text-red-800"
      >
        <XCircle className="w-4 h-4 mt-0.5 shrink-0 text-red-600" aria-hidden="true" />
        <div>
          <p className="font-semibold">Backend request failed</p>
          <p className="text-xs text-red-700 mt-0.5">{networkError}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="shrink-0 bg-white border-b border-slate-200">
      {/* Overall Result Header */}
      <div className="px-5 py-3 border-b border-slate-100 flex items-center justify-between gap-4">
        <div className="flex items-center gap-2.5 min-w-0">
          {isValidating ? (
            <span className="text-sm font-semibold text-slate-700">
              Running static analysis...
            </span>
          ) : !result ? (
            <span className="text-sm font-semibold text-slate-700">
              Ready to validate SEEK source
            </span>
          ) : result.valid ? (
            <>
              <CheckCircle2
                className="w-4 h-4 text-emerald-600 shrink-0"
                aria-hidden="true"
              />
              <span className="text-sm font-semibold text-slate-900">
                Validation passed
              </span>
              {result.summary.warning_count > 0 && (
                <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-700 ml-1">
                  <AlertTriangle className="w-3.5 h-3.5" aria-hidden="true" />
                  <span className="tabular-nums">
                    {result.summary.warning_count}{' '}
                    {result.summary.warning_count === 1 ? 'warning' : 'warnings'}
                  </span>
                </span>
              )}
            </>
          ) : (
            <>
              <XCircle
                className="w-4 h-4 text-red-600 shrink-0"
                aria-hidden="true"
              />
              <span className="text-sm font-semibold text-red-800">
                Validation failed with{' '}
                <span className="tabular-nums">{result.summary.error_count}</span>{' '}
                {result.summary.error_count === 1 ? 'error' : 'errors'}
              </span>
            </>
          )}
        </div>

        {result && (
          <div className="text-xs text-slate-500 font-mono tabular-nums whitespace-nowrap shrink-0">
            {result.duration_ms.toFixed(2)} ms
          </div>
        )}
      </div>

      {/* 3-Stage Compiler Pipeline Strip */}
      <div className="grid grid-cols-3 divide-x divide-slate-200">
        {/* Stage 1: Lexer */}
        <div className="px-5 py-3">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-semibold text-slate-700">1. Lexer</span>
            <StageStatusIndicator
              status={result ? result.stages.lexer.status : 'pending'}
            />
          </div>
          <p className="mt-1 text-xs text-slate-500 font-mono tabular-nums">
            {result
              ? `${result.stages.lexer.token_count} tokens · ${result.stages.lexer.error_count} errors`
              : 'Not run'}
          </p>
        </div>

        {/* Stage 2: Parser */}
        <div className="px-5 py-3">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-semibold text-slate-700">2. Parser</span>
            <StageStatusIndicator
              status={result ? result.stages.parser.status : 'pending'}
            />
          </div>
          <p className="mt-1 text-xs text-slate-500 font-mono tabular-nums">
            {result
              ? `${result.stages.parser.node_count} AST nodes · ${result.stages.parser.error_count} errors`
              : 'Not run'}
          </p>
        </div>

        {/* Stage 3: Semantic */}
        <div className="px-5 py-3">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-semibold text-slate-700">3. Semantic</span>
            <StageStatusIndicator
              status={result ? result.stages.semantic.status : 'pending'}
            />
          </div>
          <p className="mt-1 text-xs text-slate-500 font-mono tabular-nums">
            {result
              ? `${result.stages.semantic.error_count} errors · ${result.stages.semantic.warning_count} warnings`
              : 'Not run'}
          </p>
        </div>
      </div>
    </div>
  );
}
