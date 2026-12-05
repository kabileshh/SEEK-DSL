import { useCallback, useEffect, useState } from 'react';
import { AstViewer } from './components/AstViewer';
import { CodeEditor } from './components/CodeEditor';
import { DiagnosticsPanel } from './components/DiagnosticsPanel';
import { ExamplesView } from './components/ExamplesView';
import { GrammarView } from './components/GrammarView';
import { PipelineSummary } from './components/PipelineSummary';
import { SymbolTableView } from './components/SymbolTableView';
import { TokenTable } from './components/TokenTable';
import { TopBar } from './components/TopBar';
import type {
  ActiveView,
  InspectorTab,
  SeekExample,
  ValidationResponse,
} from './types/seek';

const DEFAULT_EMERGENCY_SOURCE = `DECISION EmergencyResponse

GOAL:
    Select the safest response team

KNOW:
    IncidentType = "Accident"

NEED:
    IncidentLocation
    Severity
    RoadAccessibility

SOURCE CameraScan:
    PROVIDES IncidentLocation
    COST 5
    RELIABILITY 0.95

SOURCE TrafficAPI:
    PROVIDES RoadAccessibility
    COST 2
    RELIABILITY 0.90

SOURCE Operator:
    PROVIDES Severity
    COST 8
    RELIABILITY 0.99

BUDGET:
    12

DEADLINE:
    30 seconds

SETTLE WHEN:
    DECISION_CONFIDENCE >= 0.90

OTHERWISE:
    DEFER_TO_HUMAN
`;

const FALLBACK_EXAMPLES: SeekExample[] = [
  {
    id: 'emergency_response',
    name: 'Emergency Response',
    category: 'valid',
    description:
      'Canonical SEEK program selecting the safest response team under budget and deadline constraints.',
    source: DEFAULT_EMERGENCY_SOURCE,
  },
];

export default function App() {
  const [activeView, setActiveView] = useState<ActiveView>('workspace');
  const [inspectorTab, setInspectorTab] = useState<InspectorTab>('ast');
  const [examples, setExamples] = useState<SeekExample[]>(FALLBACK_EXAMPLES);
  const [selectedExampleId, setSelectedExampleId] = useState<string>('emergency_response');
  const [source, setSource] = useState<string>(DEFAULT_EMERGENCY_SOURCE);
  const [result, setResult] = useState<ValidationResponse | null>(null);
  const [isValidating, setIsValidating] = useState<boolean>(false);
  const [networkError, setNetworkError] = useState<string | null>(null);
  const [jumpTarget, setJumpTarget] = useState<{
    line: number;
    column: number;
    nonce: number;
  } | null>(null);

  const runValidation = useCallback(async (sourceToValidate: string) => {
    setIsValidating(true);
    setNetworkError(null);
    try {
      const response = await fetch('/api/validate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source: sourceToValidate }),
      });

      if (!response.ok) {
        const errBody = await response.json().catch(() => ({}));
        throw new Error(
          errBody.error || errBody.detail || `Server responded with status ${response.status}`
        );
      }

      const data: ValidationResponse = await response.json();
      setResult(data);

      // Automatically surface diagnostics tab when errors exist, or AST when valid
      if (!data.valid) {
        setInspectorTab('diagnostics');
      } else if (data.ast) {
        setInspectorTab((prev) => (prev === 'diagnostics' ? 'ast' : prev));
      }
    } catch (err) {
      setNetworkError(
        err instanceof Error
          ? err.message
          : 'Unable to reach the SEEK validation backend.'
      );
    } finally {
      setIsValidating(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;

    const loadInitial = async () => {
      try {
        const res = await fetch('/api/examples');
        if (res.ok) {
          const data = await res.json();
          if (!cancelled && Array.isArray(data.examples) && data.examples.length > 0) {
            setExamples(data.examples);
            const canonical =
              data.examples.find((e: SeekExample) => e.id === 'emergency_response') ??
              data.examples[0];
            setSelectedExampleId(canonical.id);
            setSource(canonical.source);
            await runValidation(canonical.source);
            return;
          }
        }
      } catch {
        // Fall through to validating the preloaded canonical source
      }

      if (!cancelled) {
        await runValidation(DEFAULT_EMERGENCY_SOURCE);
      }
    };

    loadInitial();
    return () => {
      cancelled = true;
    };
  }, [runValidation]);

  const handleSelectExample = (exampleId: string) => {
    const found = examples.find((e) => e.id === exampleId);
    if (!found) return;
    setSelectedExampleId(found.id);
    setSource(found.source);
    runValidation(found.source);
  };

  const handleLoadFromExamplesPage = (example: SeekExample) => {
    setSelectedExampleId(example.id);
    setSource(example.source);
    setActiveView('workspace');
    runValidation(example.source);
  };

  const handleSourceChange = (next: string) => {
    setSource(next);
    const matching = examples.find((e) => e.source === next);
    setSelectedExampleId(matching ? matching.id : 'custom');
  };

  const handleReset = () => {
    const canonical = examples.find((e) => e.id === 'emergency_response');
    const resetSource = canonical ? canonical.source : DEFAULT_EMERGENCY_SOURCE;
    setSelectedExampleId('emergency_response');
    setSource(resetSource);
    runValidation(resetSource);
  };

  const handleJumpToLocation = (line: number, column: number) => {
    setActiveView('workspace');
    setJumpTarget((prev) => ({
      line,
      column,
      nonce: (prev?.nonce ?? 0) + 1,
    }));
  };

  const handleTriggerValidate = () => {
    if (activeView !== 'workspace') {
      setActiveView('workspace');
    }
    runValidation(source);
  };

  const diagCount = result?.diagnostics.length ?? 0;
  const errorCount = result?.summary.error_count ?? 0;

  return (
    <div className="h-screen flex flex-col bg-slate-50 text-slate-900 overflow-hidden">
      <TopBar
        activeView={activeView}
        onChangeView={setActiveView}
        onValidate={handleTriggerValidate}
        isValidating={isValidating}
      />

      {activeView === 'workspace' && (
        <main className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-12 overflow-hidden">
          {/* Left Column: SEEK Code Editor */}
          <div className="lg:col-span-6 min-h-0 flex flex-col">
            <CodeEditor
              source={source}
              onChange={handleSourceChange}
              onValidate={handleTriggerValidate}
              onReset={handleReset}
              examples={examples}
              selectedExampleId={selectedExampleId}
              onSelectExample={handleSelectExample}
              diagnostics={result?.diagnostics ?? []}
              jumpTarget={jumpTarget}
            />
          </div>

          {/* Right Column: Pipeline Status + Inspector Tabs */}
          <section
            aria-label="Validation results and AST inspector"
            className="lg:col-span-6 min-h-0 flex flex-col bg-white"
          >
            <PipelineSummary
              result={result}
              isValidating={isValidating}
              networkError={networkError}
            />

            {/* Inspector Tab Bar */}
            <div
              role="tablist"
              aria-label="Analysis output views"
              className="h-11 shrink-0 px-5 border-b border-slate-200 bg-slate-50/70 flex items-center gap-1"
            >
              {(
                [
                  { id: 'ast', label: 'AST' },
                  {
                    id: 'diagnostics',
                    label:
                      diagCount > 0 ? `Diagnostics (${diagCount})` : 'Diagnostics',
                    hasErrors: errorCount > 0,
                  },
                  {
                    id: 'tokens',
                    label: result
                      ? `Tokens (${result.summary.token_count})`
                      : 'Tokens',
                  },
                  { id: 'symbols', label: 'Symbols' },
                ] as const
              ).map((tab) => {
                const active = inspectorTab === tab.id;
                const isErrorTab = 'hasErrors' in tab && tab.hasErrors;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    onClick={() => setInspectorTab(tab.id)}
                    className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 ${
                      active
                        ? 'bg-white text-slate-900 shadow-xs border border-slate-200/80'
                        : isErrorTab
                        ? 'text-red-700 hover:bg-red-50'
                        : 'text-slate-600 hover:text-slate-900 hover:bg-slate-200/50'
                    }`}
                  >
                    {tab.label}
                  </button>
                );
              })}
            </div>

            {/* Active Inspector Content */}
            <div className="flex-1 min-h-0 overflow-hidden bg-white">
              {inspectorTab === 'ast' && (
                <AstViewer
                  ast={result?.ast ?? null}
                  onJumpToLocation={handleJumpToLocation}
                />
              )}
              {inspectorTab === 'diagnostics' && (
                <DiagnosticsPanel
                  diagnostics={result?.diagnostics ?? []}
                  hasRun={result !== null}
                  onJumpToLocation={handleJumpToLocation}
                />
              )}
              {inspectorTab === 'tokens' && (
                <TokenTable
                  tokens={result?.tokens ?? []}
                  onJumpToLocation={handleJumpToLocation}
                />
              )}
              {inspectorTab === 'symbols' && (
                <SymbolTableView symbols={result?.symbol_table ?? null} />
              )}
            </div>
          </section>
        </main>
      )}

      {activeView === 'grammar' && <GrammarView />}

      {activeView === 'examples' && (
        <ExamplesView
          examples={examples}
          onLoadExample={handleLoadFromExamplesPage}
        />
      )}
    </div>
  );
}
