"""File operation tools for the ADK agent (6 tools).

These tools let the agent create, read, edit, delete, list, and search files
within a Flutter project's /mobile directory.
"""

import json
from typing import Optional

from fagent.services.file_service import FileService

# Module-level service instance (set by agent setup)
_file_svc = FileService()
_app_dir: str = ""
_on_event = None


def set_context(app_dir: str, on_event=None) -> None:
    """Configure the tools with the current project context."""
    global _app_dir, _on_event
    _app_dir = app_dir
    _on_event = on_event


def _emit(event_type: str, payload: dict) -> None:
    if _on_event:
        _on_event({"type": event_type, "payload": payload})


def create_file(path: str, content: str) -> dict:
    """Create a new file with content. Parent directories are created automatically.

    Args:
        path: Relative file path from project root.
        content: File content to write.

    Returns:
        dict with status and created file path.
    """
    _file_svc.create_file(_app_dir, path, content)
    _emit("file_changed", {"action": "create", "path": path})
    return {"status": "success", "result": f"Created file: {path}"}


def edit_file(path: str, old_string: str, new_string: str) -> dict:
    """Edit a file by replacing old_string with new_string. The old_string must exist in the file.

    Args:
        path: Relative file path.
        old_string: Exact text to find and replace.
        new_string: Replacement text.

    Returns:
        dict with status and edited file path.
    """
    _file_svc.edit_file(_app_dir, path, old_string, new_string)
    _emit("file_changed", {"action": "edit", "path": path})
    return {"status": "success", "result": f"Edited file: {path}"}


def read_file(path: str) -> dict:
    """Read the full content of a file.

    Args:
        path: Relative file path.

    Returns:
        dict with file content.
    """
    content = _file_svc.read_file(_app_dir, path)
    return {"status": "success", "result": content}


def delete_file(path: str) -> dict:
    """Delete a file from the project.

    Args:
        path: Relative file path to delete.

    Returns:
        dict with status and deleted file path.
    """
    _file_svc.delete_file(_app_dir, path)
    _emit("file_changed", {"action": "delete", "path": path})
    return {"status": "success", "result": f"Deleted file: {path}"}


def list_files(path: str = "") -> dict:
    """List all files and directories in the project as a tree.

    Args:
        path: Subdirectory to list (optional, defaults to project root).

    Returns:
        dict with file tree as JSON.
    """
    nodes = _file_svc.list_files(_app_dir, path)
    return {
        "status": "success",
        "result": json.dumps(
            [n.model_dump() for n in nodes], default=str
        ),
    }


def search_files(pattern: str, path: str = "") -> dict:
    """Search for a text pattern across project files. Returns matching lines.

    Args:
        pattern: Text or pattern to search for.
        path: Subdirectory to search in (optional).

    Returns:
        dict with search results or "No matches found."
    """
    results = _file_svc.search_files(_app_dir, pattern, path)
    if not results:
        return {"status": "success", "result": "No matches found."}
    return {
        "status": "success",
        "result": json.dumps(
            [r.model_dump() for r in results], default=str
        ),
    }
