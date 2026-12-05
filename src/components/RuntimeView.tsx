import {
  AlertTriangle,
  ArrowRightCircle,
  CheckCircle2,
  XCircle,
} from 'lucide-react';
import type { ExecutionTraceStep, RuntimeResponse } from '../types/seek';

interface RuntimeViewProps {
  runtime: RuntimeResponse | null;
  onRunProgram: () => void;
}

function formatNum(value: number): string {
  return Number.isInteger(value) ? String(value) : value.toFixed(2);
}

function PhaseLabel({ phase }: { phase: ExecutionTraceStep['phase'] }) {
  const styles: Record<ExecutionTraceStep['phase'], string> = {
    INITIALIZE: 'text-slate-600',
    PLAN: 'text-blue-700',
    EXECUTE: 'text-indigo-700',
    REEVALUATE: 'text-slate-700',
    OUTCOME: 'text-slate-900',
  };
  return (
    <span className={`font-mono text-[11px] font-semibold ${styles[phase]}`}>
      {phase}
    </span>
  );
}

export function RuntimeView({ runtime, onRunProgram }: RuntimeViewProps) {
  if (!runtime) {
    return (
      <div className="p-8 text-center">
        <p className="text-sm font-medium text-slate-700">
          Runtime has not executed yet
        </p>
        <p className="text-xs text-slate-500 mt-1">
          Run the SEEK program to plan sources, acquire simulated facts, and inspect the decision trace.
        </p>
        <button
          type="button"
          onClick={onRunProgram}
          className="mt-4 px-4 py-2 text-xs font-semibold text-white bg-blue-700 hover:bg-blue-800 rounded-md transition-colors cursor-pointer"
        >
          Run Program
        </button>
      </div>
    );
  }

  if (runtime.execution_status !== 'completed') {
    return (
      <div className="p-8 text-center">
        <XCircle className="w-6 h-6 text-red-600 mx-auto" aria-hidden="true" />
        <p className="text-sm font-semibold text-slate-900 mt-2">
          Execution skipped due to validation errors
        </p>
        <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto">
          {runtime.outcome_reason}
        </p>
      </div>
    );
  }

  const isSettled = runtime.final_outcome === 'SETTLED';
  const initialKnowEntries = Object.entries(runtime.initial_knowledge);
  const acquiredCount =
    runtime.required_facts.length - runtime.missing_facts.length;
  const budgetPct =
    runtime.budget.initial > 0
      ? Math.min(100, Math.round((runtime.budget.spent / runtime.budget.initial) * 100))
      : 0;
  const timePct =
    runtime.deadline.initial_seconds > 0
      ? Math.min(
          100,
          Math.round(
            (runtime.deadline.elapsed_seconds / runtime.deadline.initial_seconds) * 100
          )
        )
      : 0;

  return (
    <div className="overflow-auto h-full divide-y divide-slate-200">
      {/* 1. Final Outcome Summary */}
      <div
        className={`px-5 py-4 ${
          isSettled ? 'bg-emerald-50/50' : 'bg-amber-50/50'
        }`}
      >
        <div className="flex items-start gap-3">
          {isSettled ? (
            <CheckCircle2
              className="w-5 h-5 text-emerald-700 shrink-0 mt-0.5"
              aria-hidden="true"
            />
          ) : (
            <ArrowRightCircle
              className="w-5 h-5 text-amber-700 shrink-0 mt-0.5"
              aria-hidden="true"
            />
          )}
          <div className="min-w-0 flex-1">
            <div className="flex items-baseline justify-between gap-4">
              <h2
                className={`text-sm font-bold tracking-tight ${
                  isSettled ? 'text-emerald-900' : 'text-amber-900'
                }`}
              >
                {isSettled
                  ? `SETTLED — ${runtime.decision_name}`
                  : `DEFERRED — ${runtime.fallback_action ?? 'FALLBACK'}`}
              </h2>
              {runtime.goal && (
                <span className="text-xs text-slate-600 truncate">
                  Goal: {runtime.goal}
                </span>
              )}
            </div>
            <p className="text-xs text-slate-700 mt-1 leading-relaxed">
              {runtime.outcome_reason}
            </p>
          </div>
        </div>
      </div>

      {/* 2. Key Runtime Metrics Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-4 divide-x divide-slate-200 bg-white">
        <div className="px-5 py-3.5">
          <span className="text-xs font-medium text-slate-500 block">
            Decision Confidence
          </span>
          <span className="mt-1 block font-mono text-lg font-bold tabular-nums text-slate-900">
            {runtime.decision_confidence.toFixed(2)}
          </span>
          <span className="mt-0.5 block text-[11px] text-slate-500 font-mono tabular-nums">
            {runtime.missing_facts.length > 0
              ? runtime.acquired_evidence_min_reliability !== null
                ? `Missing facts · acq min ${runtime.acquired_evidence_min_reliability.toFixed(2)}`
                : 'Missing required facts'
              : 'Min source reliability'}
          </span>
        </div>

        <div className="px-5 py-3.5">
          <span className="text-xs font-medium text-slate-500 block">
            Budget Used
          </span>
          <span className="mt-1 block font-mono text-lg font-bold tabular-nums text-slate-900">
            {formatNum(runtime.budget.spent)} / {formatNum(runtime.budget.initial)}
          </span>
          <span className="mt-0.5 block text-[11px] text-slate-500 font-mono tabular-nums">
            {formatNum(runtime.budget.remaining)} remaining ({budgetPct}%)
          </span>
        </div>

        <div className="px-5 py-3.5">
          <span className="text-xs font-medium text-slate-500 block">
            Deadline Used
          </span>
          <span className="mt-1 block font-mono text-lg font-bold tabular-nums text-slate-900">
            {formatNum(runtime.deadline.elapsed_seconds)}s /{' '}
            {formatNum(runtime.deadline.initial_seconds)}s
          </span>
          <span className="mt-0.5 block text-[11px] text-slate-500 font-mono tabular-nums">
            {formatNum(runtime.deadline.remaining_seconds)}s remaining ({timePct}%)
          </span>
        </div>

        <div className="px-5 py-3.5">
          <span className="text-xs font-medium text-slate-500 block">
            Required Facts
          </span>
          <span className="mt-1 block font-mono text-lg font-bold tabular-nums text-slate-900">
            {acquiredCount} / {runtime.required_facts.length}
          </span>
          <span className="mt-0.5 block text-[11px] text-slate-500 font-mono tabular-nums">
            {Math.round(runtime.information_coverage * 100)}% coverage
          </span>
        </div>
      </div>

      {/* 3. Knowledge & Evidence Table */}
      <div className="px-5 py-4 space-y-3">
        <div className="flex items-baseline justify-between gap-4">
          <h3 className="text-xs font-semibold text-slate-700">
            Knowledge & Evidence
          </h3>
          <span className="text-xs text-slate-500 font-mono tabular-nums">
            {initialKnowEntries.length} initial · {acquiredCount} acquired ·{' '}
            {runtime.missing_facts.length} missing
          </span>
        </div>

        <div className="border border-slate-200 rounded-md overflow-hidden">
          <table className="w-full text-left border-collapse">
            <thead className="bg-slate-50 border-b border-slate-200 text-[11px] font-semibold text-slate-600">
              <tr>
                <th className="py-2 px-3">Fact</th>
                <th className="py-2 px-3">Origin / Source</th>
                <th className="py-2 px-3">Value</th>
                <th className="py-2 px-3 text-right">Reliability</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {initialKnowEntries.map(([factName, val]) => (
                <tr key={`know-${factName}`} className="bg-white">
                  <td className="py-2 px-3 font-mono font-medium text-slate-900">
                    {factName}
                  </td>
                  <td className="py-2 px-3 text-slate-500">Initial KNOW</td>
                  <td className="py-2 px-3 font-mono text-slate-800">
                    {JSON.stringify(val)}
                  </td>
                  <td className="py-2 px-3 text-right font-mono text-slate-400">
                    —
                  </td>
                </tr>
              ))}
              {runtime.required_facts.map((factName) => {
                const ev = runtime.evidence[factName];
                return (
                  <tr
                    key={`need-${factName}`}
                    className={ev ? 'bg-white' : 'bg-amber-50/40'}
                  >
                    <td className="py-2 px-3 font-mono font-medium text-slate-900">
                      {factName}
                    </td>
                    <td className="py-2 px-3 font-mono text-slate-600">
                      {ev ? (
                        ev.source_name
                      ) : (
                        <span className="inline-flex items-center gap-1 text-amber-700 font-sans font-medium">
                          <AlertTriangle className="w-3 h-3" aria-hidden="true" />
                          Missing
                        </span>
                      )}
                    </td>
                    <td className="py-2 px-3 font-mono text-emerald-800">
                      {ev ? (
                        JSON.stringify(ev.value)
                      ) : (
                        <span className="text-slate-400 italic font-sans">
                          Not acquired
                        </span>
                      )}
                    </td>
                    <td className="py-2 px-3 text-right font-mono tabular-nums font-medium">
                      {ev ? (
                        <span className="text-slate-900">
                          {ev.reliability.toFixed(2)}
                        </span>
                      ) : (
                        <span className="text-amber-700">0.00</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* 4. Executed Sources */}
      {runtime.executed_sources.length > 0 && (
        <div className="px-5 py-4 space-y-3">
          <div className="flex items-baseline justify-between gap-4">
            <h3 className="text-xs font-semibold text-slate-700">
              Executed Sources (Simulated Fixtures)
            </h3>
            <span className="text-xs text-slate-500 font-mono tabular-nums">
              {runtime.executed_sources.length} executed
            </span>
          </div>

          <div className="border border-slate-200 rounded-md overflow-hidden">
            <table className="w-full text-left border-collapse">
              <thead className="bg-slate-50 border-b border-slate-200 text-[11px] font-semibold text-slate-600">
                <tr>
                  <th className="py-2 px-3">Source</th>
                  <th className="py-2 px-3">Status</th>
                  <th className="py-2 px-3">Provides</th>
                  <th className="py-2 px-3 text-right">Cost</th>
                  <th className="py-2 px-3 text-right">Duration</th>
                  <th className="py-2 px-3 text-right">Rel.</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs font-mono tabular-nums">
                {runtime.executed_sources.map((src, idx) => (
                  <tr key={`${src.source_name}-${idx}`}>
                    <td className="py-2 px-3 font-medium text-slate-900">
                      {src.source_name}
                    </td>
                    <td className="py-2 px-3 font-sans">
                      {src.status === 'success' ? (
                        <span className="inline-flex items-center gap-1 font-semibold text-emerald-700">
                          <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                          Success
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 font-semibold text-red-700">
                          <XCircle className="w-3.5 h-3.5" aria-hidden="true" />
                          Failed
                        </span>
                      )}
                    </td>
                    <td className="py-2 px-3 text-slate-700">
                      {src.error ? (
                        <span className="text-red-700 font-sans">{src.error}</span>
                      ) : (
                        src.provides.join(', ')
                      )}
                    </td>
                    <td className="py-2 px-3 text-right text-slate-800">
                      {formatNum(src.cost_incurred)}
                    </td>
                    <td className="py-2 px-3 text-right text-slate-800">
                      {formatNum(src.duration_seconds)}s
                    </td>
                    <td className="py-2 px-3 text-right text-slate-800">
                      {src.reliability.toFixed(2)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 5. Step-by-Step Execution Trace */}
      <div className="px-5 py-4 space-y-3">
        <div className="flex items-baseline justify-between gap-4">
          <h3 className="text-xs font-semibold text-slate-700">
            Execution Trace
          </h3>
          <span className="text-xs text-slate-500 font-mono tabular-nums">
            {runtime.execution_trace.length} steps
          </span>
        </div>

        <ol className="divide-y divide-slate-200 border border-slate-200 rounded-md bg-white">
          {runtime.execution_trace.map((entry) => (
            <li key={entry.step} className="p-4 space-y-2">
              <div className="flex items-baseline justify-between gap-4">
                <div className="flex items-baseline gap-2.5 min-w-0">
                  <span className="font-mono text-xs text-slate-400 tabular-nums shrink-0">
                    {String(entry.step).padStart(2, '0')}.
                  </span>
                  <PhaseLabel phase={entry.phase} />
                  <span className="text-xs font-semibold text-slate-900 truncate">
                    {entry.title}
                  </span>
                </div>

                {entry.remaining_budget !== undefined &&
                  entry.remaining_deadline_seconds !== undefined && (
                    <span className="font-mono text-[11px] text-slate-500 tabular-nums whitespace-nowrap shrink-0">
                      Budget {formatNum(entry.remaining_budget)} · Time{' '}
                      {formatNum(entry.remaining_deadline_seconds)}s
                    </span>
                  )}
              </div>

              <p className="text-xs text-slate-600 leading-relaxed pl-7">
                {entry.detail}
              </p>

              {/* Planning Decision Breakdown: Why each source was selected or rejected */}
              {entry.phase === 'PLAN' &&
                entry.considered_sources &&
                entry.considered_sources.length > 0 && (
                  <div className="pl-7 pt-1">
                    <div className="border border-slate-200 rounded overflow-hidden">
                      <table className="w-full text-left border-collapse">
                        <thead className="bg-slate-50 border-b border-slate-200 text-[11px] font-medium text-slate-500">
                          <tr>
                            <th className="py-1.5 px-2.5">Source</th>
                            <th className="py-1.5 px-2.5">Decision</th>
                            <th className="py-1.5 px-2.5">Reason</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100 text-[11px]">
                          {entry.considered_sources.map((cand) => (
                            <tr key={cand.source_name}>
                              <td className="py-1.5 px-2.5 font-mono font-medium text-slate-900 whitespace-nowrap align-top">
                                {cand.source_name}
                              </td>
                              <td className="py-1.5 px-2.5 whitespace-nowrap align-top">
                                <span
                                  className={
                                    cand.status === 'selected'
                                      ? 'font-semibold text-emerald-700'
                                      : 'font-medium text-slate-500'
                                  }
                                >
                                  {cand.status === 'selected' ? 'Selected' : 'Rejected'}
                                </span>
                              </td>
                              <td className="py-1.5 px-2.5 text-slate-600 leading-snug">
                                {cand.reason}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}

              {/* Reevaluation condition trace */}
              {entry.phase === 'REEVALUATE' && entry.settle_condition_evaluation && (
                <div className="pl-7 pt-0.5 font-mono text-[11px] text-slate-700">
                  Condition check: {entry.settle_condition_evaluation}
                </div>
              )}
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
