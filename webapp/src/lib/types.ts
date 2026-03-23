export interface Project {
  id: string;
  name: string;
  idea: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface FileNode {
  name: string;
  path: string;
  is_dir: boolean;
  children?: FileNode[];
}

export interface Message {
  role: "user" | "model";
  content?: string;
  tool_calls?: ToolCall[];
  timestamp: string;
}

export interface ToolCall {
  id: string;
  name: string;
  args: Record<string, unknown>;
}

// Chat entry types for Claude-like conversation UI
export type ChatEntryType = "user" | "text" | "tool_use" | "plan_update" | "ask_user" | "error";

export interface ChatEntry {
  id: string;
  type: ChatEntryType;
  timestamp: string;
  // For "user" and "text" entries
  content?: string;
  // For "tool_use" entries
  tool?: {
    name: string;
    input?: Record<string, unknown>;
    output?: string;
    success?: boolean;
    status: "running" | "done" | "error";
  };
  // For "plan_update" entries
  tasks?: Task[];
  // For "ask_user" entries
  askUser?: {
    question: string;
    options: string[];
    answered?: boolean;
    selectedOption?: string;
  };
}

export interface Task {
  id: string;
  title: string;
  status: "pending" | "in_progress" | "done";
  details?: string;
  changes?: string[];
}

export interface Plan {
  tasks: Task[];
}

export interface TokenUsage {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
}

export interface ConversationMeta {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
  token_usage: TokenUsage;
}

export interface ConversationIndex {
  active_conversation_id: string;
  conversations: ConversationMeta[];
}

export interface SSEEvent {
  type:
    | "text_delta"
    | "tool_call_start"
    | "tool_call_result"
    | "file_changed"
    | "plan_updated"
    | "build_output"
    | "agent_status"
    | "ask_user"
    | "heartbeat"
    | "memory_updated"
    | "readme_updated"
    | "token_usage"
    | "preview_ready"
    | "preview_refresh"
    | "error"
    | "done";
  payload: Record<string, unknown>;
}

export type AgentStatus = "thinking" | "executing" | "waiting" | "done" | "idle";
