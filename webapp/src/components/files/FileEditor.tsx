"use client";

import { useCallback } from "react";
import dynamic from "next/dynamic";
import { OpenTab } from "@/stores/projectStore";
import PreviewPanel from "@/components/preview/PreviewPanel";

const MonacoEditor = dynamic(() => import("@monaco-editor/react"), {
  ssr: false,
  loading: () => (
    <div className="h-full flex items-center justify-center text-[var(--text-secondary)] text-[13px]">
      Loading editor...
    </div>
  ),
});

interface Props {
  tabs: OpenTab[];
  activeTabPath: string | null;
  onTabClick: (path: string) => void;
  onTabClose: (path: string) => void;
  onSave: (path: string, content: string) => void;
  onChange: (path: string, content: string) => void;
  previewUrl?: string | null;
  previewVersion?: string | null;
  onPreviewStart?: () => void;
  isPreviewStarting?: boolean;
}

function getLanguage(path: string): string {
  const ext = path.split(".").pop()?.toLowerCase();
  const map: Record<string, string> = {
    dart: "dart",
    yaml: "yaml",
    yml: "yaml",
    json: "json",
    md: "markdown",
    ts: "typescript",
    tsx: "typescript",
    js: "javascript",
    jsx: "javascript",
    html: "html",
    css: "css",
    xml: "xml",
    gradle: "groovy",
    kt: "kotlin",
    swift: "swift",
  };
  return map[ext || ""] || "plaintext";
}

function getFileName(path: string): string {
  return path.split("/").pop() || path;
}

const PREVIEW_TAB_PATH = "__preview__";

export default function FileEditor({ tabs, activeTabPath, onTabClick, onTabClose, onSave, onChange, previewUrl, previewVersion, onPreviewStart, isPreviewStarting }: Props) {
  const activeTab = tabs.find((t) => t.path === activeTabPath);
  const isPreviewActive = activeTabPath === PREVIEW_TAB_PATH;

  const handleKeyDown = useCallback(
    (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "s") {
        e.preventDefault();
        if (activeTab && activeTab.dirty) {
          onSave(activeTab.path, activeTab.content);
        }
      }
    },
    [activeTab, onSave]
  );

  return (
    <div className="h-full flex flex-col" onKeyDown={handleKeyDown as unknown as React.KeyboardEventHandler}>
      {/* Tab bar */}
      <div className="h-[35px] bg-[var(--bg-tab-inactive)] border-b border-[var(--border)] flex items-end overflow-x-auto scrollbar-hide shrink-0">
        {/* Preview tab — always visible */}
        <div
          className={`editor-tab ${isPreviewActive ? "active" : ""}`}
          onClick={() => onTabClick(PREVIEW_TAB_PATH)}
        >
          <svg width="14" height="14" viewBox="0 0 16 16" className="shrink-0">
            <path fill="currentColor" d="M2 3a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V3zm1 0v8h10V3H3zm3 10h4v1H6v-1z" />
          </svg>
          <span className="text-[13px]">Preview</span>
          {/* Running indicator dot */}
          {previewUrl && (
            <span className="w-1.5 h-1.5 rounded-full bg-[var(--success)] shrink-0" />
          )}
        </div>

        {/* Regular file tabs */}
        {tabs.map((tab) => (
          <div
            key={tab.path}
            className={`editor-tab ${tab.path === activeTabPath ? "active" : ""}`}
            onClick={() => onTabClick(tab.path)}
          >
            <span className="truncate max-w-[140px] text-[13px]">
              {getFileName(tab.path)}
            </span>
            {tab.dirty && (
              <span className="w-2 h-2 rounded-full bg-[var(--text-primary)] shrink-0" />
            )}
            <span
              className="close-btn"
              onClick={(e) => {
                e.stopPropagation();
                onTabClose(tab.path);
              }}
            >
              &times;
            </span>
          </div>
        ))}
      </div>

      {/* Breadcrumb (only for file tabs) */}
      {activeTab && !isPreviewActive && (
        <div className="h-[22px] bg-[var(--bg-primary)] border-b border-[var(--border-subtle)] flex items-center px-3 shrink-0">
          <span className="text-[11px] text-[var(--text-secondary)] truncate">
            {activeTab.path}
          </span>
          {activeTab.dirty && (
            <button
              onClick={() => onSave(activeTab.path, activeTab.content)}
              className="ml-auto text-[11px] text-[var(--accent)] hover:text-[var(--accent-hover)] px-2"
            >
              Save
            </button>
          )}
        </div>
      )}

      {/* Editor or Preview */}
      <div className="flex-1 min-h-0">
        {isPreviewActive ? (
          <PreviewPanel
            url={previewUrl}
            version={previewVersion}
            onStart={onPreviewStart}
            isStarting={isPreviewStarting}
          />
        ) : activeTab ? (
          <MonacoEditor
            key={activeTab.path}
            height="100%"
            language={getLanguage(activeTab.path)}
            value={activeTab.content}
            onChange={(v) => onChange(activeTab.path, v || "")}
            theme="vs-dark"
            options={{
              minimap: { enabled: false },
              fontSize: 13,
              fontFamily: "'Cascadia Code', 'Fira Code', Consolas, monospace",
              lineNumbers: "on",
              scrollBeyondLastLine: false,
              wordWrap: "on",
              padding: { top: 8 },
              renderLineHighlight: "line",
              smoothScrolling: true,
              cursorBlinking: "smooth",
              cursorSmoothCaretAnimation: "on",
              bracketPairColorization: { enabled: true },
            }}
          />
        ) : (
          <div className="h-full flex flex-col items-center justify-center text-[var(--text-secondary)]">
            <svg width="64" height="64" viewBox="0 0 24 24" className="mb-4 opacity-20">
              <path
                fill="currentColor"
                d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8l-6-6zm4 18H6V4h7v5h5v11z"
              />
            </svg>
            <div className="text-[13px]">Select a file to edit</div>
          </div>
        )}
      </div>
    </div>
  );
}
