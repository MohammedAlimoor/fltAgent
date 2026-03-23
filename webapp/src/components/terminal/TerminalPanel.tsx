"use client";

import { useRef, useEffect, useState } from "react";

interface Props {
  lines: string[];
}

export default function TerminalPanel({ lines }: Props) {
  const bottomRef = useRef<HTMLDivElement>(null);
  const [expanded, setExpanded] = useState(true);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [lines]);

  return (
    <div className="flex flex-col bg-[var(--bg-secondary)] border-t border-[var(--border)]">
      {/* Header */}
      <div
        onClick={() => setExpanded(!expanded)}
        className="flex items-center h-[30px] px-3 cursor-pointer hover:bg-[var(--bg-hover)] select-none gap-2 shrink-0"
      >
        <svg
          width="14"
          height="14"
          viewBox="0 0 16 16"
          className={`shrink-0 text-[var(--text-secondary)] transition-transform duration-150 ${expanded ? "rotate-90" : ""}`}
        >
          <path fill="currentColor" d="M6 4l4 4-4 4z" />
        </svg>
        <span className="text-[11px] font-semibold uppercase text-[var(--text-secondary)] tracking-wide">
          Terminal
        </span>
        <span className="text-[11px] text-[var(--text-muted)] ml-1">
          {lines.length} lines
        </span>
      </div>

      {/* Content */}
      {expanded && (
        <div className="flex-1 overflow-auto p-2 font-mono text-[12px] max-h-[200px] bg-[var(--bg-primary)]">
          {lines.map((line, i) => (
            <div key={i} className="text-[var(--text-secondary)] whitespace-pre leading-[18px]">
              {line}
            </div>
          ))}
          <div ref={bottomRef} />
        </div>
      )}
    </div>
  );
}
