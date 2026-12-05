import { useMemo, useState } from 'react';
import { Search } from 'lucide-react';
import type { SeekToken } from '../types/seek';

interface TokenTableProps {
  tokens: SeekToken[];
  onJumpToLocation: (line: number, column: number) => void;
}

export function TokenTable({ tokens, onJumpToLocation }: TokenTableProps) {
  const [query, setQuery] = useState('');
  const [hideWhitespace, setHideWhitespace] = useState(false);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return tokens.filter((t) => {
      if (hideWhitespace && (t.type === 'NEWLINE' || t.type === 'INDENT' || t.type === 'DEDENT')) {
        return false;
      }
      if (!q) return true;
      return (
        t.type.toLowerCase().includes(q) ||
        t.lexeme.toLowerCase().includes(q) ||
        String(t.literal ?? '').toLowerCase().includes(q)
      );
    });
  }, [tokens, query, hideWhitespace]);

  if (tokens.length === 0) {
    return (
      <div className="p-8 text-center">
        <p className="text-sm font-medium text-slate-700">No tokens generated</p>
        <p className="text-xs text-slate-500 mt-1">
          Run validation to inspect the lexical token stream.
        </p>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full min-h-0">
      <div className="px-5 py-2.5 border-b border-slate-100 bg-slate-50/50 flex items-center justify-between gap-4 shrink-0">
        <div className="relative flex-1 max-w-xs">
          <Search
            className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2"
            aria-hidden="true"
          />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter tokens..."
            aria-label="Filter tokens"
            className="w-full pl-8 pr-3 py-1 text-xs bg-white border border-slate-200 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600"
          />
        </div>

        <label className="inline-flex items-center gap-2 text-xs text-slate-600 cursor-pointer select-none whitespace-nowrap">
          <input
            type="checkbox"
            checked={hideWhitespace}
            onChange={(e) => setHideWhitespace(e.target.checked)}
            className="rounded border-slate-300 text-blue-700 focus:ring-blue-600"
          />
          <span>Hide NEWLINE / INDENT</span>
        </label>
      </div>

      <div className="flex-1 min-h-0 overflow-auto">
        <table className="w-full text-left border-collapse">
          <thead className="sticky top-0 bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600">
            <tr>
              <th className="py-2 px-4 w-12">#</th>
              <th className="py-2 px-4">Type</th>
              <th className="py-2 px-4">Lexeme</th>
              <th className="py-2 px-4">Literal</th>
              <th className="py-2 px-4 text-right">Line:Col</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 font-mono text-xs tabular-nums">
            {filtered.map((tok, i) => (
              <tr
                key={`${tok.line}-${tok.column}-${tok.type}-${i}`}
                onClick={() => onJumpToLocation(tok.line, tok.column)}
                className="hover:bg-slate-50 cursor-pointer transition-colors"
              >
                <td className="py-2 px-4 text-slate-400">{i + 1}</td>
                <td className="py-2 px-4 font-semibold text-blue-700">
                  {tok.type}
                </td>
                <td className="py-2 px-4 text-slate-900">
                  {tok.lexeme === '' ? '—' : tok.lexeme}
                </td>
                <td className="py-2 px-4 text-slate-600">
                  {tok.literal === null ? '—' : JSON.stringify(tok.literal)}
                </td>
                <td className="py-2 px-4 text-right text-slate-500">
                  {tok.line}:{tok.column}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
