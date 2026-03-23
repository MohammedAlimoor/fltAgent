"""Pydantic models matching the Go server's data structures."""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# ─── Project ─────────────────────────────────────────────────────────────────


class Project(BaseModel):
    id: str
    name: str
    idea: str
    status: str = "active"
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


# ─── Plan ────────────────────────────────────────────────────────────────────


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    DONE = "done"


class Task(BaseModel):
    id: str
    title: str
    status: TaskStatus = TaskStatus.PENDING
    details: Optional[str] = None
    changes: Optional[list[str]] = None


class Plan(BaseModel):
    tasks: list[Task] = Field(default_factory=list)


# ─── Memory ──────────────────────────────────────────────────────────────────


class ProjectMemory(BaseModel):
    project_description: str = ""
    tech_decisions: list[str] = Field(default_factory=list)
    file_map: dict[str, str] = Field(default_factory=dict)
    current_state: str = ""
    known_issues: list[str] = Field(default_factory=list)
    user_preferences: dict[str, str] = Field(default_factory=dict)


# ─── Token Usage ──────────────────────────────────────────────────────────────


class TokenUsage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


# ─── Chat ────────────────────────────────────────────────────────────────────


class ToolCall(BaseModel):
    name: str
    args: dict = Field(default_factory=dict)


class FunctionResult(BaseModel):
    name: str
    result: str


class Message(BaseModel):
    role: str  # "user" or "model"
    content: str = ""
    tool_calls: list[ToolCall] = Field(default_factory=list)
    function_results: list[FunctionResult] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=datetime.now)


class Conversation(BaseModel):
    messages: list[Message] = Field(default_factory=list)
    summary: str = ""
    token_usage: TokenUsage = Field(default_factory=TokenUsage)


# ─── Conversations Index ─────────────────────────────────────────────────────


class ConversationMeta(BaseModel):
    id: str
    title: str = "New Conversation"
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    message_count: int = 0
    token_usage: TokenUsage = Field(default_factory=TokenUsage)


class ConversationIndex(BaseModel):
    active_conversation_id: str = ""
    conversations: list[ConversationMeta] = Field(default_factory=list)


# ─── File Tree ───────────────────────────────────────────────────────────────


class FileNode(BaseModel):
    name: str
    path: str
    is_dir: bool
    children: Optional[list["FileNode"]] = None


class SearchResult(BaseModel):
    file: str
    line: int
    text: str


# ─── SSE Events ──────────────────────────────────────────────────────────────


class EventType(str, Enum):
    TEXT_DELTA = "text_delta"
    TOOL_CALL_START = "tool_call_start"
    TOOL_CALL_RESULT = "tool_call_result"
    FILE_CHANGED = "file_changed"
    PLAN_UPDATED = "plan_updated"
    BUILD_OUTPUT = "build_output"
    AGENT_STATUS = "agent_status"
    ASK_USER = "ask_user"
    MEMORY_UPDATED = "memory_updated"
    README_UPDATED = "readme_updated"
    TOKEN_USAGE = "token_usage"
    PREVIEW_READY = "preview_ready"
    PREVIEW_REFRESH = "preview_refresh"
    ERROR = "error"
    DONE = "done"


class AgentStatusValue(str, Enum):
    THINKING = "thinking"
    EXECUTING = "executing"
    WAITING = "waiting"
    DONE = "done"


class SSEEvent(BaseModel):
    type: EventType
    payload: dict = Field(default_factory=dict)
