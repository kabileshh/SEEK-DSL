import type { SymbolTable } from '../types/seek';

interface SymbolTableViewProps {
  symbols: SymbolTable | null;
}

export function SymbolTableView({ symbols }: SymbolTableViewProps) {
  if (!symbols || !symbols.decision_name) {
    return (
      <div className="p-8 text-center">
        <p className="text-sm font-medium text-slate-700">No symbol table available</p>
        <p className="text-xs text-slate-500 mt-1">
          The symbol table is populated once the parser succeeds and semantic analysis runs.
        </p>
      </div>
    );
  }

  const knowEntries = Object.entries(symbols.know);
  const sourceEntries = Object.entries(symbols.sources);

  return (
    <div className="overflow-auto h-full p-5 space-y-6">
      {/* Decision Summary */}
      <div>
        <h3 className="text-xs font-semibold text-slate-500">Decision Declaration</h3>
        <div className="mt-2 grid grid-cols-2 gap-x-6 gap-y-2 text-sm border-t border-slate-200 pt-3">
          <div>
            <span className="text-xs text-slate-500 block">Identifier</span>
            <span className="font-mono font-semibold text-slate-900">
              {symbols.decision_name}
            </span>
          </div>
          <div>
            <span className="text-xs text-slate-500 block">Fallback (Otherwise)</span>
            <span className="font-mono text-slate-900">
              {symbols.otherwise ?? '—'}
            </span>
          </div>
          <div className="col-span-2">
            <span className="text-xs text-slate-500 block">Goal</span>
            <span className="text-slate-800">{symbols.goal ?? '—'}</span>
          </div>
          <div>
            <span className="text-xs text-slate-500 block">Budget</span>
            <span className="font-mono tabular-nums text-slate-900">
              {symbols.budget !== null ? symbols.budget : '—'}
            </span>
          </div>
          <div>
            <span className="text-xs text-slate-500 block">Deadline</span>
            <span className="font-mono tabular-nums text-slate-900">
              {symbols.deadline
                ? `${symbols.deadline.duration} ${symbols.deadline.unit}`
                : '—'}
            </span>
          </div>
        </div>
      </div>

      {/* Known Facts */}
      <div>
        <h3 className="text-xs font-semibold text-slate-500">
          Known Facts ({knowEntries.length})
        </h3>
        {knowEntries.length === 0 ? (
          <p className="text-xs text-slate-400 mt-2">No KNOW declarations.</p>
        ) : (
          <table className="w-full mt-2 text-left border-collapse border-t border-slate-200">
            <thead>
              <tr className="text-xs text-slate-500 border-b border-slate-200">
                <th className="py-1.5 pr-4 font-medium">Identifier</th>
                <th className="py-1.5 pr-4 font-medium">Type</th>
                <th className="py-1.5 font-medium">Value</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 font-mono text-xs">
              {knowEntries.map(([name, meta]) => (
                <tr key={name}>
                  <td className="py-2 pr-4 font-medium text-slate-900">{name}</td>
                  <td className="py-2 pr-4 text-slate-500">{meta.type}</td>
                  <td className="py-2 text-emerald-700">{JSON.stringify(meta.value)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Needed Information */}
      <div>
        <h3 className="text-xs font-semibold text-slate-500">
          Needed Information ({symbols.need.length})
        </h3>
        {symbols.need.length === 0 ? (
          <p className="text-xs text-slate-400 mt-2">No NEED declarations.</p>
        ) : (
          <div className="mt-2 border-t border-slate-200 pt-2.5 flex flex-wrap gap-x-4 gap-y-1 font-mono text-xs text-slate-900">
            {symbols.need.map((item, idx) => (
              <span key={item}>
                {item}
                {idx < symbols.need.length - 1 && (
                  <span className="text-slate-300 ml-4" aria-hidden="true">
                    ·
                  </span>
                )}
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Information Sources */}
      <div>
        <h3 className="text-xs font-semibold text-slate-500">
          Declared Sources ({sourceEntries.length})
        </h3>
        {sourceEntries.length === 0 ? (
          <p className="text-xs text-slate-400 mt-2">No SOURCE declarations.</p>
        ) : (
          <table className="w-full mt-2 text-left border-collapse border-t border-slate-200">
            <thead>
              <tr className="text-xs text-slate-500 border-b border-slate-200">
                <th className="py-1.5 pr-4 font-medium">Source</th>
                <th className="py-1.5 pr-4 font-medium">Provides</th>
                <th className="py-1.5 pr-4 font-medium text-right">Cost</th>
                <th className="py-1.5 pr-4 font-medium text-right">Duration</th>
                <th className="py-1.5 font-medium text-right">Reliability</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 font-mono text-xs tabular-nums">
              {sourceEntries.map(([name, src]) => (
                <tr key={name}>
                  <td className="py-2 pr-4 font-medium text-slate-900">{name}</td>
                  <td className="py-2 pr-4 text-slate-700">
                    {src.provides.length > 0 ? src.provides.join(', ') : '—'}
                  </td>
                  <td className="py-2 pr-4 text-right text-slate-900">
                    {src.cost !== null ? src.cost : '—'}
                  </td>
                  <td className="py-2 pr-4 text-right text-slate-900">
                    {src.duration
                      ? `${src.duration.duration} ${src.duration.unit}`
                      : '0s'}
                  </td>
                  <td className="py-2 text-right text-slate-900">
                    {src.reliability !== null ? src.reliability.toFixed(2) : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
