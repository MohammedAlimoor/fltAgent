"use client";

import { useEffect, useRef, useState, use, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useProjectStore } from "@/stores/projectStore";
import { useChatStore } from "@/stores/chatStore";
import FileExplorer from "@/components/files/FileExplorer";
import FileEditor from "@/components/files/FileEditor";
import ChatPanel from "@/components/chat/ChatPanel";
import BottomPanel from "@/components/panels/BottomPanel";

type MainTab = "chat" | "files";

export default function WorkspacePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const router = useRouter();
  const {
    currentProject,
    setCurrentProject,
    loadFiles,
    files,
    openTabs,
    activeTabPath,
    openFile,
    saveFile,
    closeTab,
    setActiveTab,
    updateTabContent,
  } = useProjectStore();
  const { loadHistory, loadConversations, tasks, buildOutput, agentStatus, isStreaming, fileChangedCounter, previewUrl, previewVersion, sendMessage, reset: resetChat } =
    useChatStore();

  const [mainTab, setMainTab] = useState<MainTab>("chat");
  const [sidebarWidth, setSidebarWidth] = useState(480);
  const [isResizing, setIsResizing] = useState(false);
  const [isPreviewStarting, setIsPreviewStarting] = useState(false);
  const autoStartedRef = useRef(false);
  const prevPreviewUrlRef = useRef<string | null>(null);

  // Auto-switch to preview tab when preview becomes available
  useEffect(() => {
    if (previewUrl && prevPreviewUrlRef.current !== previewUrl) {
      setActiveTab("__preview__");
    }
    prevPreviewUrlRef.current = previewUrl;
  }, [previewUrl, setActiveTab]);

  // Refresh files when file_changed events come in
  useEffect(() => {
    if (fileChangedCounter > 0) {
      loadFiles(id);
    }
  }, [fileChangedCounter, id, loadFiles]);

  useEffect(() => {
    // Clear stale chat state from previous project immediately
    resetChat();
    // Default to preview tab
    setActiveTab("__preview__");

    async function init() {
      try {
        const { getProject, getChatHistory } = await import("@/lib/api");
        const project = await getProject(id);
        setCurrentProject(project);
        loadFiles(id);
        loadConversations(id);

        const history = await getChatHistory(id);
        const msgs = history.messages || [];
        const hasAssistantMessage = msgs.some((m: { role: string }) => m.role === "model");

        if (hasAssistantMessage) {
          loadHistory(id);
        } else if (project.idea && !autoStartedRef.current) {
          autoStartedRef.current = true;
          if (msgs.length > 0) {
            loadHistory(id);
          }
          sendMessage(id, project.idea);
        }
      } catch {
        router.push("/");
      }
    }
    init();
  }, [id, setCurrentProject, loadFiles, loadHistory, loadConversations, router, sendMessage, resetChat]);

  // Manual preview start handler
  const handlePreviewStart = useCallback(async () => {
    setIsPreviewStarting(true);
    try {
      const { startPreview } = await import("@/lib/api");
      const result = await startPreview(id);
      useChatStore.setState({
        previewUrl: result.preview_url,
        previewVersion: result.version,
      });
    } catch (err) {
      console.error("Failed to start preview:", err);
    } finally {
      setIsPreviewStarting(false);
    }
  }, [id]);

  // Check preview status on load (in case dev server is already running)
  useEffect(() => {
    async function checkPreview() {
      try {
        const { getPreviewStatus } = await import("@/lib/api");
        const status = await getPreviewStatus(id);
        if (status.is_running && status.preview_url) {
          useChatStore.setState({
            previewUrl: status.preview_url,
            previewVersion: String(Date.now()),
          });
        }
      } catch {
        // Ignore - preview just not running
      }
    }
    checkPreview();
  }, [id]);

  // Sidebar resize handler
  const handleMouseDown = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    setIsResizing(true);

    const startX = e.clientX;
    const startWidth = sidebarWidth;

    const handleMouseMove = (e: MouseEvent) => {
      const newWidth = Math.max(180, Math.min(500, startWidth + e.clientX - startX));
      setSidebarWidth(newWidth);
    };

    const handleMouseUp = () => {
      setIsResizing(false);
      document.removeEventListener("mousemove", handleMouseMove);
      document.removeEventListener("mouseup", handleMouseUp);
    };

    document.addEventListener("mousemove", handleMouseMove);
    document.addEventListener("mouseup", handleMouseUp);
  }, [sidebarWidth]);

  if (!currentProject) {
    return (
      <div className="h-screen flex items-center justify-center text-[var(--text-secondary)]">
        <div className="flex items-center gap-3">
          <span className="w-5 h-5 border-2 border-[var(--accent)] border-t-transparent rounded-full animate-spin" />
          <span className="text-[13px]">Loading workspace...</span>
        </div>
      </div>
    );
  }

  const isAgentBusy = agentStatus !== "idle" && agentStatus !== "done";

  return (
    <div className={`h-screen flex flex-col bg-[var(--bg-primary)] ${isResizing ? "select-none" : ""}`}>
      {/* ═══ Title Bar ═══ */}
      <header className="h-[38px] bg-[var(--bg-titlebar)] border-b border-[var(--border)] flex items-center px-4 shrink-0 gap-3">
        <button
          onClick={() => router.push("/")}
          className="text-[var(--text-secondary)] hover:text-[var(--text-active)] transition-colors"
        >
          <svg width="16" height="16" viewBox="0 0 16 16">
            <path fill="currentColor" d="M7 3L2 8l5 5v-3h5V6H7V3z" />
          </svg>
        </button>
        <span className="text-[13px] text-[var(--text-primary)] font-medium">{currentProject.name}</span>

        {/* Status indicator */}
        {isAgentBusy && (
          <div className="flex items-center gap-2 ml-auto bg-[var(--bg-secondary)] px-3 py-1 rounded-full border border-[var(--border)]">
            <span className="w-2 h-2 rounded-full bg-[var(--accent)] tool-running" />
            <span className="text-[11px] text-[var(--accent)]">
              {agentStatus === "thinking" && "Thinking..."}
              {agentStatus === "executing" && "Executing..."}
              {agentStatus === "waiting" && "Waiting for input..."}
            </span>
          </div>
        )}

        {isStreaming && !isAgentBusy && (
          <div className="flex items-center gap-2 ml-auto">
            <span className="text-[11px] text-[var(--success)]">Streaming...</span>
          </div>
        )}
      </header>

      {/* ═══ Main content ═══ */}
      <div className="flex-1 flex min-h-0">
        {/* ─── Activity Bar (like VS Code left icon strip) ─── */}
        <div className="w-[48px] bg-[var(--bg-sidebar)] border-r border-[var(--border)] flex flex-col items-center shrink-0">
          {/* Chat tab */}
          <button
            onClick={() => setMainTab("chat")}
            className={`activity-icon ${mainTab === "chat" ? "active" : ""}`}
            title="Chat"
          >
            <svg width="22" height="22" viewBox="0 0 24 24">
              <path
                fill="currentColor"
                d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm0 14H6l-2 2V4h16v12z"
              />
            </svg>
            {/* Unread badge when on files tab and agent is busy */}
            {mainTab !== "chat" && isAgentBusy && (
              <span className="absolute top-2 right-2 w-2 h-2 rounded-full bg-[var(--accent)]" />
            )}
          </button>

          {/* Files tab */}
          <button
            onClick={() => setMainTab("files")}
            className={`activity-icon ${mainTab === "files" ? "active" : ""}`}
            title="Files"
          >
            <svg width="22" height="22" viewBox="0 0 24 24">
              <path
                fill="currentColor"
                d="M10 4H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V8c0-1.1-.9-2-2-2h-8l-2-2z"
              />
            </svg>
            {openTabs.length > 0 && mainTab !== "files" && (
              <span className="absolute top-2 right-2 min-w-[16px] h-4 px-1 rounded-full bg-[var(--badge-bg)] text-[10px] text-[var(--text-primary)] flex items-center justify-center">
                {openTabs.length}
              </span>
            )}
          </button>
        </div>

        {/* ─── Sidebar panel ─── */}
        <div
          className="shrink-0 bg-[var(--bg-sidebar)] border-r border-[var(--border)] overflow-hidden flex flex-col"
          style={{ width: sidebarWidth }}
        >
          {mainTab === "chat" ? (
            /* Chat sidebar: just the chat */
            <div className="flex-1 min-h-0">
              <ChatPanel projectId={id} />
            </div>
          ) : (
            /* Files sidebar: file explorer */
            <div className="flex-1 min-h-0 flex flex-col">
              <div className="h-[30px] flex items-center px-3 shrink-0 border-b border-[var(--border-subtle)]">
                <span className="text-[11px] font-semibold uppercase text-[var(--text-secondary)] tracking-wide">
                  Explorer
                </span>
              </div>
              <div className="flex-1 overflow-auto">
                <FileExplorer
                  files={files}
                  onFileClick={(path) => openFile(id, path)}
                  activePath={activeTabPath || undefined}
                />
              </div>
            </div>
          )}
        </div>

        {/* ─── Resize handle ─── */}
        <div
          className="w-[3px] cursor-col-resize hover:bg-[var(--accent)] transition-colors shrink-0"
          onMouseDown={handleMouseDown}
        />

        {/* ─── Main editor area ─── */}
        <div className="flex-1 flex flex-col min-w-0">
          {mainTab === "chat" ? (
            /* When chat is active, show file editor in main area */
            <div className="flex-1 min-h-0 flex flex-col">
              <div className="flex-1 min-h-0">
                <FileEditor
                  tabs={openTabs}
                  activeTabPath={activeTabPath}
                  onTabClick={setActiveTab}
                  onTabClose={closeTab}
                  onSave={(path, content) => saveFile(id, path, content)}
                  onChange={updateTabContent}
                  previewUrl={previewUrl}
                  previewVersion={previewVersion}
                  onPreviewStart={handlePreviewStart}
                  isPreviewStarting={isPreviewStarting}
                />
              </div>

              {/* Bottom panel (Terminal + Plan tabs) */}
              {(buildOutput.length > 0 || tasks.length > 0) && (
                <BottomPanel buildOutput={buildOutput} tasks={tasks} />
              )}
            </div>
          ) : (
            /* When files is active, show editor + chat in split */
            <div className="flex-1 min-h-0 flex flex-col">
              <div className="flex-1 min-h-0">
                <FileEditor
                  tabs={openTabs}
                  activeTabPath={activeTabPath}
                  onTabClick={setActiveTab}
                  onTabClose={closeTab}
                  onSave={(path, content) => saveFile(id, path, content)}
                  onChange={updateTabContent}
                  previewUrl={previewUrl}
                  previewVersion={previewVersion}
                  onPreviewStart={handlePreviewStart}
                  isPreviewStarting={isPreviewStarting}
                />
              </div>

              {/* Bottom panel (Terminal + Plan tabs) */}
              {(buildOutput.length > 0 || tasks.length > 0) && (
                <BottomPanel buildOutput={buildOutput} tasks={tasks} />
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
