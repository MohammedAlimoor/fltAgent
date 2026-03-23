import { create } from "zustand";
import { Message, Task, AgentStatus, SSEEvent, ChatEntry, TokenUsage, ConversationMeta } from "@/lib/types";
import * as api from "@/lib/api";

let entryIdCounter = 0;
function nextEntryId(): string {
  return `entry-${Date.now()}-${entryIdCounter++}`;
}

const ZERO_TOKENS: TokenUsage = { prompt_tokens: 0, completion_tokens: 0, total_tokens: 0 };

interface ChatState {
  entries: ChatEntry[];
  // Keep messages for backward compat (history saving)
  messages: Message[];
  tasks: Task[];
  agentStatus: AgentStatus;
  buildOutput: string[];
  isStreaming: boolean;
  abortFn: (() => void) | null;
  fileChangedCounter: number;

  // Multi-conversation support
  conversationId: string | null;
  conversations: ConversationMeta[];
  tokenUsage: TokenUsage;
  showNewConvWarning: boolean;

  // Preview
  previewUrl: string | null;
  previewVersion: string | null;

  loadHistory: (projectId: string, conversationId?: string) => Promise<void>;
  loadConversations: (projectId: string) => Promise<void>;
  createConversation: (projectId: string) => Promise<void>;
  switchConversation: (projectId: string, convId: string) => Promise<void>;
  dismissNewConvWarning: () => void;
  sendMessage: (projectId: string, message: string) => Promise<void>;
  answerAskUser: (entryId: string, projectId: string, answer: string) => void;
  abort: () => void;
  reset: () => void;
}

/**
 * Convert saved Message[] from history into ChatEntry[] for display.
 * Each message becomes its own entry. Tool-only messages become tool_use entries.
 */
function messagesToEntries(messages: Message[]): ChatEntry[] {
  const entries: ChatEntry[] = [];
  for (const msg of messages) {
    if (msg.role === "user") {
      // Skip function result messages
      if (msg.content?.startsWith("[Function result")) continue;
      entries.push({
        id: nextEntryId(),
        type: "user",
        content: msg.content || "",
        timestamp: msg.timestamp || new Date().toISOString(),
      });
    } else if (msg.role === "model") {
      // Add tool_use entries first
      if (msg.tool_calls && msg.tool_calls.length > 0) {
        for (const tc of msg.tool_calls) {
          entries.push({
            id: nextEntryId(),
            type: "tool_use",
            timestamp: msg.timestamp || new Date().toISOString(),
            tool: {
              name: tc.name,
              input: tc.args,
              status: "done",
              success: true,
            },
          });
        }
      }
      // Add text entry if there's content (and it's not just placeholder)
      if (msg.content && msg.content !== "(Agent executed tools)") {
        entries.push({
          id: nextEntryId(),
          type: "text",
          content: msg.content,
          timestamp: msg.timestamp || new Date().toISOString(),
        });
      }
    }
  }
  return entries;
}

export const useChatStore = create<ChatState>((set, get) => ({
  entries: [],
  messages: [],
  tasks: [],
  agentStatus: "idle",
  buildOutput: [],
  isStreaming: false,
  abortFn: null,
  fileChangedCounter: 0,

  conversationId: null,
  conversations: [],
  tokenUsage: { ...ZERO_TOKENS },
  previewUrl: null,
  previewVersion: null,
  showNewConvWarning: false,

  loadHistory: async (projectId, conversationId?) => {
    try {
      const data = await api.getChatHistory(projectId, conversationId);
      const msgs = data.messages || [];
      set({
        conversationId: data.conversation_id,
        messages: msgs,
        entries: messagesToEntries(msgs),
        tasks: data.plan?.tasks || [],
        tokenUsage: data.token_usage || { ...ZERO_TOKENS },
      });
    } catch {
      set({ messages: [], entries: [], tasks: [] });
    }
  },

  loadConversations: async (projectId) => {
    try {
      const index = await api.listConversations(projectId);
      set({
        conversations: index.conversations || [],
        conversationId: index.active_conversation_id || get().conversationId,
      });
    } catch {
      // ignore
    }
  },

  createConversation: async (projectId) => {
    const result = await api.createConversation(projectId);
    set({
      conversationId: result.conversation_id,
      entries: [],
      messages: [],
      tasks: [],
      tokenUsage: { ...ZERO_TOKENS },
      showNewConvWarning: false,
    });
    // Reload conversation list
    const index = await api.listConversations(projectId);
    set({ conversations: index.conversations || [] });
  },

  switchConversation: async (projectId, convId) => {
    await api.activateConversation(projectId, convId);
    set({ conversationId: convId });
    await get().loadHistory(projectId, convId);
    // Reload conversation list
    const index = await api.listConversations(projectId);
    set({ conversations: index.conversations || [] });
  },

  dismissNewConvWarning: () => set({ showNewConvWarning: false }),

  sendMessage: async (projectId, message) => {
    const userMsg: Message = {
      role: "user",
      content: message,
      timestamp: new Date().toISOString(),
    };
    const userEntry: ChatEntry = {
      id: nextEntryId(),
      type: "user",
      content: message,
      timestamp: new Date().toISOString(),
    };

    set((s) => ({
      messages: [...s.messages, userMsg],
      entries: [...s.entries, userEntry],
      isStreaming: true,
      agentStatus: "thinking",
      buildOutput: [],
    }));

    const { reader, abort } = api.sendMessage(projectId, message, get().conversationId || undefined);
    set({ abortFn: abort });

    // Track the current text entry ID so text_deltas append to it
    let currentTextEntryId: string | null = null;
    let currentTextContent = "";

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        try {
          const event: SSEEvent = JSON.parse(value);

          switch (event.type) {
            case "text_delta": {
              const text = (event.payload as { text: string }).text;
              currentTextContent += text;

              set((s) => {
                const entries = [...s.entries];
                if (currentTextEntryId) {
                  // Update existing text entry
                  const idx = entries.findIndex((e) => e.id === currentTextEntryId);
                  if (idx !== -1) {
                    entries[idx] = { ...entries[idx], content: currentTextContent };
                  }
                } else {
                  // Create new text entry
                  const newId = nextEntryId();
                  currentTextEntryId = newId;
                  entries.push({
                    id: newId,
                    type: "text",
                    content: currentTextContent,
                    timestamp: new Date().toISOString(),
                  });
                }
                return { entries };
              });
              break;
            }

            case "tool_call_start": {
              const p = event.payload as { tool: string; input: Record<string, unknown> };

              // Finalize any current text entry — next text will be a new entry
              if (currentTextEntryId && currentTextContent) {
                currentTextEntryId = null;
                currentTextContent = "";
              }

              const toolEntryId = nextEntryId();
              const toolEntry: ChatEntry = {
                id: toolEntryId,
                type: "tool_use",
                timestamp: new Date().toISOString(),
                tool: {
                  name: p.tool,
                  input: p.input,
                  status: "running",
                },
              };

              set((s) => ({
                entries: [...s.entries, toolEntry],
              }));
              break;
            }

            case "tool_call_result": {
              const p = event.payload as { tool: string; success: boolean; output: string };

              set((s) => {
                const entries = [...s.entries];
                // Find the last tool_use entry for this tool that is still "running"
                for (let i = entries.length - 1; i >= 0; i--) {
                  if (
                    entries[i].type === "tool_use" &&
                    entries[i].tool?.name === p.tool &&
                    entries[i].tool?.status === "running"
                  ) {
                    entries[i] = {
                      ...entries[i],
                      tool: {
                        ...entries[i].tool!,
                        output: p.output,
                        success: p.success,
                        status: p.success ? "done" : "error",
                      },
                    };
                    break;
                  }
                }
                return { entries };
              });
              break;
            }

            case "plan_updated": {
              const p = event.payload as { tasks: Task[] };
              const doneTasks = p.tasks.filter((t) => t.status === "done").length;
              const planEntry: ChatEntry = {
                id: nextEntryId(),
                type: "plan_update",
                timestamp: new Date().toISOString(),
                tasks: p.tasks,
              };
              set((s) => ({
                entries: [...s.entries, planEntry],
                tasks: p.tasks,
                showNewConvWarning: doneTasks >= 20 ? true : s.showNewConvWarning,
              }));
              break;
            }

            case "build_output": {
              const p = event.payload as { line: string };
              set((s) => ({ buildOutput: [...s.buildOutput, p.line] }));
              break;
            }

            case "ask_user": {
              const p = event.payload as { question: string; options: string[] };

              // Finalize any current text entry
              if (currentTextEntryId && currentTextContent) {
                currentTextEntryId = null;
                currentTextContent = "";
              }

              const askEntry: ChatEntry = {
                id: nextEntryId(),
                type: "ask_user",
                timestamp: new Date().toISOString(),
                askUser: {
                  question: p.question,
                  options: p.options,
                  answered: false,
                },
              };
              set((s) => ({
                entries: [...s.entries, askEntry],
              }));
              break;
            }

            case "token_usage": {
              const p = event.payload as TokenUsage;
              set((s) => ({
                tokenUsage: {
                  prompt_tokens: s.tokenUsage.prompt_tokens + p.prompt_tokens,
                  completion_tokens: s.tokenUsage.completion_tokens + p.completion_tokens,
                  total_tokens: s.tokenUsage.total_tokens + p.total_tokens,
                },
              }));
              break;
            }

            case "preview_ready": {
              const p = event.payload as { url: string; version: string };
              set({ previewUrl: p.url, previewVersion: p.version });
              break;
            }

            case "preview_refresh": {
              const p = event.payload as { mode: string; version: string };
              set({ previewVersion: p.version });
              break;
            }

            case "heartbeat":
            case "readme_updated":
              // No action needed
              break;

            case "agent_status": {
              const p = event.payload as { status: AgentStatus };
              set({ agentStatus: p.status });
              break;
            }

            case "file_changed": {
              set((s) => ({ fileChangedCounter: s.fileChangedCounter + 1 }));
              break;
            }

            case "error": {
              const p = event.payload as { message: string };
              const errorEntry: ChatEntry = {
                id: nextEntryId(),
                type: "error",
                content: p.message,
                timestamp: new Date().toISOString(),
              };
              set((s) => ({
                entries: [...s.entries, errorEntry],
              }));
              break;
            }

            case "done": {
              // Reset text tracking for next agent turn
              currentTextEntryId = null;
              currentTextContent = "";
              break;
            }
          }
        } catch (parseErr) {
          console.error("[Chat] Parse error:", parseErr, "raw:", value);
        }
      }
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        console.error("Stream error:", err);
        // Show connection error to user with retry option
        const errorEntry: ChatEntry = {
          id: nextEntryId(),
          type: "error",
          content: "Connection lost. Please check your network and try again.",
          timestamp: new Date().toISOString(),
        };
        set((s) => ({
          entries: [...s.entries, errorEntry],
        }));
      }
    } finally {
      set({
        isStreaming: false,
        agentStatus: "idle",
        abortFn: null,
      });
    }
  },

  answerAskUser: (entryId, projectId, answer) => {
    // Mark the ask_user entry as answered
    set((s) => {
      const entries = s.entries.map((e) =>
        e.id === entryId
          ? { ...e, askUser: { ...e.askUser!, answered: true, selectedOption: answer } }
          : e
      );
      return { entries };
    });
    // Send the answer as a chat message
    get().sendMessage(projectId, answer);
  },

  abort: () => {
    const { abortFn } = get();
    if (abortFn) abortFn();
    set({ isStreaming: false, agentStatus: "idle", abortFn: null });
  },

  reset: () =>
    set({
      entries: [],
      messages: [],
      tasks: [],
      agentStatus: "idle",
      buildOutput: [],
      isStreaming: false,
      fileChangedCounter: 0,
      conversationId: null,
      conversations: [],
      tokenUsage: { ...ZERO_TOKENS },
      showNewConvWarning: false,
      previewUrl: null,
      previewVersion: null,
    }),
}));
