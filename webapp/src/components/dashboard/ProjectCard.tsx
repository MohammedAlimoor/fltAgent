"use client";

import { Project } from "@/lib/types";

interface Props {
  project: Project;
  onClick: () => void;
  onDelete: () => void;
}

export default function ProjectCard({ project, onClick, onDelete }: Props) {
  const timeAgo = getTimeAgo(project.updated_at);

  return (
    <div
      onClick={onClick}
      className="border border-[var(--border)] rounded-lg p-4 hover:border-[var(--accent)] cursor-pointer transition-colors bg-[var(--bg-secondary)]"
    >
      <div className="flex items-start justify-between mb-2">
        <h3 className="font-medium truncate flex-1">{project.name}</h3>
        <button
          onClick={(e) => {
            e.stopPropagation();
            onDelete();
          }}
          className="text-[var(--text-secondary)] hover:text-[var(--error)] ml-2 text-sm"
        >
          x
        </button>
      </div>
      <p className="text-sm text-[var(--text-secondary)] line-clamp-2 mb-3">
        {project.idea}
      </p>
      <div className="flex items-center justify-between text-xs text-[var(--text-secondary)]">
        <span className={project.status === "active" ? "text-[var(--success)]" : ""}>
          {project.status}
        </span>
        <span>{timeAgo}</span>
      </div>
    </div>
  );
}

function getTimeAgo(dateStr: string): string {
  const date = new Date(dateStr);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMin = Math.floor(diffMs / 60000);

  if (diffMin < 1) return "just now";
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  const diffDay = Math.floor(diffHr / 24);
  return `${diffDay}d ago`;
}
