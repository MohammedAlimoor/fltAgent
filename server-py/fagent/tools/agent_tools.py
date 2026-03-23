"""Agent control tools for the ADK agent (3 tools).

These tools manage the task plan, project memory, and user interaction.
"""

import json
import os
import re
from typing import Optional

from fagent.models.schemas import Plan, Task, ProjectMemory
from fagent.services.memory_service import MemoryService

_memory_svc = MemoryService()
_project_dir: str = ""
_conv_id: str = ""
_on_event = None


def set_context(project_dir: str, conv_id: str, on_event=None) -> None:
    """Configure the tools with the current project context."""
    global _project_dir, _conv_id, _on_event
    _project_dir = project_dir
    _conv_id = conv_id
    _on_event = on_event


def _emit(event_type: str, payload: dict) -> None:
    if _on_event:
        _on_event({"type": event_type, "payload": payload})


def update_plan(tasks_json: str) -> dict:
    """Create or update the task plan. Pass a JSON string of tasks array. Example: [{"id":"1","title":"Create project","status":"pending"}]. Status values: pending, in_progress, done.

    Args:
        tasks_json: JSON string containing array of task objects with id, title, status fields.

    Returns:
        dict with plan update status.
    """
    try:
        tasks_data = json.loads(tasks_json)
    except json.JSONDecodeError as e:
        return {"status": "error", "error_message": f"invalid tasks_json: {e}"}

    tasks = [Task.model_validate(t) for t in tasks_data]
    plan = Plan(tasks=tasks)
    _memory_svc.save_plan(_project_dir, _conv_id, plan)

    _emit("plan_updated", plan.model_dump())
    return {"status": "success", "result": f"Plan updated: {len(tasks)} tasks"}


def update_memory(key: str, value: str, extra: str = "") -> dict:
    """Save important context to project memory. Use this to remember tech decisions, file descriptions, current state, and known issues.

    Args:
        key: What to update - one of 'description', 'tech_decision', 'file_map', 'current_state', 'known_issue', 'user_preference'.
        value: The value to save.
        extra: Extra info - for file_map this is the file path; for user_preference this is the preference key.

    Returns:
        dict with memory update status.
    """
    mem = _memory_svc.load_memory(_project_dir)

    if key == "description":
        mem.project_description = value
    elif key == "tech_decision":
        mem.tech_decisions.append(value)
    elif key == "file_map":
        if extra:
            mem.file_map[extra] = value
    elif key == "current_state":
        mem.current_state = value
    elif key == "known_issue":
        mem.known_issues.append(value)
    elif key == "user_preference":
        if extra:
            mem.user_preferences[extra] = value
    else:
        return {"status": "error", "error_message": f"unknown memory key: {key}"}

    _memory_svc.save_memory(_project_dir, mem)
    _emit("memory_updated", {"key": key, "value": value})
    return {"status": "success", "result": f"Memory updated: {key}"}


def ask_user(question: str, options: str = "") -> dict:
    """Ask the user a clarifying question. Use when requirements are ambiguous or you need the user to make a decision.
    You can provide selectable options so the user can quickly pick one.

    Args:
        question: The question to ask.
        options: Optional comma-separated list of choices for the user to pick from. Example: "Option A, Option B, Option C". Leave empty for free-text input.

    Returns:
        dict with waiting status and the question.
    """
    options_list = [o.strip() for o in options.split(",") if o.strip()] if options else []
    _emit("ask_user", {"question": question, "options": options_list})
    _emit("agent_status", {"status": "waiting"})
    return {"status": "success", "result": f"[WAITING_FOR_USER] {question}"}


def update_readme(section: str, content: str) -> dict:
    """Update a section of the project README.md. Use this to document what you're building,
    tech decisions, setup instructions, and a log of changes.

    Args:
        section: Section to update - one of 'overview', 'tech_stack', 'setup', 'changes_log',
                 or a custom section name.
        content: The markdown content for this section. This REPLACES the section content.

    Returns:
        dict with update status.
    """
    readme_path = os.path.join(_project_dir, "README.md")

    try:
        with open(readme_path, "r", encoding="utf-8") as f:
            readme = f.read()
    except FileNotFoundError:
        readme = "# Project\n"

    section_headers = {
        "overview": "## Overview",
        "tech_stack": "## Tech Stack",
        "setup": "## Setup",
        "changes_log": "## Changes Log",
    }

    header = section_headers.get(section, f"## {section.replace('_', ' ').title()}")

    # Find and replace the section, or append it
    pattern = re.escape(header) + r"\n(.*?)(?=\n## |\Z)"
    match = re.search(pattern, readme, re.DOTALL)

    if match:
        new_section = f"{header}\n\n{content}\n"
        readme = readme[:match.start()] + new_section + readme[match.end():]
    else:
        readme = readme.rstrip() + f"\n\n{header}\n\n{content}\n"

    with open(readme_path, "w", encoding="utf-8") as f:
        f.write(readme)

    _emit("readme_updated", {"section": section})
    return {"status": "success", "result": f"README section '{section}' updated"}
