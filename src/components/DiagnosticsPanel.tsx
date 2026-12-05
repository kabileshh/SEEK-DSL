import { AlertTriangle, CheckCircle2, XCircle } from 'lucide-react';
import type { SeekDiagnostic } from '../types/seek';

interface DiagnosticsPanelProps {
  diagnostics: SeekDiagnostic[];
  hasRun: boolean;
  onJumpToLocation: (line: number, column: number) => void;
}

const STAGE_LABEL: Record<SeekDiagnostic['stage'], string> = {
  lexer: 'Lexer',
  parser: 'Parser',
  semantic: 'Semantic',
};

export function DiagnosticsPanel({
  diagnostics,
  hasRun,
  onJumpToLocation,
}: DiagnosticsPanelProps) {
  if (!hasRun) {
    return (
      <div className="p-8 text-center">
        <p className="text-sm font-medium text-slate-700">No diagnostics yet</p>
        <p className="text-xs text-slate-500 mt-1">
          Click Run Validation to check lexical, syntactic, and semantic rules.
        </p>
      </div>
    );
  }

  if (diagnostics.length === 0) {
    return (
      <div className="p-8 text-center">
        <CheckCircle2
          className="w-7 h-7 text-emerald-600 mx-auto"
          aria-hidden="true"
        />
        <p className="text-sm font-semibold text-slate-900 mt-2.5">
          No errors or warnings
        </p>
        <p className="text-xs text-slate-500 mt-1">
          All lexer, parser, and static semantic validation checks passed cleanly.
        </p>
      </div>
    );
  }

  return (
    <div className="divide-y divide-slate-200 overflow-auto h-full">
      {diagnostics.map((diag, index) => {
        const isError = diag.severity === 'error';
        return (
          <button
            key={`${diag.code}-${diag.line}-${diag.column}-${index}`}
            type="button"
            onClick={() => onJumpToLocation(diag.line, diag.column)}
            className="w-full text-left px-5 py-3.5 hover:bg-slate-50 transition-colors flex items-start gap-3 cursor-pointer focus-visible:outline-none focus-visible:bg-blue-50/50"
          >
            {isError ? (
              <XCircle
                className="w-4 h-4 text-red-600 shrink-0 mt-0.5"
                aria-hidden="true"
              />
            ) : (
              <AlertTriangle
                className="w-4 h-4 text-amber-600 shrink-0 mt-0.5"
                aria-hidden="true"
              />
            )}

            <div className="min-w-0 flex-1">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-xs text-slate-500">
                  <span
                    className={`font-semibold ${
                      isError ? 'text-red-700' : 'text-amber-700'
                    }`}
                  >
                    {isError ? 'Error' : 'Warning'}
                  </span>
                  <span aria-hidden="true">·</span>
                  <span>{STAGE_LABEL[diag.stage]}</span>
                  <span aria-hidden="true">·</span>
                  <span className="font-mono text-slate-600">{diag.code}</span>
                </div>

                <span className="font-mono text-xs font-medium text-blue-700 tabular-nums whitespace-nowrap shrink-0">
                  Line {diag.line}, Col {diag.column}
                </span>
              </div>

              <p className="text-sm text-slate-900 mt-1 leading-snug">
                {diag.message}
              </p>

              {diag.hint && (
                <p className="text-xs text-slate-500 mt-1 leading-relaxed">
                  Hint: {diag.hint}
                </p>
              )}
            </div>
          </button>
        );
      })}
    </div>
  );
}
