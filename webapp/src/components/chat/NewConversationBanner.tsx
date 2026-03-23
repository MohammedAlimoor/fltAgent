"use client";

interface Props {
  onNew: () => void;
  onDismiss: () => void;
}

export default function NewConversationBanner({ onNew, onDismiss }: Props) {
  return (
    <div className="mx-3 mb-2 rounded border border-[var(--warning)] bg-[rgba(229,178,0,0.08)] px-3 py-2">
      <div className="text-[12px] text-[var(--text-primary)] mb-2">
        This conversation has many completed tasks. Consider starting a new one for better context management.
      </div>
      <div className="flex gap-2">
        <button
          onClick={onNew}
          className="px-3 py-1 text-[11px] font-medium rounded bg-[var(--accent)] hover:bg-[var(--accent-hover)] text-white transition-colors"
        >
          Start New
        </button>
        <button
          onClick={onDismiss}
          className="px-3 py-1 text-[11px] font-medium rounded border border-[var(--border)] text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] transition-colors"
        >
          Dismiss
        </button>
      </div>
    </div>
  );
}
