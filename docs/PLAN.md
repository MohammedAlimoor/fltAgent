# fAgent - AI Flutter App Builder Platform

## Vision
An AI-powered **Flutter** app builder where users describe an app idea in natural language, and an AI agent (powered by **Gemini**) builds it incrementally through a live, interactive conversation. The agent analyzes the idea, creates a plan, scaffolds the Flutter project, writes code file by file, builds, fixes errors — all visible to the user in real-time.

---

## Core User Flow

```
1. IDEA        → User describes app: "I want a todo app with categories"

2. ANALYSIS    → Agent analyzes: identifies features, screens, data models
                  Agent responds: "Here's what I understand..."

3. TASK PLAN   → Agent creates tasks:
                  ✓ 1. Create Flutter project
                  → 2. Setup data models (Todo, Category)
                  ○ 3. Create TodoListScreen
                  ○ 4. Create AddTodoScreen
                  ○ 5. Add category filtering
                  ○ 6. Build & test

4. EXECUTION   → Agent works through tasks one by one:
                  - Creates project via MCP tool
                  - Writes files, shows progress
                  - Builds, catches errors, fixes them
                  - Updates task status in real-time

5. CONTINUE    → User can:
                  - Return to project later and continue
                  - Ask for new features: "Add dark mode"
                  - Agent sees full context (memory) and continues
```

---

## Core User Experience

```
┌──────────────────────────────┬─────────────────────────────────┐
│                              │                                 │
│   File Explorer (tree)       │   Chat / Agent Activity         │
│                              │                                 │
│   my_todo_app/               │   Agent: I'll analyze your idea │
│   ├── lib/                   │                                 │
│   │   ├── main.dart          │   📋 Plan:                      │
│   │   ├── models/            │   ✅ Create Flutter project     │
│   │   │   ├── todo.dart      │   🔄 Setup data models          │
│   │   │   └── category.dart  │   ⬚ Create TodoListScreen      │
│   │   ├── screens/           │   ⬚ Create AddTodoScreen       │
│   │   │   ├── todo_list.dart │   ⬚ Add category filtering     │
│   │   │   └── add_todo.dart  │                                 │
│   │   └── widgets/           │   [Creating todo.dart...]       │
│   ├── pubspec.yaml           │                                 │
│   └── ...                    │   User: Make it dark mode       │
│                              │   Agent: Sure! Adding task...   │
│   ┌─── File Editor ────────┐ │                                 │
│   │ (Monaco Editor)        │ │   [Send message...]             │
│   │ // user can edit here  │ │                                 │
│   └────────────────────────┘ │                                 │
└──────────────────────────────┴─────────────────────────────────┘
```

**Key Interactions:**
- User sends app idea → Agent analyzes → creates task plan
- Agent executes tasks one by one, streaming progress to UI
- User can interrupt, ask questions, or change direction mid-build
- User can manually edit files (agent sees changes via memory)
- Agent builds, shows errors, auto-fixes, rebuilds
- User can leave and return — agent remembers full context

---

## Architecture Overview

```
┌─────────────┐       SSE (streaming)       ┌──────────────────┐
│             │  ◄──────────────────────────  │                  │
│   Web App   │       REST API               │   Go Server      │
│  (Next.js)  │  ◄──────────────────────────► │   (Backend)      │
│             │                               │                  │
└─────────────┘                               └───────┬──────────┘
                                                      │
                                              ┌───────┴──────────┐
                                              │                  │
                                         Gemini API        MCP Tools
                                      (function calling)   (built-in)
                                              │                  │
                                              │   Tool Calls     │
                                              └────────┬─────────┘
                                                       │
                                    ┌──────────────────┼──────────────────┐
                                    │                  │                  │
                              Flutter MCP        File MCP         Agent MCP
                              Tools              Tools            Tools
                              │                  │                │
                              ├─ flutter_create  ├─ create_file   ├─ update_plan
                              ├─ flutter_build   ├─ edit_file     ├─ ask_user
                              ├─ flutter_run     ├─ read_file     ├─ update_memory
                              ├─ flutter_test    ├─ delete_file   └─ get_context
                              ├─ flutter_analyze ├─ list_files
                              ├─ pub_get         └─ search_files
                              ├─ pub_add
                              └─ pub_remove
```

---

## Component Breakdown

### 1. Web App (Next.js + TypeScript)

#### Pages
- `/` — Dashboard: list of user projects, "New Project" button
- `/project/[id]` — Workspace: file explorer + chat + editor

#### Dashboard (Home Page)
| Element | Description |
|---------|-------------|
| Project cards | Shows project name, last message, status, last updated |
| New Project button | Opens chat with empty state, user types idea |
| Resume project | Click card → opens workspace with full history |
| Delete project | Remove project and all files |

#### Workspace Components
| Component | Description |
|-----------|-------------|
| `FileExplorer` | Tree view of Flutter project files |
| `FileEditor` | Monaco Editor — user can view and edit any file |
| `ChatPanel` | Message list + input. Shows agent text responses |
| `AgentActivity` | Real-time: "Creating main.dart...", "Running flutter build..." |
| `TaskPlan` | Visual checklist: ✅ done, 🔄 in progress, ⬚ pending |
| `Terminal` | Build output, flutter analyze output, errors |
| `DiffView` | Shows what agent changed in a file (optional) |

#### State Management (Zustand)
- `projectStore` — current project, files tree, active file
- `chatStore` — messages, streaming state, input
- `agentStore` — plan/tasks, agent status, current tool action

---

### 2. Go Server (Backend)

#### API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| **Projects** | | |
| POST | `/api/projects` | Create new project (from idea text) |
| GET | `/api/projects` | List all projects |
| GET | `/api/projects/{id}` | Get project details + metadata |
| DELETE | `/api/projects/{id}` | Delete project |
| **Chat** | | |
| POST | `/api/projects/{id}/chat` | Send message → SSE stream response |
| GET | `/api/projects/{id}/history` | Get conversation history |
| **Files** | | |
| GET | `/api/projects/{id}/files` | List project file tree |
| GET | `/api/projects/{id}/files/*path` | Read file content |
| PUT | `/api/projects/{id}/files/*path` | User manually edits a file |

#### Internal Services

| Service | Responsibility |
|---------|---------------|
| `ProjectService` | Project CRUD, directory management |
| `AgentService` | Core agent loop — Gemini calls + tool execution |
| `GeminiClient` | Gemini API client with streaming + function calling |
| `MCPExecutor` | Routes tool calls to the right handler |
| `FlutterTools` | Flutter/Dart CLI operations (create, build, pub, analyze) |
| `FileTools` | Sandboxed file CRUD operations |
| `MemoryService` | Conversation + codebase memory management |
| `PlanService` | Task plan CRUD + status tracking |

---

### 3. MCP Tools (Built into Go Server)

All tools are implemented as Go functions. Gemini sees them as function declarations. When Gemini calls a function, the Go server executes it and returns the result.

#### Flutter Tools (all Flutter/Dart operations go through MCP)

```yaml
flutter_create:
  description: "Create a new Flutter project"
  params:
    name: "string - project name (snake_case)"
    org: "string - organization (com.example)"
    platforms: "string[] - [android, ios, web]"
  action: Runs `flutter create` in project directory

flutter_build:
  description: "Build the Flutter project"
  params:
    target: "string - apk|web|ios"
  action: Runs `flutter build`, returns output + errors

flutter_run:
  description: "Run flutter app (for web preview)"
  params:
    device: "string - chrome|web-server"
  action: Starts flutter run, streams output

flutter_analyze:
  description: "Run dart analyze to find code issues"
  params: none
  action: Runs `dart analyze`, returns warnings/errors

flutter_test:
  description: "Run flutter tests"
  params:
    path: "string (optional) - specific test file"
  action: Runs `flutter test`

pub_get:
  description: "Run flutter pub get"
  action: Runs `flutter pub get`

pub_add:
  description: "Add a package dependency"
  params:
    package: "string - package name"
    dev: "bool - is dev dependency"
  action: Runs `flutter pub add <package>`

pub_remove:
  description: "Remove a package dependency"
  params:
    package: "string - package name"
  action: Runs `flutter pub remove <package>`
```

#### File Tools

```yaml
create_file:
  description: "Create a new file with content"
  params: { path: "string", content: "string" }

edit_file:
  description: "Replace text in a file"
  params: { path: "string", old_string: "string", new_string: "string" }

read_file:
  description: "Read file content"
  params: { path: "string" }

delete_file:
  description: "Delete a file"
  params: { path: "string" }

list_files:
  description: "List files in directory (tree)"
  params: { path: "string (optional)" }

search_files:
  description: "Search for text pattern in project files"
  params: { pattern: "string", path: "string (optional)" }
```

#### Agent/Plan Tools

```yaml
update_plan:
  description: "Create or update the task plan with statuses"
  params:
    tasks:
      - id: "string"
        title: "string"
        status: "pending | in_progress | done"
        details: "string (optional)"

ask_user:
  description: "Ask the user a clarifying question"
  params: { question: "string", options: "string[] (optional)" }

update_memory:
  description: "Save important context to project memory"
  params:
    key: "string - what this memory is about"
    value: "string - the information to remember"

get_context:
  description: "Get current project context (memory + file summary)"
  params: none
  returns: Full memory dump + file tree + recent changes
```

---

### 4. Memory System

The agent needs to remember context across conversations. Two types of memory:

#### A. Conversation Memory
```json
// .fagent/conversation.json
{
  "messages": [
    { "role": "user", "content": "I want a todo app with categories" },
    { "role": "assistant", "content": "I'll create a Flutter todo app..." },
    { "role": "assistant", "tool_calls": [...] },
    ...
  ],
  "summary": "Building a todo app with categories, dark mode, local storage. User prefers Material 3 design."
}
```

- Full message history stored on disk
- When conversation gets long → auto-summarize older messages
- Summary is always included in context window
- Recent N messages sent in full

#### B. Project Memory (Codebase Awareness)
```json
// .fagent/memory.json
{
  "project_description": "A todo app with categories and dark mode",
  "tech_decisions": [
    "Using sqflite for local storage",
    "Material 3 with dark/light theme",
    "BLoC pattern for state management"
  ],
  "file_map": {
    "lib/main.dart": "App entry point, MaterialApp with theme",
    "lib/models/todo.dart": "Todo model with id, title, done, categoryId",
    "lib/models/category.dart": "Category model with id, name, color",
    "lib/screens/todo_list.dart": "Main screen, lists todos filtered by category",
    "lib/bloc/todo_bloc.dart": "BLoC for todo CRUD operations"
  },
  "current_state": "Basic CRUD working. Need to add category filtering UI.",
  "known_issues": [
    "Category color picker not implemented yet"
  ],
  "user_preferences": {
    "design": "Material 3, rounded corners",
    "state_management": "BLoC"
  }
}
```

- Agent updates memory after significant changes (via `update_memory` tool)
- `file_map` gives agent quick overview without reading every file
- `get_context` tool returns this memory + current file tree
- When user returns to continue, agent reads memory first

#### Memory Flow
```
User sends message
    │
    ▼
Server loads:
  ├─ memory.json (project context)
  ├─ conversation.json (recent messages + summary)
  └─ plan.json (current tasks)
    │
    ▼
Builds system prompt + context:
  "You are building: {project_description}
   Tech: {tech_decisions}
   Files: {file_map}
   Current state: {current_state}
   Plan: {tasks with statuses}

   Recent conversation:
   {recent messages}"
    │
    ▼
Sends to Gemini with tools
```

---

### 5. Task Plan System

The plan is visible to both the agent and user. Shows progress clearly.

```json
// .fagent/plan.json
{
  "tasks": [
    { "id": "1", "title": "Create Flutter project", "status": "done", "changes": ["pubspec.yaml", "lib/main.dart"] },
    { "id": "2", "title": "Create data models", "status": "done", "changes": ["lib/models/todo.dart", "lib/models/category.dart"] },
    { "id": "3", "title": "Create TodoListScreen", "status": "in_progress", "changes": [] },
    { "id": "4", "title": "Create AddTodoScreen", "status": "pending", "changes": [] },
    { "id": "5", "title": "Add category filtering", "status": "pending", "changes": [] },
    { "id": "6", "title": "Build & test", "status": "pending", "changes": [] }
  ]
}
```

**Frontend display:**
- ✅ Done tasks show which files were created/changed
- 🔄 Current task is highlighted with agent activity
- ⬚ Pending tasks are grayed out
- User can see total progress (e.g., "3/6 tasks complete")

**Agent updates plan via `update_plan` tool:**
- Mark task done when finished
- Move next task to in_progress
- Can add new tasks if user requests new features
- Can reorder or modify pending tasks

---

### 6. Project Storage

```
/data/projects/
  └── {project-id}/
      ├── .fagent/
      │   ├── meta.json            # { name, created, updated, status }
      │   ├── conversation.json    # Chat history + summary
      │   ├── memory.json          # Project context memory
      │   └── plan.json            # Task plan with statuses
      └── app/                     # Actual Flutter project
          ├── lib/
          │   ├── main.dart
          │   └── ...
          ├── pubspec.yaml
          ├── test/
          └── ...
```

---

## SSE Event Protocol

Events streamed from server to frontend during agent execution:

| Event Type | Payload | UI Update |
|------------|---------|-----------|
| `text_delta` | `{ "text": "chunk" }` | Append to chat message |
| `tool_call_start` | `{ "tool": "flutter_create", "input": {...} }` | Show in AgentActivity |
| `tool_call_result` | `{ "tool": "flutter_create", "success": true, "output": "..." }` | Update AgentActivity |
| `file_changed` | `{ "action": "create", "path": "lib/main.dart" }` | Update FileExplorer |
| `plan_updated` | `{ "tasks": [...] }` | Update TaskPlan |
| `build_output` | `{ "line": "..." }` | Append to Terminal |
| `agent_status` | `{ "status": "thinking|executing|waiting|done" }` | Update status indicator |
| `memory_updated` | `{ "key": "...", "value": "..." }` | (internal) |
| `error` | `{ "message": "..." }` | Show error toast |
| `done` | `{}` | Re-enable chat input |

---

## Agent Loop (Detailed)

```
User sends message (or first idea)
    │
    ▼
┌─ Server receives POST /api/projects/{id}/chat ──────────────────┐
│                                                                   │
│  1. Load project context:                                        │
│     - memory.json → project description, tech, file map          │
│     - conversation.json → summary + recent messages              │
│     - plan.json → current tasks                                  │
│                                                                   │
│  2. Build Gemini request:                                        │
│     - System prompt (role + instructions)                        │
│     - Context (memory + plan)                                    │
│     - Conversation (summary + recent + new message)              │
│     - Tool declarations (flutter + file + agent tools)           │
│                                                                   │
│  3. Call Gemini API (streaming):                                 │
│     │                                                             │
│     ├─► Text response → SSE text_delta → chat UI                 │
│     │                                                             │
│     ├─► Function call → SSE tool_call_start                      │
│     │   │                                                         │
│     │   ├─ Execute tool (MCPExecutor)                            │
│     │   ├─ SSE tool_call_result                                  │
│     │   ├─ SSE file_changed / plan_updated (if applicable)       │
│     │   └─ Feed result back to Gemini                            │
│     │                                                             │
│     └─► Loop until Gemini stops calling functions                │
│                                                                   │
│  4. Save updated state:                                          │
│     - Append messages to conversation.json                       │
│     - Update memory.json if agent called update_memory           │
│     - Update plan.json if agent called update_plan               │
│                                                                   │
│  5. SSE done event                                               │
└──────────────────────────────────────────────────────────────────┘
```

---

## System Prompt Strategy

```
You are fAgent, an AI assistant that builds Flutter applications.

## Your Role
- You receive app ideas from users and build them step by step
- You ALWAYS start by analyzing the idea and creating a task plan
- You work through tasks one at a time, updating the plan as you go
- You explain what you're doing at each step

## Workflow
1. When receiving a new idea: Analyze it, identify features/screens/models, then create a plan using update_plan
2. Execute tasks in order. For each task:
   a. Mark it as in_progress via update_plan
   b. Create/edit the necessary files
   c. Explain what you created and why
   d. Mark it as done via update_plan
3. After creating files, run flutter_analyze to check for errors
4. If errors found: read the error, fix the file, re-analyze
5. When all tasks done: run flutter_build to verify everything works

## Rules
- Always use Flutter best practices and clean architecture
- Create well-structured, readable code with proper imports
- Use update_memory to save important decisions and file descriptions
- If requirements are unclear, use ask_user to clarify
- When user returns to continue, read context via get_context first
- Update file_map in memory whenever you create or significantly modify a file
- Keep task descriptions concise but clear

## Current Project Context
{memory}

## Current Plan
{plan}
```

---

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Frontend | Next.js 15, TypeScript, Tailwind CSS, Zustand |
| Editor | Monaco Editor (@monaco-editor/react) |
| Backend | Go (stdlib net/http, Go 1.22+ routing) |
| AI | **Gemini API** (Google) with function calling |
| Storage | Filesystem (projects on disk, JSON metadata) |
| Streaming | SSE (Server-Sent Events) |
| Target Apps | Flutter / Dart |

---

## Development Phases

### Phase 1: Foundation (MVP)
- [ ] Go server: HTTP routing + CORS middleware
- [ ] Project service: create, list, get, delete projects
- [ ] File service: CRUD files on disk (sandboxed to project dir)
- [ ] Gemini client: streaming + function calling support
- [ ] MCP tool definitions: all Flutter + File + Agent tools
- [ ] MCP executor: routes function calls to handlers
- [ ] Agent loop: message → Gemini → function calls → loop → done
- [ ] Memory service: load/save conversation, memory, plan
- [ ] SSE streaming: events from server to frontend
- [ ] Next.js app: dashboard page (list projects, create new)
- [ ] Workspace page: split layout (files + chat)
- [ ] Chat panel: send messages, show streaming responses
- [ ] File explorer: tree view from API
- [ ] Monaco editor: view/edit files

### Phase 2: Core Experience
- [ ] Task plan UI: visual checklist with progress
- [ ] Agent activity panel: shows current tool execution
- [ ] Real-time file tree updates via SSE
- [ ] User manual file edits → synced to server
- [ ] User interruption: send message while agent is working
- [ ] Terminal panel: build output, flutter analyze output
- [ ] Conversation persistence: resume where you left off
- [ ] Memory system: agent remembers context across sessions
- [ ] System prompt tuning for best Flutter code output

### Phase 3: Polish
- [ ] Error auto-fix flow: analyze → find error → fix → rebuild
- [ ] File diff view: show what agent changed
- [ ] Multiple file tabs
- [ ] Live web preview (flutter web)
- [ ] Project templates (starter apps)
- [ ] Conversation summary (auto-compress long history)
- [ ] Better code search in editor

### Phase 4: Production
- [ ] User authentication
- [ ] Rate limiting + cost tracking (Gemini tokens)
- [ ] Docker sandboxing for flutter commands
- [ ] Multi-user support
- [ ] Project sharing
- [ ] Deployment (build APK/web and download)

---

## File Structure (Planned)

```
fagent/
├── server/
│   ├── main.go
│   ├── go.mod
│   └── internal/
│       ├── handler/
│       │   ├── project.go       # Project CRUD endpoints
│       │   ├── chat.go          # Chat SSE endpoint
│       │   ├── files.go         # File read/write endpoints
│       │   └── middleware.go    # CORS, logging
│       ├── service/
│       │   ├── project.go       # Project directory management
│       │   ├── agent.go         # Agent loop (Gemini + tools)
│       │   ├── gemini.go        # Gemini API client
│       │   ├── memory.go        # Memory load/save/update
│       │   ├── plan.go          # Plan CRUD + status
│       │   └── tools/
│       │       ├── executor.go  # MCP tool router
│       │       ├── flutter.go   # Flutter CLI tools
│       │       ├── files.go     # File CRUD tools
│       │       └── agent.go     # Plan + memory + ask tools
│       └── model/
│           ├── project.go       # Project, FileNode
│           ├── chat.go          # Message, Conversation
│           ├── tools.go         # ToolDef, ToolCall, ToolResult
│           ├── memory.go        # ProjectMemory
│           ├── plan.go          # Plan, Task
│           └── events.go        # SSE event types
├── webapp/
│   ├── package.json
│   ├── next.config.ts
│   ├── tailwind.config.ts
│   └── src/
│       ├── app/
│       │   ├── layout.tsx
│       │   ├── page.tsx                 # Dashboard (project list)
│       │   └── project/
│       │       └── [id]/
│       │           └── page.tsx         # Workspace
│       ├── components/
│       │   ├── dashboard/
│       │   │   ├── ProjectCard.tsx
│       │   │   └── NewProjectButton.tsx
│       │   ├── workspace/
│       │   │   └── WorkspaceLayout.tsx  # Split pane layout
│       │   ├── files/
│       │   │   ├── FileExplorer.tsx
│       │   │   └── FileEditor.tsx
│       │   ├── chat/
│       │   │   ├── ChatPanel.tsx
│       │   │   ├── MessageList.tsx
│       │   │   ├── MessageInput.tsx
│       │   │   └── AgentActivity.tsx
│       │   ├── plan/
│       │   │   └── TaskPlan.tsx
│       │   └── terminal/
│       │       └── TerminalPanel.tsx
│       ├── stores/
│       │   ├── projectStore.ts
│       │   ├── chatStore.ts
│       │   └── agentStore.ts
│       ├── lib/
│       │   ├── api.ts                   # REST client
│       │   ├── sse.ts                   # SSE handler
│       │   └── types.ts                 # Shared types
│       └── hooks/
│           ├── useSSE.ts
│           ├── useProject.ts
│           └── useChat.ts
└── docs/
    └── PLAN.md
```

---

## Next Steps (Start Here)

1. `go mod init` + basic HTTP server with CORS
2. `npx create-next-app` + Tailwind setup
3. Project CRUD (server + frontend dashboard)
4. Gemini API client with function calling
5. MCP tool definitions + executor
6. Agent loop (the core!)
7. SSE streaming to frontend
8. Chat UI + file explorer + editor
9. Memory system
10. First end-to-end demo: idea → plan → flutter project → files
