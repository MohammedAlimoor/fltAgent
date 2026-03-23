"use client";

import { useState } from "react";
import { Task } from "@/lib/types";

interface Props {
  tasks: Task[];
}

export default function TaskPlan({ tasks }: Props) {
  const [expanded, setExpanded] = useState(false);
  const done = tasks.filter((t) => t.status === "done").length;
  const total = tasks.length;
  const inProgress = tasks.find((t) => t.status === "in_progress");

  return (
    <div className="bg-[var(--bg-secondary)] border-t border-[var(--border)]">
      {/* Header — always visible, clickable */}
      <div
        onClick={() => setExpanded(!expanded)}
        className="flex items-center h-[30px] px-3 cursor-pointer hover:bg-[var(--bg-hover)] select-none gap-2"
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
          Plan
        </span>

        {/* Progress badge */}
        <span className="text-[11px] text-[var(--text-secondary)] ml-1">
          {done}/{total}
        </span>

        {/* Progress bar inline */}
        <div className="flex-1 max-w-[120px] h-[3px] bg-[var(--bg-tertiary)] rounded-full ml-2 overflow-hidden">
          <div
            className="h-full bg-[var(--success)] rounded-full transition-all duration-300"
            style={{ width: `${total > 0 ? (done / total) * 100 : 0}%` }}
          />
        </div>

        {/* Current task hint */}
        {inProgress && (
          <span className="text-[11px] text-[var(--accent)] truncate ml-auto max-w-[200px]">
            {inProgress.title}
          </span>
        )}
      </div>

      {/* Expandable task list */}
      {expanded && (
        <div className="px-3 pb-2 max-h-[200px] overflow-y-auto">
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
        </div>
      )}
    </div>
  );
}
