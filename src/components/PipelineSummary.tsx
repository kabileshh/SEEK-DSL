import {
  AlertTriangle,
  ArrowRightCircle,
  CheckCircle2,
  MinusCircle,
  XCircle,
} from 'lucide-react';
import type { RuntimeResponse, StageStatus, ValidationResponse } from '../types/seek';

interface PipelineSummaryProps {
  result: ValidationResponse | RuntimeResponse | null;
  isValidating: boolean;
  networkError: string | null;
}

function isRuntimeResponse(
  res: ValidationResponse | RuntimeResponse | null
): res is RuntimeResponse {
  return res !== null && 'execution_status' in res;
}

function StageStatusIndicator({
  status,
  passedLabel = 'Passed',
}: {
  status: StageStatus | 'pending';
  passedLabel?: string;
}) {
  if (status === 'passed') {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-700 whitespace-nowrap">
        <CheckCircle2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
        <span>{passedLabel}</span>
      </span>
    );
  }
  if (status === 'deferred') {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-amber-700 whitespace-nowrap">
        <ArrowRightCircle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
        <span>Deferred</span>
      </span>
    );
  }
  if (status === 'failed') {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-red-700 whitespace-nowrap">
        <XCircle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
        <span>Failed</span>
      </span>
    );
  }
  if (status === 'skipped') {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 whitespace-nowrap">
        <MinusCircle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
        <span>Skipped</span>
      </span>
    );
  }
  return (
    <span className="text-xs font-medium text-slate-400 whitespace-nowrap">
      Waiting
    </span>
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

  const runtimeRes = isRuntimeResponse(result) ? result : null;
  const runtimeStage = result?.stages.runtime;

  return (
    <div className="shrink-0 bg-white border-b border-slate-200">
      {/* Overall Result Header */}
      <div className="px-5 py-3 border-b border-slate-100 flex items-center justify-between gap-4">
        <div className="flex items-center gap-2.5 min-w-0">
          {isValidating ? (
            <span className="text-sm font-semibold text-slate-700">
              Executing SEEK pipeline...
            </span>
          ) : !result ? (
            <span className="text-sm font-semibold text-slate-700">
              Ready to run SEEK program
            </span>
          ) : !result.valid ? (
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
          ) : runtimeRes && runtimeRes.execution_status === 'completed' ? (
            runtimeRes.final_outcome === 'SETTLED' ? (
              <>
                <CheckCircle2
                  className="w-4 h-4 text-emerald-600 shrink-0"
                  aria-hidden="true"
                />
                <span className="text-sm font-semibold text-emerald-800">
                  SETTLED
                </span>
                <span aria-hidden="true" className="text-slate-300">
                  ·
                </span>
                <span className="text-xs font-mono tabular-nums text-slate-600 truncate">
                  Confidence {runtimeRes.decision_confidence.toFixed(2)} · Budget{' '}
                  {runtimeRes.budget.spent}/{runtimeRes.budget.initial} · Time{' '}
                  {runtimeRes.deadline.elapsed_seconds}s/
                  {runtimeRes.deadline.initial_seconds}s
                </span>
              </>
            ) : (
              <>
                <ArrowRightCircle
                  className="w-4 h-4 text-amber-600 shrink-0"
                  aria-hidden="true"
                />
                <span className="text-sm font-semibold text-amber-800">
                  DEFERRED
                </span>
                {runtimeRes.fallback_action && (
                  <>
                    <span aria-hidden="true" className="text-slate-300">
                      ·
                    </span>
                    <span className="text-xs font-mono font-medium text-slate-700 truncate">
                      {runtimeRes.fallback_action}
                    </span>
                  </>
                )}
              </>
            )
          ) : (
            <>
              <CheckCircle2
                className="w-4 h-4 text-emerald-600 shrink-0"
                aria-hidden="true"
              />
              <span className="text-sm font-semibold text-slate-900">
                Static validation passed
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
          )}
        </div>

        {result && (
          <div className="text-xs text-slate-500 font-mono tabular-nums whitespace-nowrap shrink-0">
            {result.duration_ms.toFixed(2)} ms
          </div>
        )}
      </div>

      {/* 4-Stage Pipeline Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-4 divide-x divide-slate-200">
        {/* Stage 1: Lexer */}
        <div className="px-4 py-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-semibold text-slate-700">1. Lexer</span>
            <StageStatusIndicator
              status={result ? result.stages.lexer.status : 'pending'}
            />
          </div>
          <p className="mt-1 text-[11px] text-slate-500 font-mono tabular-nums">
            {result
              ? `${result.stages.lexer.token_count} tokens`
              : 'Not run'}
          </p>
        </div>

        {/* Stage 2: Parser */}
        <div className="px-4 py-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-semibold text-slate-700">2. Parser</span>
            <StageStatusIndicator
              status={result ? result.stages.parser.status : 'pending'}
            />
          </div>
          <p className="mt-1 text-[11px] text-slate-500 font-mono tabular-nums">
            {result
              ? `${result.stages.parser.node_count} nodes`
              : 'Not run'}
          </p>
        </div>

        {/* Stage 3: Semantic */}
        <div className="px-4 py-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-semibold text-slate-700">3. Semantic</span>
            <StageStatusIndicator
              status={result ? result.stages.semantic.status : 'pending'}
            />
          </div>
          <p className="mt-1 text-[11px] text-slate-500 font-mono tabular-nums">
            {result
              ? `${result.stages.semantic.error_count} err · ${result.stages.semantic.warning_count} warn`
              : 'Not run'}
          </p>
        </div>

        {/* Stage 4: Runtime */}
        <div className="px-4 py-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-semibold text-slate-700">4. Runtime</span>
            <StageStatusIndicator
              status={runtimeStage ? runtimeStage.status : 'pending'}
              passedLabel="Settled"
            />
          </div>
          <p className="mt-1 text-[11px] text-slate-500 font-mono tabular-nums">
            {runtimeRes && runtimeRes.execution_status === 'completed'
              ? `${runtimeRes.executed_sources.length} source${runtimeRes.executed_sources.length === 1 ? '' : 's'} ran`
              : runtimeStage
              ? 'Not executed'
              : 'Validate only'}
          </p>
        </div>
      </div>
    </div>
  );
}
