import React, { useEffect, useMemo, useRef, useState } from 'react';
import { RotateCcw } from 'lucide-react';
import type { SeekDiagnostic, SeekExample } from '../types/seek';

interface CodeEditorProps {
  source: string;
  onChange: (value: string) => void;
  onValidate: () => void;
  onValidateOnly?: () => void;
  onReset: () => void;
  examples: SeekExample[];
  selectedExampleId: string;
  onSelectExample: (exampleId: string) => void;
  diagnostics: SeekDiagnostic[];
  jumpTarget: { line: number; column: number; nonce: number } | null;
}

const SEEK_KEYWORDS = new Set([
  'DECISION',
  'GOAL',
  'KNOW',
  'NEED',
  'SOURCE',
  'PROVIDES',
  'COST',
  'RELIABILITY',
  'DURATION',
  'BUDGET',
  'DEADLINE',
  'SETTLE',
  'WHEN',
  'OTHERWISE',
  'AND',
  'OR',
]);

const BUILTIN_IDENTIFIERS = new Set([
  'DECISION_CONFIDENCE',
  'TOTAL_COST',
  'ELAPSED_TIME',
  'INFORMATION_COVERAGE',
  'DEFER_TO_HUMAN',
  'ESCALATE',
  'ABORT',
  'RETRY',
  'USE_DEFAULT',
  'REQUEST_MORE_BUDGET',
]);

interface Segment {
  text: string;
  className: string;
}

/**
 * Safe lexical highlighter that splits a line into React text spans without
 * ever emitting raw HTML.
 */
function highlightLine(line: string): Segment[] {
  if (line.length === 0) {
    return [{ text: ' ', className: '' }];
  }

  const segments: Segment[] = [];
  let i = 0;

  while (i < line.length) {
    const ch = line[i];

    // Comment to end of line
    if (ch === '#') {
      segments.push({
        text: line.slice(i),
        className: 'text-slate-400 italic',
      });
      break;
    }

    // String literal
    if (ch === '"') {
      let end = i + 1;
      while (end < line.length) {
        if (line[end] === '\\' && end + 1 < line.length) {
          end += 2;
          continue;
        }
        if (line[end] === '"') {
          end += 1;
          break;
        }
        end += 1;
      }
      segments.push({
        text: line.slice(i, end),
        className: 'text-emerald-700',
      });
      i = end;
      continue;
    }

    // Numbers (including negative numbers preceded by whitespace or operator)
    if (
      /[0-9]/.test(ch) ||
      (ch === '-' && i + 1 < line.length && /[0-9]/.test(line[i + 1]))
    ) {
      let end = i + 1;
      while (end < line.length && /[0-9.]/.test(line[end])) {
        end += 1;
      }
      segments.push({
        text: line.slice(i, end),
        className: 'text-amber-700 font-medium',
      });
      i = end;
      continue;
    }

    // Operators & colon
    if (':=<>!'.includes(ch)) {
      let end = i + 1;
      if (end < line.length && line[end] === '=' && '=<>!'.includes(ch)) {
        end += 1;
      }
      segments.push({
        text: line.slice(i, end),
        className: 'text-slate-500 font-medium',
      });
      i = end;
      continue;
    }

    // Words (keywords, built-ins, identifiers)
    if (/[A-Za-z_]/.test(ch)) {
      let end = i + 1;
      while (end < line.length && /[A-Za-z0-9_]/.test(line[end])) {
        end += 1;
      }
      const word = line.slice(i, end);
      let className = 'text-slate-800';
      if (SEEK_KEYWORDS.has(word)) {
        className = 'text-blue-700 font-semibold';
      } else if (BUILTIN_IDENTIFIERS.has(word)) {
        className = 'text-indigo-700 font-medium';
      } else if (word === 'true' || word === 'false' || word === 'TRUE' || word === 'FALSE') {
        className = 'text-amber-700 font-medium';
      }
      segments.push({ text: word, className });
      i = end;
      continue;
    }

    // Whitespace or other characters
    let end = i + 1;
    while (
      end < line.length &&
      !/[#"'0-9:=<>!A-Za-z_-]/.test(line[end])
    ) {
      end += 1;
    }
    segments.push({ text: line.slice(i, end), className: 'text-slate-700' });
    i = end;
  }

  return segments;
}

export function CodeEditor({
  source,
  onChange,
  onValidate,
  onValidateOnly,
  onReset,
  examples,
  selectedExampleId,
  onSelectExample,
  diagnostics,
  jumpTarget,
}: CodeEditorProps) {
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const highlightRef = useRef<HTMLDivElement | null>(null);
  const gutterRef = useRef<HTMLDivElement | null>(null);
  const [cursorPos, setCursorPos] = useState({ line: 1, column: 1 });

  const lines = useMemo(() => source.split('\n'), [source]);

  const lineSeverity = useMemo(() => {
    const map = new Map<number, 'error' | 'warning'>();
    for (const d of diagnostics) {
      const existing = map.get(d.line);
      if (d.severity === 'error' || !existing) {
        map.set(d.line, d.severity);
      }
    }
    return map;
  }, [diagnostics]);

  const updateCursorCoords = (el: HTMLTextAreaElement) => {
    const pos = el.selectionStart ?? 0;
    const before = el.value.slice(0, pos);
    const parts = before.split('\n');
    setCursorPos({
      line: parts.length,
      column: parts[parts.length - 1].length + 1,
    });
  };

  useEffect(() => {
    if (!jumpTarget || !textareaRef.current) return;
    const ta = textareaRef.current;
    const split = source.split('\n');
    const targetLineIdx = Math.max(0, Math.min(jumpTarget.line - 1, split.length - 1));
    let offset = 0;
    for (let i = 0; i < targetLineIdx; i += 1) {
      offset += split[i].length + 1;
    }
    const colOffset = Math.max(0, Math.min(jumpTarget.column - 1, split[targetLineIdx].length));
    const caret = offset + colOffset;

    ta.focus();
    ta.setSelectionRange(caret, caret);
    setCursorPos({ line: targetLineIdx + 1, column: colOffset + 1 });

    // Scroll target line comfortably into view
    const lineHeightPx = 22;
    const desiredScrollTop = Math.max(0, targetLineIdx * lineHeightPx - ta.clientHeight / 3);
    ta.scrollTop = desiredScrollTop;
    if (highlightRef.current) highlightRef.current.scrollTop = desiredScrollTop;
    if (gutterRef.current) gutterRef.current.scrollTop = desiredScrollTop;
  }, [jumpTarget, source]);

  const handleScroll = (e: React.UIEvent<HTMLTextAreaElement>) => {
    const { scrollTop, scrollLeft } = e.currentTarget;
    if (highlightRef.current) {
      highlightRef.current.scrollTop = scrollTop;
      highlightRef.current.scrollLeft = scrollLeft;
    }
    if (gutterRef.current) {
      gutterRef.current.scrollTop = scrollTop;
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
      e.preventDefault();
      onValidate();
      return;
    }

    if (e.key === 'Tab') {
      e.preventDefault();
      const ta = e.currentTarget;
      const start = ta.selectionStart;
      const end = ta.selectionEnd;
      const spaces = '    ';
      const next = source.slice(0, start) + spaces + source.slice(end);
      onChange(next);
      requestAnimationFrame(() => {
        if (textareaRef.current) {
          textareaRef.current.setSelectionRange(start + spaces.length, start + spaces.length);
          updateCursorCoords(textareaRef.current);
        }
      });
    }
  };

  return (
    <section
      aria-label="SEEK source code editor"
      className="flex flex-col h-full min-h-[420px] bg-white border-r border-slate-200"
    >
      {/* Editor Toolbar */}
      <div className="h-11 shrink-0 px-4 border-b border-slate-200 flex items-center justify-between gap-4 bg-slate-50/70">
        <div className="flex items-center gap-3 min-w-0">
          <label
            htmlFor="seek-example-select"
            className="text-xs font-medium text-slate-500 whitespace-nowrap"
          >
            Program
          </label>
          <select
            id="seek-example-select"
            value={selectedExampleId}
            onChange={(e) => onSelectExample(e.target.value)}
            className="text-xs font-medium text-slate-800 bg-white border border-slate-200 rounded-md px-2.5 py-1.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 max-w-[240px] truncate"
          >
            {examples.map((ex) => (
              <option key={ex.id} value={ex.id}>
                {ex.name} ({ex.category})
              </option>
            ))}
            {selectedExampleId === 'custom' && (
              <option value="custom">Custom Buffer</option>
            )}
          </select>
        </div>

        <div className="flex items-center gap-3 shrink-0">
          <span className="text-xs font-mono tabular-nums text-slate-500 whitespace-nowrap">
            Ln {cursorPos.line}, Col {cursorPos.column}
          </span>
          {onValidateOnly && (
            <>
              <span aria-hidden="true" className="text-slate-300">
                ·
              </span>
              <button
                type="button"
                onClick={onValidateOnly}
                className="text-xs font-medium text-slate-600 hover:text-slate-900 transition-colors cursor-pointer whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 rounded px-1.5 py-1"
                title="Run Stage 1 static analysis only (without executing sources)"
              >
                Validate only
              </button>
            </>
          )}
          <span aria-hidden="true" className="text-slate-300">
            ·
          </span>
          <button
            type="button"
            onClick={onReset}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-600 hover:text-slate-900 transition-colors cursor-pointer whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 rounded px-1.5 py-1"
            title="Restore canonical EmergencyResponse example"
          >
            <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Reset</span>
          </button>
        </div>
      </div>

      {/* Editor Surface */}
      <div className="relative flex-1 min-h-0 flex overflow-hidden bg-white">
        {/* Line Numbers Gutter */}
        <div
          ref={gutterRef}
          aria-hidden="true"
          className="w-12 shrink-0 select-none overflow-hidden bg-slate-50/60 border-r border-slate-200 py-4 text-right font-mono text-[13px] leading-[22px] tabular-nums"
        >
          {lines.map((_, idx) => {
            const lineNum = idx + 1;
            const sev = lineSeverity.get(lineNum);
            const isCurrent = cursorPos.line === lineNum;
            return (
              <div
                key={lineNum}
                className={`px-2.5 ${
                  sev === 'error'
                    ? 'bg-red-50 text-red-700 font-semibold'
                    : sev === 'warning'
                    ? 'bg-amber-50 text-amber-700 font-semibold'
                    : isCurrent
                    ? 'text-slate-900 font-medium'
                    : 'text-slate-400'
                }`}
              >
                {lineNum}
              </div>
            );
          })}
        </div>

        {/* Highlighted Backdrop + Editable Textarea */}
        <div className="relative flex-1 min-w-0 overflow-hidden">
          <div
            ref={highlightRef}
            aria-hidden="true"
            className="absolute inset-0 overflow-hidden pointer-events-none py-4 px-4 font-mono text-[13px] leading-[22px] whitespace-pre"
          >
            {lines.map((line, idx) => {
              const lineNum = idx + 1;
              const sev = lineSeverity.get(lineNum);
              return (
                <div
                  key={lineNum}
                  className={
                    sev === 'error'
                      ? 'bg-red-50/75 -mx-4 px-4'
                      : sev === 'warning'
                      ? 'bg-amber-50/75 -mx-4 px-4'
                      : undefined
                  }
                >
                  {highlightLine(line).map((seg, sIdx) => (
                    <span key={sIdx} className={seg.className}>
                      {seg.text}
                    </span>
                  ))}
                </div>
              );
            })}
          </div>

          <textarea
            ref={textareaRef}
            value={source}
            onChange={(e) => {
              onChange(e.target.value);
              updateCursorCoords(e.target);
            }}
            onScroll={handleScroll}
            onKeyDown={handleKeyDown}
            onClick={(e) => updateCursorCoords(e.currentTarget)}
            onKeyUp={(e) => updateCursorCoords(e.currentTarget)}
            spellCheck={false}
            autoCapitalize="off"
            autoComplete="off"
            autoCorrect="off"
            aria-label="SEEK source code"
            className="code-font absolute inset-0 w-full h-full resize-none bg-transparent text-transparent caret-slate-900 py-4 px-4 text-[13px] leading-[22px] whitespace-pre overflow-auto focus:outline-none selection:bg-blue-200/50"
          />
        </div>
      </div>

      {/* Subtle bottom shortcut hint (real user action, no telemetry) */}
      <div className="h-9 shrink-0 px-4 border-t border-slate-200 bg-slate-50/50 flex items-center justify-between text-xs text-slate-500">
        <span className="font-mono tabular-nums">
          {lines.length} lines · {source.length} chars
        </span>
        <span>Press Ctrl+Enter (or Cmd+Enter) to run</span>
      </div>
    </section>
  );
}
