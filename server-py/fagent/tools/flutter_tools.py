"""Flutter CLI tools for the ADK agent (7 tools).

These tools execute Flutter/Dart commands via subprocess within the
project's /mobile directory.  When Docker mode is enabled, commands are
executed inside a per-project Docker container instead.
"""

import asyncio
import subprocess
from typing import Optional

_app_dir: str = ""
_project_id: str = ""
_on_event = None
_docker_svc = None  # DockerService | None


def set_context(app_dir: str, on_event=None, docker_svc=None, project_id: str = "") -> None:
    """Configure the tools with the current project context."""
    global _app_dir, _on_event, _docker_svc, _project_id
    _app_dir = app_dir
    _on_event = on_event
    _docker_svc = docker_svc
    _project_id = project_id


def _emit(event_type: str, payload: dict) -> None:
    if _on_event:
        _on_event({"type": event_type, "payload": payload})


def _run_command(cmd: list[str], timeout: int = 300) -> tuple[str, bool]:
    """Run a command and stream output lines as build_output events.

    When Docker mode is enabled, the command runs inside the project's
    container via ``docker exec``.  Otherwise falls back to local subprocess.

    Returns (output_text, success).
    """
    if _docker_svc and _docker_svc.enabled:
        # Docker mode
        output, success = _docker_svc.exec_run(_project_id, cmd, timeout)
        for line in output.split("\n"):
            if line.strip():
                _emit("build_output", {"line": line})
        return output, success

    # Local mode (original behaviour)
    try:
        result = subprocess.run(
            cmd,
            cwd=_app_dir,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        output = (result.stdout + "\n" + result.stderr).strip()

        # Stream each output line
        for line in output.split("\n"):
            if line.strip():
                _emit("build_output", {"line": line})

        return output, result.returncode == 0

    except subprocess.TimeoutExpired:
        msg = f"command timed out after {timeout} seconds"
        _emit("build_output", {"line": msg})
        return msg, False
    except FileNotFoundError:
        msg = f"command not found: {cmd[0]}"
        return msg, False


def flutter_create(name: str, org: str = "com.example") -> dict:
    """Create a new Flutter project in the workspace.

    Args:
        name: Project name in snake_case.
        org: Organization identifier, e.g. com.example.

    Returns:
        dict with creation status and output.
    """
    output, success = _run_command(
        ["flutter", "create", "--org", org, "--project-name", name, "."]
    )
    if not success:
        return {"status": "error", "error_message": f"flutter create failed:\n{output}"}

    _emit("file_changed", {"action": "create", "path": "."})
    return {"status": "success", "result": f"Flutter project '{name}' created successfully in the project root.\nFiles are at: lib/main.dart, pubspec.yaml, etc. (use relative paths like 'lib/main.dart', NOT '{name}/lib/main.dart').\n{output}"}


def flutter_build(target: str) -> dict:
    """Build the Flutter project.

    Args:
        target: Build target - one of 'apk', 'web', or 'ios'.

    Returns:
        dict with build status and output.
    """
    output, success = _run_command(["flutter", "build", target], timeout=600)
    if not success:
        return {"status": "error", "error_message": f"Build failed:\n{output}"}
    return {"status": "success", "result": f"Build successful ({target}):\n{output}"}


def flutter_analyze() -> dict:
    """Run dart analyze to find code issues and errors.

    Returns:
        dict with analysis results.
    """
    output, success = _run_command(["dart", "analyze"], timeout=120)
    if not success:
        return {"status": "success", "result": f"Analysis found issues:\n{output}"}
    return {"status": "success", "result": f"No issues found.\n{output}"}


def flutter_test(path: str = "") -> dict:
    """Run flutter tests.

    Args:
        path: Specific test file path (optional).

    Returns:
        dict with test results.
    """
    cmd = ["flutter", "test"]
    if path:
        cmd.append(path)
    output, success = _run_command(cmd)
    if not success:
        return {"status": "success", "result": f"Tests failed:\n{output}"}
    return {"status": "success", "result": f"All tests passed.\n{output}"}


def pub_get() -> dict:
    """Run flutter pub get to fetch dependencies.

    Returns:
        dict with pub get results.
    """
    output, success = _run_command(["flutter", "pub", "get"])
    if not success:
        return {"status": "error", "error_message": f"pub get failed:\n{output}"}
    return {"status": "success", "result": f"Dependencies fetched.\n{output}"}


def pub_add(package: str, dev: bool = False) -> dict:
    """Add a package dependency to pubspec.yaml.

    Args:
        package: Package name, e.g. 'provider' or 'http:^1.0.0'.
        dev: Whether this is a dev dependency.

    Returns:
        dict with pub add results.
    """
    cmd = ["flutter", "pub", "add"]
    if dev:
        cmd.append("--dev")
    cmd.append(package)

    output, success = _run_command(cmd)
    if not success:
        return {"status": "error", "error_message": f"pub add failed:\n{output}"}
    return {"status": "success", "result": f"Added package '{package}'.\n{output}"}


def pub_remove(package: str) -> dict:
    """Remove a package dependency.

    Args:
        package: Package name to remove.

    Returns:
        dict with pub remove results.
    """
    output, success = _run_command(["flutter", "pub", "remove", package])
    if not success:
        return {"status": "error", "error_message": f"pub remove failed:\n{output}"}
    return {"status": "success", "result": f"Removed package '{package}'.\n{output}"}
