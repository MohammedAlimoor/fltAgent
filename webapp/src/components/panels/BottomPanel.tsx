"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { Task } from "@/lib/types";

type BottomTab = "terminal" | "plan";

interface Props {
  buildOutput: string[];
  tasks: Task[];
}

export default function BottomPanel({ buildOutput, tasks }: Props) {
  const [activeTab, setActiveTab] = useState<BottomTab>(
    tasks.length > 0 ? "plan" : "terminal"
  );
  const [expanded, setExpanded] = useState(true);
  const [height, setHeight] = useState(200);
  const bottomRef = useRef<HTMLDivElement>(null);
  const isResizingRef = useRef(false);

  const hasBuild = buildOutput.length > 0;
  const hasTasks = tasks.length > 0;

  // Auto-scroll terminal
  useEffect(() => {
    if (activeTab === "terminal" && expanded) {
      bottomRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [buildOutput, activeTab, expanded]);

  // Auto-switch to plan when tasks appear
  useEffect(() => {
    if (hasTasks && !hasBuild) {
      setActiveTab("plan");
    }
  }, [hasTasks, hasBuild]);

  // Resize handler
  const handleResizeStart = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    isResizingRef.current = true;
    const startY = e.clientY;
    const startHeight = height;

    const handleMouseMove = (e: MouseEvent) => {
      if (!isResizingRef.current) return;
      const newHeight = Math.max(80, Math.min(500, startHeight - (e.clientY - startY)));
      setHeight(newHeight);
    };

    const handleMouseUp = () => {
      isResizingRef.current = false;
      document.removeEventListener("mousemove", handleMouseMove);
      document.removeEventListener("mouseup", handleMouseUp);
    };

    document.addEventListener("mousemove", handleMouseMove);
    document.addEventListener("mouseup", handleMouseUp);
  }, [height]);

  // Plan data
  const done = tasks.filter((t) => t.status === "done").length;
  const total = tasks.length;
  const inProgress = tasks.find((t) => t.status === "in_progress");

  return (
    <div className="flex flex-col bg-[var(--bg-secondary)] border-t border-[var(--border)]">
      {/* Resize handle */}
      {expanded && (
        <div
          className="h-[3px] cursor-row-resize hover:bg-[var(--accent)] transition-colors shrink-0"
          onMouseDown={handleResizeStart}
        />
      )}

      {/* Tab bar */}
      <div className="flex items-center h-[30px] px-1 shrink-0 gap-0.5">
        {/* Terminal tab */}
        <button
          onClick={() => {
            if (activeTab === "terminal" && expanded) {
              setExpanded(false);
            } else {
              setActiveTab("terminal");
              setExpanded(true);
            }
          }}
          className={`flex items-center gap-1.5 px-2.5 h-[26px] rounded text-[11px] font-medium uppercase tracking-wide transition-colors ${
            activeTab === "terminal" && expanded
              ? "text-[var(--text-primary)] bg-[var(--bg-hover)]"
              : "text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--bg-hover)]"
          }`}
        >
          <svg width="12" height="12" viewBox="0 0 16 16" className="shrink-0">
            <path fill="currentColor" d="M2 3l5 4-5 4V3zm6 7h6v1H8v-1z" />
          </svg>
          Terminal
          {hasBuild && (
            <span className="text-[10px] text-[var(--text-muted)] font-normal normal-case">
              {buildOutput.length}
            </span>
          )}
        </button>

        {/* Plan tab */}
        <button
          onClick={() => {
            if (activeTab === "plan" && expanded) {
              setExpanded(false);
            } else {
              setActiveTab("plan");
              setExpanded(true);
            }
          }}
          className={`flex items-center gap-1.5 px-2.5 h-[26px] rounded text-[11px] font-medium uppercase tracking-wide transition-colors ${
            activeTab === "plan" && expanded
              ? "text-[var(--text-primary)] bg-[var(--bg-hover)]"
              : "text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--bg-hover)]"
          }`}
        >
          <svg width="12" height="12" viewBox="0 0 16 16" className="shrink-0">
            <path fill="currentColor" d="M3.5 3h9v1h-9V3zm0 3h9v1h-9V6zm0 3h9v1h-9V9zm0 3h5v1h-5v-1z" />
          </svg>
          Plan
          {hasTasks && (
            <>
              <span className="text-[10px] text-[var(--text-muted)] font-normal normal-case">
                {done}/{total}
              </span>
              {/* Mini progress bar */}
              <div className="w-[40px] h-[3px] bg-[var(--bg-tertiary)] rounded-full overflow-hidden">
                <div
                  className="h-full bg-[var(--success)] rounded-full transition-all duration-300"
                  style={{ width: `${total > 0 ? (done / total) * 100 : 0}%` }}
                />
              </div>
            </>
          )}
        </button>

        {/* Current task hint (right-aligned) */}
        {inProgress && (
          <span className="text-[11px] text-[var(--accent)] truncate ml-auto mr-2 max-w-[250px]">
            {inProgress.title}
          </span>
        )}

        {/* Collapse toggle */}
        <button
          onClick={() => setExpanded(!expanded)}
          className="ml-auto p-1 rounded text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--bg-hover)] transition-colors"
          title={expanded ? "Collapse" : "Expand"}
        >
          <svg
            width="14"
            height="14"
            viewBox="0 0 16 16"
            className={`transition-transform duration-150 ${expanded ? "" : "rotate-180"}`}
          >
            <path fill="currentColor" d="M4 6l4 4 4-4H4z" />
          </svg>
        </button>
      </div>

      {/* Content area */}
      {expanded && (
        <div className="overflow-auto bg-[var(--bg-primary)]" style={{ height }}>
          {activeTab === "terminal" ? (
            /* Terminal content */
            <div className="p-2 font-mono text-[12px]">
              {buildOutput.length > 0 ? (
                buildOutput.map((line, i) => (
                  <div key={i} className="text-[var(--text-secondary)] whitespace-pre leading-[18px]">
                    {line}
                  </div>
                ))
              ) : (
                <div className="text-[var(--text-muted)] text-center py-8">
                  No build output yet
                </div>
              )}
              <div ref={bottomRef} />
            </div>
          ) : (
            /* Plan content */
            <div className="p-2">
              {tasks.length > 0 ? (
                <div className="space-y-[2px]">
                  {tasks.map((task, i) => (
                    <div
                      key={task.id || i}
                      className={`flex items-start gap-2 py-[3px] px-2 rounded text-[12px] ${
                        task.status === "in_progress" ? "bg-[var(--accent-subtle)]" : ""
                      }`}
                    >
                      {/* Status icon */}
                      <span className="shrink-0 mt-[1px] w-4 text-center">
                        {task.status === "done" && (
                          <svg width="14" height="14" viewBox="0 0 16 16" className="text-[var(--success)] inline">
                            <path fill="currentColor" d="M13.78 4.22a.75.75 0 010 1.06l-7.25 7.25a.75.75 0 01-1.06 0L2.22 9.28a.75.75 0 011.06-1.06L6 10.94l6.72-6.72a.75.75 0 011.06 0z" />
                          </svg>
                        )}
                        {task.status === "in_progress" && (
                          <span className="inline-block w-2 h-2 rounded-full bg-[var(--accent)] tool-running" />
                        )}
                        {task.status === "pending" && (
                          <span className="inline-block w-2 h-2 rounded-full border border-[var(--text-muted)]" />
                        )}
                      </span>

                      {/* Title */}
                      <span
                        className={
                          task.status === "done"
                            ? "text-[var(--text-secondary)] line-through"
                            : task.status === "in_progress"
                            ? "text-[var(--text-primary)]"
                            : "text-[var(--text-secondary)]"
                        }
                      >
                        {task.title}
                      </span>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-[var(--text-muted)] text-center py-8 text-[12px]">
                  No tasks yet
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
