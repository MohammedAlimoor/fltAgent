"use client";

import { useState, useRef, useEffect } from "react";
import { useChatStore } from "@/stores/chatStore";
import { useProjectStore } from "@/stores/projectStore";
import { ChatEntry, Task } from "@/lib/types";
import ConversationList from "./ConversationList";
import NewConversationBanner from "./NewConversationBanner";

interface Props {
  projectId: string;
}

export default function ChatPanel({ projectId }: Props) {
  const {
    entries, sendMessage, answerAskUser, isStreaming, abort, agentStatus,
    conversations, conversationId, tokenUsage, showNewConvWarning,
    createConversation, switchConversation, dismissNewConvWarning,
  } = useChatStore();
  const { loadFiles } = useProjectStore();
  const [input, setInput] = useState("");
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-scroll
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [entries, agentStatus]);

  // Refresh files when agent finishes
  useEffect(() => {
    if (agentStatus === "done" || agentStatus === "idle") {
      loadFiles(projectId);
    }
  }, [agentStatus, projectId, loadFiles]);

  // Auto-resize textarea
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = Math.min(textareaRef.current.scrollHeight, 120) + "px";
    }
  }, [input]);

  const handleSend = async () => {
    const msg = input.trim();
    if (!msg || isStreaming) return;
    setInput("");
    await sendMessage(projectId, msg);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="h-full flex flex-col bg-[var(--bg-primary)]">
      {/* Conversation list header */}
      <ConversationList
        conversations={conversations}
        activeId={conversationId}
        tokenUsage={tokenUsage}
        onSwitch={(id) => switchConversation(projectId, id)}
        onNew={() => createConversation(projectId)}
        disabled={isStreaming}
      />

      {/* Messages */}
      <div className="flex-1 overflow-auto">
        {entries.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full text-[var(--text-secondary)]">
            <svg width="48" height="48" viewBox="0 0 24 24" className="mb-3 opacity-20">
              <path fill="currentColor" d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm0 14H6l-2 2V4h16v12z" />
            </svg>
            <div className="text-[13px]">Send a message to start building</div>
          </div>
        )}

        <div className="p-4 space-y-3">
          {entries.map((entry) => (
            <EntryBlock key={entry.id} entry={entry} projectId={projectId} onAnswer={answerAskUser} />
          ))}

          {/* Thinking indicator */}
          {agentStatus === "thinking" && (
            <div className="flex items-center gap-2 px-3 py-2 text-[12px] text-[var(--text-secondary)]">
              <span className="flex gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-[var(--accent)] animate-bounce" style={{ animationDelay: "0ms" }} />
                <span className="w-1.5 h-1.5 rounded-full bg-[var(--accent)] animate-bounce" style={{ animationDelay: "150ms" }} />
                <span className="w-1.5 h-1.5 rounded-full bg-[var(--accent)] animate-bounce" style={{ animationDelay: "300ms" }} />
              </span>
              Thinking...
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>
      </div>

      {/* New conversation warning banner */}
      {showNewConvWarning && !isStreaming && (
        <NewConversationBanner
          onNew={() => createConversation(projectId)}
          onDismiss={dismissNewConvWarning}
        />
      )}

      {/* Input area */}
      <div className="border-t border-[var(--border)] bg-[var(--bg-secondary)] p-3">
        <div className="flex items-end gap-2">
          <div className="flex-1 relative">
            <textarea
              ref={textareaRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={isStreaming ? "Agent is working..." : "Ask anything..."}
              disabled={isStreaming}
              rows={1}
              className="w-full px-3 py-2 bg-[var(--bg-input)] border border-[var(--border)] rounded-md text-[13px] text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none focus:border-[var(--accent)] resize-none disabled:opacity-40 transition-colors"
              style={{ minHeight: "36px" }}
            />
          </div>
          {isStreaming ? (
            <button
              onClick={abort}
              className="h-9 px-4 bg-[var(--error)] hover:opacity-90 rounded-md text-[12px] font-medium text-white transition-all shrink-0"
            >
              Stop
            </button>
          ) : (
            <button
              onClick={handleSend}
              disabled={!input.trim()}
              className="h-9 px-4 bg-[var(--accent)] hover:bg-[var(--accent-hover)] disabled:opacity-30 rounded-md text-[12px] font-medium text-white transition-all shrink-0"
            >
              Send
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

/* ─── Entry components ─── */

function EntryBlock({
  entry,
  projectId,
  onAnswer,
}: {
  entry: ChatEntry;
  projectId: string;
  onAnswer: (entryId: string, projectId: string, answer: string) => void;
}) {
  switch (entry.type) {
    case "user":
      return <UserEntry content={entry.content || ""} />;
    case "text":
      return <TextEntry content={entry.content || ""} />;
    case "tool_use":
      return <ToolUseEntry entry={entry} />;
    case "plan_update":
      return <PlanUpdateEntry tasks={entry.tasks || []} />;
    case "ask_user":
      return (
        <AskUserEntry
          entry={entry}
          onSelect={(answer) => onAnswer(entry.id, projectId, answer)}
        />
      );
    case "error":
      return <ErrorEntry message={entry.content || "Unknown error"} projectId={projectId} />;
    default:
      return null;
  }
}

function UserEntry({ content }: { content: string }) {
  return (
    <div className="flex justify-end">
      <div className="max-w-[80%] rounded-lg px-3 py-2 text-[13px] whitespace-pre-wrap bg-[var(--accent)] text-white">
        {content}
      </div>
    </div>
  );
}

function TextEntry({ content }: { content: string }) {
  return (
    <div className="flex justify-start">
      <div className="max-w-[90%] text-[13px] whitespace-pre-wrap text-[var(--text-primary)] chat-message leading-relaxed">
        {content}
      </div>
    </div>
  );
}

function ToolUseEntry({ entry }: { entry: ChatEntry }) {
  const [expanded, setExpanded] = useState(false);
  const tool = entry.tool!;
  const isRunning = tool.status === "running";
  const isError = tool.status === "error";

  return (
    <div
      className={`rounded border text-[12px] font-mono cursor-pointer transition-all ${
        isRunning
          ? "border-[var(--accent)] bg-[var(--accent-subtle)]"
          : isError
          ? "border-[var(--error)] bg-[rgba(241,76,76,0.06)]"
          : "border-[var(--border-subtle)] bg-[var(--bg-secondary)]"
      }`}
      onClick={() => setExpanded(!expanded)}
    >
      <div className="flex items-center gap-2 px-3 py-[6px]">
        {isRunning ? (
          <span className="w-2 h-2 rounded-full bg-[var(--accent)] tool-running shrink-0" />
        ) : isError ? (
          <svg width="14" height="14" viewBox="0 0 16 16" className="text-[var(--error)] shrink-0">
            <path fill="currentColor" d="M8 1a7 7 0 100 14A7 7 0 008 1zm1 10H7v-2h2v2zm0-3H7V4h2v4z" />
          </svg>
        ) : (
          <svg width="14" height="14" viewBox="0 0 16 16" className="text-[var(--success)] shrink-0">
            <path fill="currentColor" d="M13.78 4.22a.75.75 0 010 1.06l-7.25 7.25a.75.75 0 01-1.06 0L2.22 9.28a.75.75 0 011.06-1.06L6 10.94l6.72-6.72a.75.75 0 011.06 0z" />
          </svg>
        )}
        <span className="text-[var(--text-primary)]">{tool.name}</span>
        <svg
          width="12"
          height="12"
          viewBox="0 0 16 16"
          className={`ml-auto text-[var(--text-muted)] transition-transform duration-150 ${expanded ? "rotate-180" : ""}`}
        >
          <path fill="currentColor" d="M4 6l4 4 4-4z" />
        </svg>
      </div>

      {expanded && (
        <div className="border-t border-[var(--border-subtle)] px-3 py-2 space-y-2">
          {tool.input && Object.keys(tool.input).length > 0 && (
            <div className="text-[var(--text-secondary)] space-y-[2px]">
              {Object.entries(tool.input).map(([k, v]) => {
                const val = typeof v === "string" ? v : JSON.stringify(v);
                const display = val.length > 200 ? val.slice(0, 200) + "..." : val;
                return (
                  <div key={k} className="truncate">
                    <span className="text-[var(--info)]">{k}</span>
                    <span className="text-[var(--text-muted)]">: </span>
                    {display}
                  </div>
                );
              })}
            </div>
          )}
          {tool.output && (
            <div className="text-[var(--text-secondary)] whitespace-pre-wrap break-words max-h-[200px] overflow-auto bg-[var(--bg-primary)] rounded p-2 text-[11px]">
              {tool.output}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function PlanUpdateEntry({ tasks }: { tasks: Task[] }) {
  const [expanded, setExpanded] = useState(false);
  const done = tasks.filter((t) => t.status === "done").length;

  return (
    <div
      className="rounded border border-[var(--border-subtle)] bg-[var(--bg-secondary)] cursor-pointer"
      onClick={() => setExpanded(!expanded)}
    >
      <div className="flex items-center gap-2 px-3 py-[6px] text-[12px]">
        <svg width="14" height="14" viewBox="0 0 16 16" className="text-[var(--info)] shrink-0">
          <path fill="currentColor" d="M3 3h10v1H3V3zm0 3h10v1H3V6zm0 3h7v1H3V9zm0 3h4v1H3v-1z" />
        </svg>
        <span className="text-[var(--text-secondary)]">Plan updated</span>
        <span className="text-[var(--text-muted)]">{done}/{tasks.length}</span>
        <svg
          width="12"
          height="12"
          viewBox="0 0 16 16"
          className={`ml-auto text-[var(--text-muted)] transition-transform duration-150 ${expanded ? "rotate-180" : ""}`}
        >
          <path fill="currentColor" d="M4 6l4 4 4-4z" />
        </svg>
      </div>
      {expanded && (
        <div className="border-t border-[var(--border-subtle)] px-3 py-2 space-y-[2px]">
          {tasks.map((task, i) => (
            <div key={task.id || i} className="flex items-center gap-2 text-[12px] py-[1px]">
              {task.status === "done" ? (
                <svg width="12" height="12" viewBox="0 0 16 16" className="text-[var(--success)] shrink-0">
                  <path fill="currentColor" d="M13.78 4.22a.75.75 0 010 1.06l-7.25 7.25a.75.75 0 01-1.06 0L2.22 9.28a.75.75 0 011.06-1.06L6 10.94l6.72-6.72a.75.75 0 011.06 0z" />
                </svg>
              ) : task.status === "in_progress" ? (
                <span className="w-2 h-2 rounded-full bg-[var(--accent)] tool-running shrink-0 ml-[2px] mr-[2px]" />
              ) : (
                <span className="w-2 h-2 rounded-full border border-[var(--text-muted)] shrink-0 ml-[2px] mr-[2px]" />
              )}
              <span
                className={
                  task.status === "done"
                    ? "text-[var(--text-secondary)] line-through"
                    : "text-[var(--text-primary)]"
                }
              >
                {task.title}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function AskUserEntry({
  entry,
  onSelect,
}: {
  entry: ChatEntry;
  onSelect: (answer: string) => void;
}) {
  const ask = entry.askUser!;
  const hasOptions = ask.options.length > 0;
  const [customInput, setCustomInput] = useState("");

  return (
    <div className="rounded-lg border border-[var(--accent)] bg-[var(--accent-subtle)] p-3">
      <div className="text-[13px] text-[var(--text-primary)] mb-3 whitespace-pre-wrap leading-relaxed">
        {ask.question}
      </div>

      {ask.answered ? (
        <div className="flex items-center gap-2 text-[12px] text-[var(--text-secondary)]">
          <svg width="14" height="14" viewBox="0 0 16 16" className="text-[var(--success)]">
            <path fill="currentColor" d="M13.78 4.22a.75.75 0 010 1.06l-7.25 7.25a.75.75 0 01-1.06 0L2.22 9.28a.75.75 0 011.06-1.06L6 10.94l6.72-6.72a.75.75 0 011.06 0z" />
          </svg>
          <span>{ask.selectedOption}</span>
        </div>
      ) : hasOptions ? (
        <div className="flex flex-wrap gap-2">
          {ask.options.map((option, i) => (
            <button
              key={i}
              onClick={() => onSelect(option)}
              className="px-3 py-1.5 text-[12px] font-medium rounded border border-[var(--border)] bg-[var(--bg-secondary)] text-[var(--text-primary)] hover:border-[var(--accent)] hover:bg-[var(--accent-subtle)] transition-colors cursor-pointer"
            >
              {option}
            </button>
          ))}
        </div>
      ) : (
        <div className="flex gap-2">
          <input
            type="text"
            value={customInput}
            onChange={(e) => setCustomInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && customInput.trim()) {
                onSelect(customInput.trim());
              }
            }}
            placeholder="Type your answer..."
            className="flex-1 px-3 py-1.5 text-[12px] bg-[var(--bg-input)] border border-[var(--border)] rounded focus:outline-none focus:border-[var(--accent)]"
          />
          <button
            onClick={() => { if (customInput.trim()) onSelect(customInput.trim()); }}
            disabled={!customInput.trim()}
            className="px-3 py-1.5 text-[12px] font-medium bg-[var(--accent)] hover:bg-[var(--accent-hover)] disabled:opacity-30 rounded text-white transition-colors"
          >
            Send
          </button>
        </div>
      )}
    </div>
  );
}

function ErrorEntry({ message, projectId }: { message: string; projectId?: string }) {
  const { sendMessage, entries, isStreaming } = useChatStore();

  const handleRetry = () => {
    if (!projectId || isStreaming) return;
    const lastUserEntry = [...entries].reverse().find((e) => e.type === "user");
    if (lastUserEntry?.content) {
      sendMessage(projectId, lastUserEntry.content);
    }
  };

  return (
    <div className="rounded border border-[var(--error)] bg-[rgba(241,76,76,0.06)] px-3 py-2">
      <div className="text-[13px] text-[var(--error)] flex items-start gap-2">
        <svg width="14" height="14" viewBox="0 0 16 16" className="mt-[2px] shrink-0">
          <path fill="currentColor" d="M8 1a7 7 0 100 14A7 7 0 008 1zm1 10H7v-2h2v2zm0-3H7V4h2v4z" />
        </svg>
        {message}
      </div>
      {projectId && (
        <button
          onClick={handleRetry}
          disabled={isStreaming}
          className="mt-2 px-3 py-1 text-[11px] font-medium rounded border border-[var(--error)] text-[var(--error)] hover:bg-[rgba(241,76,76,0.1)] disabled:opacity-30 transition-colors cursor-pointer"
        >
          Retry
        </button>
      )}
    </div>
  );
}
