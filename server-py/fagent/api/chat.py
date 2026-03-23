"""Chat SSE streaming endpoint - bridges ADK agent events to SSE format."""

import asyncio
import json
import logging
from datetime import datetime
from typing import AsyncGenerator, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types as genai_types

from fagent.agent import build_system_prompt
from fagent.models.schemas import (
    EventType,
    Message,
    ToolCall,
)
from fagent.services.memory_service import MemoryService
from fagent.services.project_service import ProjectService
from fagent.tools import agent_tools, file_tools, flutter_tools, preview_tools, web_tools

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/projects", tags=["chat"])

# Injected by main.py
project_svc: ProjectService | None = None
memory_svc: MemoryService | None = None
model_name: str = "gemini-2.5-flash"
docker_svc = None  # DockerService | None

# ADK session service (in-memory for now)
session_service = InMemorySessionService()


class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None


class CreateConversationRequest(BaseModel):
    title: Optional[str] = None


def _sse_data(event_type: EventType | str, payload: dict) -> str:
    """Format an SSE data line matching the Go server's format."""
    t = event_type.value if isinstance(event_type, EventType) else event_type
    event = {"type": t, "payload": payload}
    return json.dumps(event, default=str)


def _truncate(s: str, max_len: int) -> str:
    if len(s) <= max_len:
        return s
    return s[:max_len] + "..."


def _resolve_conv_id(project_id: str, conversation_id: str | None) -> str:
    """Resolve conversation ID: use provided one or fall back to active."""
    project_dir = project_svc.project_dir(project_id)
    if conversation_id:
        return conversation_id
    return memory_svc.get_active_conversation_id(project_dir)


async def _run_agent_stream(
    project_id: str, user_message: str, conv_id: str
) -> AsyncGenerator[str, None]:
    """Run the ADK agent and yield SSE events real-time."""

    project_dir = project_svc.project_dir(project_id)
    app_dir = project_svc.app_dir(project_id)

    # Load project context
    mem = memory_svc.load_memory(project_dir)
    plan = memory_svc.load_plan(project_dir, conv_id)
    conv = memory_svc.load_conversation(project_dir, conv_id)

    # Don't duplicate user message if it's already the last message
    last_msg = conv.messages[-1] if conv.messages else None
    if not (last_msg and last_msg.role == "user" and last_msg.content == user_message):
        user_msg = Message(role="user", content=user_message)
        conv.messages.append(user_msg)
        memory_svc.save_conversation(project_dir, conv_id, conv)

    # Auto-update conversation title from first user message
    index = memory_svc.load_conversation_index(project_dir)
    for cm in index.conversations:
        if cm.id == conv_id and cm.title == "New Conversation":
            cm.title = user_message[:60].strip()
            if len(user_message) > 60:
                # Truncate at word boundary
                last_space = cm.title.rfind(" ")
                if last_space > 20:
                    cm.title = cm.title[:last_space] + "..."
                else:
                    cm.title = cm.title + "..."
            memory_svc.save_conversation_index(project_dir, index)
            break

    # Async queue for tool-emitted events (thread-safe)
    tool_event_queue: asyncio.Queue = asyncio.Queue()

    def on_tool_event(event: dict) -> None:
        """Callback for tool-emitted events."""
        tool_event_queue.put_nowait(event)

    # Configure tool contexts
    file_tools.set_context(app_dir, on_tool_event)
    flutter_tools.set_context(app_dir, on_tool_event, docker_svc=docker_svc, project_id=project_id)
    preview_tools.set_context(app_dir, project_id, on_tool_event, docker_svc=docker_svc)
    agent_tools.set_context(project_dir, conv_id, on_tool_event)

    # Build system prompt with current context
    system_prompt = build_system_prompt(mem, plan)

    # Create agent
    agent = Agent(
        name="fagent",
        model=model_name,
        description="AI assistant that builds Flutter applications",
        instruction=system_prompt,
        tools=[
            flutter_tools.flutter_create,
            flutter_tools.flutter_build,
            flutter_tools.flutter_analyze,
            flutter_tools.flutter_test,
            flutter_tools.pub_get,
            flutter_tools.pub_add,
            flutter_tools.pub_remove,
            file_tools.create_file,
            file_tools.edit_file,
            file_tools.read_file,
            file_tools.delete_file,
            file_tools.list_files,
            file_tools.search_files,
            web_tools.pub_info,
            web_tools.web_fetch,
            # Preview tools (3)
            preview_tools.web_preview_start,
            preview_tools.web_preview_refresh,
            preview_tools.web_preview_status,
            agent_tools.update_plan,
            agent_tools.update_memory,
            agent_tools.update_readme,
            agent_tools.ask_user,
        ],
    )

    # Create ADK runner
    runner = Runner(
        agent=agent,
        app_name="fagent",
        session_service=session_service,
    )

    # Get or create session (per-conversation)
    session_id = f"project-{project_id}-conv-{conv_id}"
    user_id = "default-user"

    session = await session_service.get_session(
        app_name="fagent", user_id=user_id, session_id=session_id
    )
    if session is None:
        session = await session_service.create_session(
            app_name="fagent", user_id=user_id, session_id=session_id
        )

    # ── START: thinking ──
    yield _sse_data(EventType.AGENT_STATUS, {"status": "thinking"})

    user_content = genai_types.Content(
        role="user",
        parts=[genai_types.Part(text=user_message)],
    )

    # Track conversation segments in chronological order.
    # Each segment is a Message — either text-only or tool-call-only.
    # This preserves the order: text → tool → text → tool → text
    conv_segments: list[Message] = []
    current_text = ""

    def _flush_text():
        """Save accumulated text as a separate message segment."""
        nonlocal current_text
        if current_text.strip():
            conv_segments.append(Message(role="model", content=current_text))
        current_text = ""

    # ── Heartbeat: keep SSE alive during long operations ──
    heartbeat_event = asyncio.Event()

    async def _heartbeat_loop():
        """Send heartbeat every 8s to prevent browser/proxy from closing the connection."""
        while not heartbeat_event.is_set():
            await asyncio.sleep(8)
            if not heartbeat_event.is_set():
                tool_event_queue.put_nowait(
                    {"type": "heartbeat", "payload": {}}
                )

    heartbeat_task = asyncio.create_task(_heartbeat_loop())

    # ── Token tracking ──
    turn_prompt_tokens = 0
    turn_completion_tokens = 0
    turn_total_tokens = 0

    try:
        async for event in runner.run_async(
            user_id=user_id,
            session_id=session.id,
            new_message=user_content,
        ):
            # ── Accumulate token usage ──
            usage = getattr(event, "usage_metadata", None)
            if usage:
                turn_prompt_tokens += getattr(usage, "prompt_token_count", 0) or 0
                turn_completion_tokens += getattr(usage, "candidates_token_count", 0) or 0
                turn_total_tokens += getattr(usage, "total_token_count", 0) or 0

            # ── Flush queued tool events (includes heartbeats) ──
            while not tool_event_queue.empty():
                te = tool_event_queue.get_nowait()
                yield _sse_data(te["type"], te["payload"])

            # Skip events without content
            if not event.content or not event.content.parts:
                continue

            author = event.author or "unknown"
            logger.info(
                f"[SSE] event author={author} partial={event.partial} "
                f"turn_complete={event.turn_complete} "
                f"parts={len(event.content.parts)}"
            )

            for part in event.content.parts:
                # ── Text (streamed chunk or full) ──
                if part.text:
                    current_text += part.text
                    yield _sse_data(EventType.TEXT_DELTA, {"text": part.text})

                # ── Function call (agent wants to execute a tool) ──
                if part.function_call:
                    fc = part.function_call
                    args = dict(fc.args) if fc.args else {}
                    logger.info(f"[SSE] tool_call: {fc.name}({list(args.keys())})")

                    # Flush any text before this tool call as its own segment
                    _flush_text()

                    # Save tool call as its own segment
                    conv_segments.append(Message(
                        role="model",
                        content="",
                        tool_calls=[ToolCall(name=fc.name, args=args)],
                    ))

                    yield _sse_data(EventType.AGENT_STATUS, {"status": "executing"})
                    yield _sse_data(
                        EventType.TOOL_CALL_START,
                        {"tool": fc.name, "input": args},
                    )

                # ── Function response (tool finished) ──
                if part.function_response:
                    fr = part.function_response
                    result = fr.response if isinstance(fr.response, dict) else {}
                    is_error = result.get("status") == "error"
                    output = (
                        result.get("error_message")
                        or result.get("result", str(result))
                    )
                    logger.info(f"[SSE] tool_result: {fr.name} ok={not is_error}")

                    yield _sse_data(
                        EventType.TOOL_CALL_RESULT,
                        {
                            "tool": fr.name,
                            "success": not is_error,
                            "output": _truncate(str(output), 500),
                        },
                    )

                    # Flush tool events generated during execution
                    while not tool_event_queue.empty():
                        te = tool_event_queue.get_nowait()
                        yield _sse_data(te["type"], te["payload"])

                    # Back to thinking
                    yield _sse_data(EventType.AGENT_STATUS, {"status": "thinking"})

    except Exception as e:
        logger.exception("Agent error")
        yield _sse_data(EventType.ERROR, {"message": str(e)})
    finally:
        heartbeat_event.set()
        heartbeat_task.cancel()

    # ── Flush any remaining text ──
    _flush_text()

    # ── Save all segments to conversation in chronological order ──
    if conv_segments:
        conv = memory_svc.load_conversation(project_dir, conv_id)
        conv.messages.extend(conv_segments)
        memory_svc.save_conversation(project_dir, conv_id, conv)
        logger.info(
            f"[SSE] Saved {len(conv_segments)} conversation segments"
        )

    # ── Emit and persist token usage ──
    if turn_total_tokens > 0:
        yield _sse_data(EventType.TOKEN_USAGE, {
            "prompt_tokens": turn_prompt_tokens,
            "completion_tokens": turn_completion_tokens,
            "total_tokens": turn_total_tokens,
        })

        # Update cumulative token usage in conversation
        conv = memory_svc.load_conversation(project_dir, conv_id)
        conv.token_usage.prompt_tokens += turn_prompt_tokens
        conv.token_usage.completion_tokens += turn_completion_tokens
        conv.token_usage.total_tokens += turn_total_tokens
        memory_svc.save_conversation(project_dir, conv_id, conv)

        # Update index metadata
        index = memory_svc.load_conversation_index(project_dir)
        for cm in index.conversations:
            if cm.id == conv_id:
                cm.token_usage = conv.token_usage.model_copy()
                cm.message_count = len(conv.messages)
                cm.updated_at = datetime.now()
                break
        memory_svc.save_conversation_index(project_dir, index)

    # Update project timestamp
    try:
        project = project_svc.get(project_id)
        project_svc.update_meta(project)
    except Exception:
        pass

    # ── DONE ──
    yield _sse_data(EventType.AGENT_STATUS, {"status": "done"})
    yield _sse_data(EventType.DONE, {})


@router.post("/{project_id}/chat")
async def send_message(project_id: str, req: ChatRequest):
    """Handle chat message - streams SSE response."""
    try:
        project_svc.get(project_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="project not found")

    if not req.message:
        raise HTTPException(status_code=400, detail="message is required")

    conv_id = _resolve_conv_id(project_id, req.conversation_id)

    async def event_generator():
        try:
            async for data in _run_agent_stream(project_id, req.message, conv_id):
                yield {"data": data}
        except Exception as e:
            logger.exception("SSE generator error")
            yield {"data": _sse_data(EventType.ERROR, {"message": str(e)})}
            yield {"data": _sse_data(EventType.DONE, {})}

    return EventSourceResponse(
        event_generator(),
        headers={
            "Cache-Control": "no-cache, no-store",
            "X-Accel-Buffering": "no",  # Disable nginx/proxy buffering
        },
    )


@router.get("/{project_id}/history")
def get_history(
    project_id: str,
    conversation_id: Optional[str] = Query(None),
):
    """Get conversation history and plan."""
    project_dir = project_svc.project_dir(project_id)
    conv_id = _resolve_conv_id(project_id, conversation_id)

    conv = memory_svc.load_conversation(project_dir, conv_id)
    plan = memory_svc.load_plan(project_dir, conv_id)
    return {
        "conversation_id": conv_id,
        "messages": [m.model_dump(mode="json") for m in conv.messages],
        "plan": plan.model_dump(mode="json"),
        "token_usage": conv.token_usage.model_dump(),
    }


# ─── Conversation CRUD ───────────────────────────────────────────────────────


@router.get("/{project_id}/conversations")
def list_conversations(project_id: str):
    """List all conversations for a project."""
    try:
        project_svc.get(project_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="project not found")

    project_dir = project_svc.project_dir(project_id)
    index = memory_svc.load_conversation_index(project_dir)
    return index.model_dump(mode="json")


@router.post("/{project_id}/conversations")
def create_conversation(project_id: str, req: CreateConversationRequest):
    """Create a new conversation for a project."""
    try:
        project_svc.get(project_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="project not found")

    project_dir = project_svc.project_dir(project_id)
    conv_id = memory_svc.create_conversation(
        project_dir, title=req.title or "New Conversation"
    )
    return {"conversation_id": conv_id}


@router.put("/{project_id}/conversations/{conv_id}/activate")
def activate_conversation(project_id: str, conv_id: str):
    """Switch active conversation."""
    try:
        project_svc.get(project_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="project not found")

    project_dir = project_svc.project_dir(project_id)
    index = memory_svc.load_conversation_index(project_dir)

    if not any(c.id == conv_id for c in index.conversations):
        raise HTTPException(status_code=404, detail="conversation not found")

    index.active_conversation_id = conv_id
    memory_svc.save_conversation_index(project_dir, index)
    return {"status": "ok", "active_conversation_id": conv_id}
