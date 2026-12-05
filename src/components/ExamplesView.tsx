import { ArrowRight, CheckCircle2, XCircle } from 'lucide-react';
import type { SeekExample } from '../types/seek';

interface ExamplesViewProps {
  examples: SeekExample[];
  onLoadExample: (example: SeekExample) => void;
}

export function ExamplesView({ examples, onLoadExample }: ExamplesViewProps) {
  return (
    <main className="flex-1 overflow-auto bg-slate-50">
      <div className="max-w-5xl mx-auto px-8 py-10 space-y-8">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            SEEK Test Programs
          </h1>
          <p className="text-sm text-slate-600 mt-1.5 max-w-2xl leading-relaxed">
            Curated valid and invalid SEEK programs served directly from the Python backend to exercise lexical scanning, recursive-descent parsing, and static semantic analysis.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {examples.map((ex) => {
            const isValid = ex.category === 'valid';
            return (
              <article
                key={ex.id}
                className="bg-white border border-slate-200 rounded-lg p-5 flex flex-col justify-between gap-4"
              >
                <div>
                  <div className="flex items-center justify-between gap-3">
                    <h2 className="text-base font-semibold text-slate-900">
                      {ex.name}
                    </h2>
                    <span
                      className={`inline-flex items-center gap-1.5 text-xs font-semibold ${
                        isValid ? 'text-emerald-700' : 'text-red-700'
                      }`}
                    >
                      {isValid ? (
                        <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                      ) : (
                        <XCircle className="w-3.5 h-3.5" aria-hidden="true" />
                      )}
                      <span>{isValid ? 'Valid sample' : 'Invalid sample'}</span>
                    </span>
                  </div>

                  <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">
                    {ex.description}
                  </p>

                  <pre className="mt-4 p-3.5 bg-slate-50 border border-slate-200 rounded-md font-mono text-[11px] leading-5 text-slate-700 overflow-x-auto max-h-48">
                    {ex.source}
                  </pre>
                </div>

                <div className="pt-2 border-t border-slate-100 flex justify-end">
                  <button
                    type="button"
                    onClick={() => onLoadExample(ex)}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-blue-700 hover:text-blue-900 transition-colors cursor-pointer"
                  >
                    <span>Open & Validate</span>
                    <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      </div>
    </main>
  );
}
