"use client";

import React, { useMemo } from "react";

const KEYWORDS = new Set([
  "def", "return", "if", "elif", "else", "for", "while", "in", "not", "and", "or",
  "assert", "try", "except", "finally", "raise", "with", "as", "import", "from",
  "pass", "break", "continue", "class", "lambda", "True", "False", "None", "async", "await",
]);

function highlightLine(line: string): React.ReactNode[] {
  const tokens: React.ReactNode[] = [];
  let i = 0;
  let key = 0;

  while (i < line.length) {
    // Comment
    if (line[i] === "#") {
      tokens.push(
        <span key={key++} className="text-slate-500 italic">
          {line.slice(i)}
        </span>
      );
      break;
    }

    // String literals
    if (line[i] === '"' || line[i] === "'") {
      const quote = line[i];
      let j = i + 1;
      while (j < line.length) {
        if (line[j] === "\\" && j + 1 < line.length) {
          j += 2;
          continue;
        }
        if (line[j] === quote) {
          j++;
          break;
        }
        j++;
      }
      tokens.push(
        <span key={key++} className="text-emerald-400">
          {line.slice(i, j)}
        </span>
      );
      i = j;
      continue;
    }

    // Word / identifier
    if (/[a-zA-Z_]/.test(line[i])) {
      let j = i + 1;
      while (j < line.length && /[a-zA-Z0-9_]/.test(line[j])) j++;
      const word = line.slice(i, j);
      if (KEYWORDS.has(word)) {
        tokens.push(
          <span key={key++} className="text-violet-400 font-semibold">
            {word}
          </span>
        );
      } else if (word === "page" || word === "base_url") {
        tokens.push(
          <span key={key++} className="text-sky-400">
            {word}
          </span>
        );
      } else {
        tokens.push(<span key={key++}>{word}</span>);
      }
      i = j;
      continue;
    }

    // Numbers
    if (/[0-9]/.test(line[i])) {
      let j = i + 1;
      while (j < line.length && /[0-9.]/.test(line[j])) j++;
      tokens.push(
        <span key={key++} className="text-amber-400">
          {line.slice(i, j)}
        </span>
      );
      i = j;
      continue;
    }

    tokens.push(<span key={key++}>{line[i]}</span>);
    i++;
  }

  return tokens.length ? tokens : [<span key={0}> </span>];
}

interface PythonEditorProps {
  value: string;
  onChange?: (val: string) => void;
  readOnly?: boolean;
  heightClass?: string;
}

export function PythonEditor({
  value,
  onChange,
  readOnly = false,
  heightClass = "h-72",
}: PythonEditorProps) {
  const lines = useMemo(() => value.split("\n"), [value]);

  return (
    <div className={`relative flex w-full overflow-hidden rounded-md border bg-slate-950 font-mono text-xs text-slate-100 ${heightClass}`}>
      {/* Line numbers */}
      <div className="select-none border-r border-slate-800 bg-slate-900/70 px-3 py-3 text-right text-slate-500 leading-5">
        {lines.map((_, idx) => (
          <div key={idx}>{idx + 1}</div>
        ))}
      </div>

      {/* Scrollable highlighted layer + transparent editable textarea */}
      <div className="relative flex-1 overflow-auto">
        <pre
          aria-hidden="true"
          className="pointer-events-none m-0 min-h-full p-3 leading-5 whitespace-pre"
        >
          {lines.map((line, idx) => (
            <div key={idx}>{highlightLine(line)}</div>
          ))}
        </pre>
        {!readOnly && (
          <textarea
            value={value}
            onChange={(e) => onChange?.(e.target.value)}
            spellCheck={false}
            autoCapitalize="off"
            autoComplete="off"
            autoCorrect="off"
            className="absolute inset-0 h-full w-full resize-none bg-transparent p-3 leading-5 text-transparent caret-sky-400 focus:outline-none selection:bg-sky-500/30"
          />
        )}
      </div>
    </div>
  );
}
