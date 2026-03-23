"use client";

import { useState } from "react";
import { ConversationMeta, TokenUsage } from "@/lib/types";

function formatTokens(n: number): string {
  if (n >= 1_000_000) return (n / 1_000_000).toFixed(1) + "M";
  if (n >= 1_000) return (n / 1_000).toFixed(1) + "k";
  return String(n);
}

function timeAgo(dateStr: string): string {
  const diff = Date.now() - new Date(dateStr).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  return `${days}d ago`;
}

interface Props {
  conversations: ConversationMeta[];
  activeId: string | null;
  tokenUsage: TokenUsage;
  onSwitch: (id: string) => void;
  onNew: () => void;
  disabled?: boolean;
}

export default function ConversationList({ conversations, activeId, tokenUsage, onSwitch, onNew, disabled }: Props) {
  const [expanded, setExpanded] = useState(false);

  const sorted = [...conversations].sort(
    (a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
  );

  return (
    <div className="border-b border-[var(--border)] bg-[var(--bg-secondary)]">
      {/* Header row */}
      <div className="flex items-center h-[30px] px-3 gap-1">
        <button
          onClick={() => setExpanded(!expanded)}
          className="flex items-center gap-1.5 flex-1 min-w-0 text-[11px] font-semibold uppercase text-[var(--text-secondary)] tracking-wide hover:text-[var(--text-primary)] transition-colors"
        >
          <svg
            width="10"
            height="10"
            viewBox="0 0 16 16"
            className={`shrink-0 transition-transform duration-150 ${expanded ? "rotate-90" : ""}`}
          >
            <path fill="currentColor" d="M6 4l4 4-4 4z" />
          </svg>
          <span className="truncate">
            Conversations ({conversations.length})
          </span>
        </button>

        {/* Token counter */}
        {tokenUsage.total_tokens > 0 && (
          <span className="text-[10px] text-[var(--text-muted)] shrink-0" title={`${tokenUsage.prompt_tokens} prompt + ${tokenUsage.completion_tokens} completion`}>
            {formatTokens(tokenUsage.total_tokens)} tokens
          </span>
        )}

        {/* New conversation button */}
        <button
          onClick={onNew}
          disabled={disabled}
          className="w-5 h-5 flex items-center justify-center rounded text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--bg-hover)] disabled:opacity-30 transition-colors shrink-0"
          title="New conversation"
        >
          <svg width="14" height="14" viewBox="0 0 16 16">
            <path fill="currentColor" d="M8 2a.75.75 0 01.75.75v4.5h4.5a.75.75 0 010 1.5h-4.5v4.5a.75.75 0 01-1.5 0v-4.5h-4.5a.75.75 0 010-1.5h4.5v-4.5A.75.75 0 018 2z" />
          </svg>
        </button>
      </div>

      {/* Conversation list (collapsible) */}
      {expanded && (
        <div className="max-h-[200px] overflow-auto border-t border-[var(--border-subtle)]">
          {sorted.map((conv) => {
            const isActive = conv.id === activeId;
            return (
              <button
                key={conv.id}
                onClick={() => !isActive && onSwitch(conv.id)}
                disabled={disabled}
                className={`w-full text-left px-3 py-1.5 flex items-center gap-2 text-[12px] transition-colors disabled:opacity-50 ${
                  isActive
                    ? "bg-[var(--accent-subtle)] text-[var(--text-primary)]"
                    : "hover:bg-[var(--bg-hover)] text-[var(--text-secondary)]"
                }`}
              >
                {isActive && (
                  <span className="w-1.5 h-1.5 rounded-full bg-[var(--accent)] shrink-0" />
                )}
                <span className="truncate flex-1">{conv.title}</span>
                <span className="text-[10px] text-[var(--text-muted)] shrink-0">
                  {conv.message_count > 0 && `${conv.message_count} msgs`}
                </span>
                <span className="text-[10px] text-[var(--text-muted)] shrink-0">
                  {timeAgo(conv.updated_at)}
                </span>
              </button>
            );
          })}
          {sorted.length === 0 && (
            <div className="px-3 py-2 text-[11px] text-[var(--text-muted)]">
              No conversations yet
            </div>
          )}
        </div>
      )}
    </div>
  );
}
