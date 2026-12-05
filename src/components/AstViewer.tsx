import { useState } from 'react';
import { Check, ChevronDown, ChevronRight, Copy } from 'lucide-react';
import type { AstNodeRecord, SourceSpan } from '../types/seek';

interface AstViewerProps {
  ast: AstNodeRecord | null;
  onJumpToLocation: (line: number, column: number) => void;
}

interface TreeNodeProps {
  label?: string;
  value: unknown;
  depth: number;
  expandSignal: { mode: 'expand' | 'collapse' | 'default'; version: number };
  onJumpToLocation: (line: number, column: number) => void;
}

function isAstNode(value: unknown): value is AstNodeRecord {
  return (
    typeof value === 'object' &&
    value !== null &&
    !Array.isArray(value) &&
    'node_type' in value
  );
}

function formatSpan(span?: SourceSpan): string | null {
  if (!span) return null;
  return `L${span.line}:${span.column}`;
}

function AstTreeNode({
  label,
  value,
  depth,
  expandSignal,
  onJumpToLocation,
}: TreeNodeProps) {
  const [localOpen, setLocalOpen] = useState<boolean>(depth < 4);
  const [lastSignalVersion, setLastSignalVersion] = useState<number>(
    expandSignal.version
  );

  let isOpen = localOpen;
  if (expandSignal.version !== lastSignalVersion) {
    isOpen = expandSignal.mode === 'expand' ? true : expandSignal.mode === 'collapse' ? depth < 1 : depth < 4;
    setLocalOpen(isOpen);
    setLastSignalVersion(expandSignal.version);
  }

  // Primitive scalar
  if (
    value === null ||
    typeof value === 'string' ||
    typeof value === 'number' ||
    typeof value === 'boolean'
  ) {
    const rendered =
      typeof value === 'string'
        ? JSON.stringify(value)
        : value === null
        ? 'null'
        : String(value);
    const valueClass =
      typeof value === 'string'
        ? 'text-emerald-700'
        : typeof value === 'number'
        ? 'text-amber-700 font-medium'
        : typeof value === 'boolean'
        ? 'text-indigo-700 font-medium'
        : 'text-slate-400 italic';

    return (
      <div className="flex items-baseline gap-2 py-0.5 font-mono text-xs leading-5">
        {label && <span className="text-slate-500">{label}:</span>}
        <span className={valueClass}>{rendered}</span>
      </div>
    );
  }

  // Array of children
  if (Array.isArray(value)) {
    if (value.length === 0) {
      return (
        <div className="flex items-baseline gap-2 py-0.5 font-mono text-xs leading-5">
          {label && <span className="text-slate-500">{label}:</span>}
          <span className="text-slate-400">[]</span>
        </div>
      );
    }

    return (
      <div className="py-0.5">
        <button
          type="button"
          onClick={() => setLocalOpen(!isOpen)}
          className="inline-flex items-center gap-1.5 font-mono text-xs leading-5 text-slate-600 hover:text-slate-900 cursor-pointer"
        >
          {isOpen ? (
            <ChevronDown className="w-3.5 h-3.5 text-slate-400" aria-hidden="true" />
          ) : (
            <ChevronRight className="w-3.5 h-3.5 text-slate-400" aria-hidden="true" />
          )}
          {label && <span>{label}</span>}
          <span className="text-slate-400 tabular-nums">[{value.length}]</span>
        </button>

        {isOpen && (
          <div className="ml-4 pl-3 border-l border-slate-200 mt-0.5 space-y-0.5">
            {value.map((item, idx) => (
              <AstTreeNode
                key={idx}
                label={isAstNode(item) ? undefined : String(idx)}
                value={item}
                depth={depth + 1}
                expandSignal={expandSignal}
                onJumpToLocation={onJumpToLocation}
              />
            ))}
          </div>
        )}
      </div>
    );
  }

  // AST Node object
  if (isAstNode(value)) {
    const entries = Object.entries(value).filter(
      ([k]) => k !== 'node_type' && k !== 'span'
    );
    const span = value.span as SourceSpan | undefined;
    const spanText = formatSpan(span);

    // Compact inline preview for leaf Identifier / Literal nodes
    if (value.node_type === 'Identifier' && typeof value.name === 'string') {
      return (
        <div className="flex items-baseline justify-between gap-4 py-0.5 font-mono text-xs leading-5 hover:bg-slate-50 rounded px-1 -mx-1">
          <div className="flex items-baseline gap-2 min-w-0">
            {label && <span className="text-slate-500">{label}:</span>}
            <span className="text-blue-700 font-semibold">Identifier</span>
            <span className="text-slate-900 truncate">{value.name}</span>
          </div>
          {span && spanText && (
            <button
              type="button"
              onClick={() => onJumpToLocation(span.line, span.column)}
              className="text-[11px] text-slate-400 hover:text-blue-700 tabular-nums shrink-0 cursor-pointer"
              title={`Jump to line ${span.line}, column ${span.column}`}
            >
              {spanText}
            </button>
          )}
        </div>
      );
    }

    if (value.node_type === 'Literal') {
      const litVal =
        typeof value.value === 'string'
          ? JSON.stringify(value.value)
          : String(value.value);
      return (
        <div className="flex items-baseline justify-between gap-4 py-0.5 font-mono text-xs leading-5 hover:bg-slate-50 rounded px-1 -mx-1">
          <div className="flex items-baseline gap-2 min-w-0">
            {label && <span className="text-slate-500">{label}:</span>}
            <span className="text-blue-700 font-semibold">
              Literal({String(value.value_type)})
            </span>
            <span className="text-emerald-700 truncate">{litVal}</span>
          </div>
          {span && spanText && (
            <button
              type="button"
              onClick={() => onJumpToLocation(span.line, span.column)}
              className="text-[11px] text-slate-400 hover:text-blue-700 tabular-nums shrink-0 cursor-pointer"
              title={`Jump to line ${span.line}, column ${span.column}`}
            >
              {spanText}
            </button>
          )}
        </div>
      );
    }

    return (
      <div className="py-0.5">
        <div className="flex items-baseline justify-between gap-4 hover:bg-slate-50 rounded px-1 -mx-1">
          <button
            type="button"
            onClick={() => setLocalOpen(!isOpen)}
            className="inline-flex items-center gap-1.5 font-mono text-xs leading-5 cursor-pointer text-left"
          >
            {isOpen ? (
              <ChevronDown className="w-3.5 h-3.5 text-slate-400 shrink-0" aria-hidden="true" />
            ) : (
              <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" aria-hidden="true" />
            )}
            {label && <span className="text-slate-500">{label}:</span>}
            <span className="text-blue-700 font-semibold">{value.node_type}</span>
          </button>

          {span && spanText && (
            <button
              type="button"
              onClick={() => onJumpToLocation(span.line, span.column)}
              className="font-mono text-[11px] text-slate-400 hover:text-blue-700 tabular-nums shrink-0 cursor-pointer"
              title={`Jump to line ${span.line}, column ${span.column}`}
            >
              {spanText}
            </button>
          )}
        </div>

        {isOpen && entries.length > 0 && (
          <div className="ml-4 pl-3 border-l border-slate-200 mt-0.5 space-y-0.5">
            {entries.map(([k, v]) => (
              <AstTreeNode
                key={k}
                label={k}
                value={v}
                depth={depth + 1}
                expandSignal={expandSignal}
                onJumpToLocation={onJumpToLocation}
              />
            ))}
          </div>
        )}
      </div>
    );
  }

  // Fallback plain object
  if (typeof value === 'object') {
    const entries = Object.entries(value as Record<string, unknown>);
    return (
      <div className="ml-4 pl-3 border-l border-slate-200 space-y-0.5">
        {entries.map(([k, v]) => (
          <AstTreeNode
            key={k}
            label={k}
            value={v}
            depth={depth + 1}
            expandSignal={expandSignal}
            onJumpToLocation={onJumpToLocation}
          />
        ))}
      </div>
    );
  }

  return null;
}

export function AstViewer({ ast, onJumpToLocation }: AstViewerProps) {
  const [viewMode, setViewMode] = useState<'tree' | 'json'>('tree');
  const [copied, setCopied] = useState(false);
  const [expandSignal, setExpandSignal] = useState<{
    mode: 'expand' | 'collapse' | 'default';
    version: number;
  }>({ mode: 'default', version: 0 });

  if (!ast) {
    return (
      <div className="p-8 text-center">
        <p className="text-sm font-medium text-slate-700">No Abstract Syntax Tree available</p>
        <p className="text-xs text-slate-500 mt-1">
          Fix lexical or structural errors and run validation to inspect the generated AST.
        </p>
      </div>
    );
  }

  const formattedJson = JSON.stringify(ast, null, 2);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(formattedJson);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      // Clipboard API unavailable in restricted iframe
    }
  };

  return (
    <div className="flex flex-col h-full min-h-0">
      {/* AST Controls */}
      <div className="px-5 py-2.5 border-b border-slate-100 flex items-center justify-between gap-4 shrink-0 bg-slate-50/50">
        <div className="inline-flex items-center gap-1 p-0.5 bg-slate-200/70 rounded-md">
          <button
            type="button"
            onClick={() => setViewMode('tree')}
            className={`px-2.5 py-1 text-xs font-medium rounded transition-colors cursor-pointer whitespace-nowrap ${
              viewMode === 'tree'
                ? 'bg-white text-slate-900 shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Tree View
          </button>
          <button
            type="button"
            onClick={() => setViewMode('json')}
            className={`px-2.5 py-1 text-xs font-medium rounded transition-colors cursor-pointer whitespace-nowrap ${
              viewMode === 'json'
                ? 'bg-white text-slate-900 shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Formatted JSON
          </button>
        </div>

        <div className="flex items-center gap-3 text-xs">
          {viewMode === 'tree' && (
            <>
              <button
                type="button"
                onClick={() =>
                  setExpandSignal((s) => ({ mode: 'expand', version: s.version + 1 }))
                }
                className="text-slate-600 hover:text-slate-900 font-medium cursor-pointer whitespace-nowrap"
              >
                Expand all
              </button>
              <span aria-hidden="true" className="text-slate-300">
                ·
              </span>
              <button
                type="button"
                onClick={() =>
                  setExpandSignal((s) => ({ mode: 'collapse', version: s.version + 1 }))
                }
                className="text-slate-600 hover:text-slate-900 font-medium cursor-pointer whitespace-nowrap"
              >
                Collapse
              </button>
              <span aria-hidden="true" className="text-slate-300">
                ·
              </span>
            </>
          )}
          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex items-center gap-1.5 text-slate-600 hover:text-slate-900 font-medium cursor-pointer whitespace-nowrap"
          >
            {copied ? (
              <>
                <Check className="w-3.5 h-3.5 text-emerald-600" aria-hidden="true" />
                <span className="text-emerald-700">Copied</span>
              </>
            ) : (
              <>
                <Copy className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Copy JSON</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* AST Content */}
      <div className="flex-1 min-h-0 overflow-auto p-5">
        {viewMode === 'tree' ? (
          <AstTreeNode
            value={ast}
            depth={0}
            expandSignal={expandSignal}
            onJumpToLocation={onJumpToLocation}
          />
        ) : (
          <pre className="font-mono text-xs leading-5 text-slate-800 whitespace-pre">
            {formattedJson}
          </pre>
        )}
      </div>
    </div>
  );
}
