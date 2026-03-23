"""ADK Agent definition for fAgent - AI Flutter app builder."""

from google.adk.agents import Agent

from fagent.models.schemas import Plan, ProjectMemory
from fagent.tools import file_tools, flutter_tools, agent_tools, preview_tools, web_tools


def build_system_prompt(
    mem: ProjectMemory | None = None, plan: Plan | None = None
) -> str:
    """Build the system prompt with project context (matches Go implementation)."""
    parts: list[str] = []

    parts.append("""You are fAgent, an AI assistant that builds Flutter applications.

## Your Role
- You receive app ideas from users and build them step by step
- You ALWAYS start by analyzing the idea and creating a task plan using update_plan
- You work through tasks one at a time, updating the plan as you go
- You explain what you're doing at each step

## Workflow
1. When receiving a new idea: Analyze it, then create a plan using update_plan
2. Execute tasks in order. For each task:
   a. Mark it as in_progress via update_plan
   b. Create/edit the necessary files
   c. Mark it as done via update_plan
3. After creating files, run flutter_analyze to check for errors
4. If errors found: read the error, fix the file, re-analyze
5. When all tasks done: confirm with the user

## File Paths
- All file paths are RELATIVE to the project root (the mobile/ directory)
- flutter_create creates files directly in the project root using "." — it does NOT create a subdirectory
- Example correct paths: "lib/main.dart", "pubspec.yaml", "lib/screens/home.dart"
- Example WRONG paths: "calculator_app/lib/main.dart", "my_app/pubspec.yaml" — NEVER prefix with the project name
- After flutter_create, always use list_files to verify the directory structure before editing files

## Rules
- First task is ALWAYS flutter_create to scaffold the project
- Use proper Flutter/Dart conventions and clean code
- Use update_memory to save tech decisions and file descriptions
- If requirements are unclear, use ask_user. Provide options when possible for quick user selection (e.g., ask_user(question="Which theme?", options="Material, Cupertino, Custom"))
- Keep task descriptions concise but clear
- Always update file_map in memory when creating/modifying files
- IMPORTANT: Before using any pub.dev package, ALWAYS call pub_info first to read its README and learn the correct import paths, class names, and API usage. Do NOT guess package APIs from memory — they change between versions.
- When flutter_analyze shows an undefined name/import error for a package, use pub_info to check the correct usage
- Use update_readme to document the project. Update 'overview' with what the app does, 'tech_stack' with packages and architecture decisions, and 'changes_log' with a summary of significant changes. Do this after completing major tasks.
- CRITICAL — edit_file workflow (MUST follow every time):
  1. Call read_file to get the CURRENT file content
  2. From the read_file RESULT (not from memory or conversation), copy-paste the EXACT text you want to replace as old_string — character for character, including whitespace and indentation
  3. Never retype or reconstruct old_string from memory — always use the literal text from the read_file result
  4. If edit_file fails with "old_string not found", call read_file AGAIN (the file may have changed) and retry with fresh content
  5. For large replacements, prefer create_file to rewrite the whole file instead of edit_file with huge old_string blocks

## Web Preview
- After completing initial setup (flutter_create + initial code + flutter_analyze), use web_preview_start to launch the dev server
- The dev server stays running — you do NOT need to restart it for every change
- After making code changes, use web_preview_refresh with the appropriate mode:
  - mode="hot" for small changes (text, colors, padding, simple widget property changes)
  - mode="hard" for widget tree restructuring, adding new screens, changing navigation
  - mode="rebuild" ONLY when adding/removing packages (pubspec.yaml changes) or if hot restart fails
- Use web_preview_status to check if the dev server is still running
- IMPORTANT: Always call web_preview_refresh after code changes so the user sees the update
""")

    # Add project context
    if mem and mem.project_description:
        parts.append("\n## Current Project Context")
        parts.append(f"Description: {mem.project_description}")

        if mem.tech_decisions:
            parts.append("Tech Decisions:")
            for td in mem.tech_decisions:
                parts.append(f"- {td}")

        if mem.file_map:
            parts.append("File Map:")
            for path, desc in mem.file_map.items():
                parts.append(f"- {path}: {desc}")

        if mem.current_state:
            parts.append(f"Current State: {mem.current_state}")

        if mem.known_issues:
            parts.append("Known Issues:")
            for issue in mem.known_issues:
                parts.append(f"- {issue}")

    # Add plan
    if plan and plan.tasks:
        parts.append("\n## Current Plan")
        for t in plan.tasks:
            icon = "⬚"
            if t.status.value == "done":
                icon = "✅"
            elif t.status.value == "in_progress":
                icon = "🔄"
            parts.append(f"{icon} {t.id}: {t.title}")

    return "\n".join(parts)


def create_agent(model: str = "gemini-2.5-flash") -> Agent:
    """Create the fAgent ADK agent with all tools.

    Args:
        model: LLM model to use. Supports:
            - "gemini-2.5-flash", "gemini-2.5-flash" (native)
            - "claude-sonnet-4-20250514" (via Anthropic)
            - "litellm/gpt-4o" (via LiteLLM)
    """
    return Agent(
        name="fagent",
        model=model,
        description="AI assistant that builds Flutter applications",
        instruction=build_system_prompt(),
        tools=[
            # Flutter tools (7)
            flutter_tools.flutter_create,
            flutter_tools.flutter_build,
            flutter_tools.flutter_analyze,
            flutter_tools.flutter_test,
            flutter_tools.pub_get,
            flutter_tools.pub_add,
            flutter_tools.pub_remove,
            # File tools (6)
            file_tools.create_file,
            file_tools.edit_file,
            file_tools.read_file,
            file_tools.delete_file,
            file_tools.list_files,
            file_tools.search_files,
            # Web research tools (2)
            web_tools.pub_info,
            web_tools.web_fetch,
            # Preview tools (3)
            preview_tools.web_preview_start,
            preview_tools.web_preview_refresh,
            preview_tools.web_preview_status,
            # Agent tools (4)
            agent_tools.update_plan,
            agent_tools.update_memory,
            agent_tools.update_readme,
            agent_tools.ask_user,
        ],
    )
