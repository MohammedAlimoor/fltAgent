import { Project, FileNode, Message, Plan, TokenUsage, ConversationIndex } from "./types";

const BASE = "/api";
// SSE streams go directly to the backend to avoid Next.js proxy buffering
const STREAM_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

async function fetchJSON<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${url}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ error: res.statusText }));
    throw new Error(err.error || "Request failed");
  }
  return res.json();
}

// Projects
export async function createProject(name: string, idea: string): Promise<Project> {
  return fetchJSON("/projects", {
    method: "POST",
    body: JSON.stringify({ name, idea }),
  });
}

export async function listProjects(): Promise<Project[]> {
  return fetchJSON("/projects");
}

export async function getProject(id: string): Promise<Project> {
  return fetchJSON(`/projects/${id}`);
}

export async function deleteProject(id: string): Promise<void> {
  await fetchJSON(`/projects/${id}`, { method: "DELETE" });
}

export async function getReadme(projectId: string): Promise<{ content: string }> {
  return fetchJSON(`/projects/${projectId}/readme`);
}

// Files
export async function listFiles(projectId: string): Promise<FileNode[]> {
  return fetchJSON(`/projects/${projectId}/files`);
}

export async function readFile(projectId: string, path: string): Promise<{ path: string; content: string }> {
  return fetchJSON(`/projects/${projectId}/files/${path}`);
}

export async function updateFile(projectId: string, path: string, content: string): Promise<void> {
  await fetchJSON(`/projects/${projectId}/files/${path}`, {
    method: "PUT",
    body: JSON.stringify({ content }),
  });
}

// Chat
export async function getChatHistory(
  projectId: string,
  conversationId?: string
): Promise<{ conversation_id: string; messages: Message[]; plan: Plan; token_usage: TokenUsage }> {
  const qs = conversationId ? `?conversation_id=${conversationId}` : "";
  return fetchJSON(`/projects/${projectId}/history${qs}`);
}

// Conversations
export async function listConversations(projectId: string): Promise<ConversationIndex> {
  return fetchJSON(`/projects/${projectId}/conversations`);
}

export async function createConversation(
  projectId: string,
  title?: string
): Promise<{ conversation_id: string }> {
  return fetchJSON(`/projects/${projectId}/conversations`, {
    method: "POST",
    body: JSON.stringify({ title }),
  });
}

export async function activateConversation(projectId: string, convId: string): Promise<void> {
  await fetchJSON(`/projects/${projectId}/conversations/${convId}/activate`, {
    method: "PUT",
  });
}

// Preview
export async function getPreviewStatus(projectId: string): Promise<{ is_running: boolean; preview_url: string | null }> {
  return fetchJSON(`/projects/${projectId}/preview-status`);
}

export async function startPreview(projectId: string): Promise<{ status: string; preview_url: string; version: string }> {
  return fetchJSON(`/projects/${projectId}/preview-start`, { method: "POST" });
}

// SSE chat — returns an EventSource-like reader
export function sendMessage(
  projectId: string,
  message: string,
  conversationId?: string
): { reader: ReadableStreamDefaultReader<string>; abort: () => void } {
  const controller = new AbortController();

  const fetchPromise = fetch(`${STREAM_BASE}/projects/${projectId}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, conversation_id: conversationId }),
    signal: controller.signal,
  });

  let readerInstance: ReadableStreamDefaultReader<string> | null = null;

  const stream = new ReadableStream<string>({
    async start(ctrl) {
      try {
        const res = await fetchPromise;
        if (!res.ok) {
          const errText = await res.text().catch(() => res.statusText);
          console.error("[SSE] Response not OK:", res.status, errText);
          ctrl.enqueue(JSON.stringify({ type: "error", payload: { message: `HTTP ${res.status}: ${errText}` } }));
          ctrl.close();
          return;
        }
        if (!res.body) {
          console.error("[SSE] No response body");
          ctrl.close();
          return;
        }
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          buffer = lines.pop() || "";

          for (const line of lines) {
            if (line.startsWith("data: ")) {
              ctrl.enqueue(line.slice(6));
            }
          }
        }
        // Flush remaining buffer
        if (buffer.startsWith("data: ")) {
          ctrl.enqueue(buffer.slice(6));
        }
        ctrl.close();
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          console.error("[SSE] Stream error:", err);
          ctrl.error(err);
        } else {
          ctrl.close();
        }
      }
    },
  });

  readerInstance = stream.getReader();

  return {
    reader: readerInstance,
    abort: () => controller.abort(),
  };
}
