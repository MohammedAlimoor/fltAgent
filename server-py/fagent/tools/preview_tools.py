"""Web preview tools for the ADK agent (3 tools).

These tools manage a persistent Flutter dev server process for live web preview.
The dev server supports hot restart via stdin keystroke, enabling near-instant
iteration without a full rebuild each time.

When Docker mode is enabled, the dev server runs inside the project's Docker
container with port forwarding to the host.
"""

import atexit
import logging
import subprocess
import threading
import time

logger = logging.getLogger(__name__)

_app_dir: str = ""
_project_id: str = ""
_on_event = None
_docker_svc = None  # DockerService | None

# Module-level process registry (survives across agent turns)
# Values can be subprocess.Popen or DockerProcess
_preview_processes: dict = {}
_preview_ports: dict[str, int] = {}
_preview_ready: dict[str, bool] = {}
_stdout_threads: dict[str, threading.Thread] = {}

# Port range for dev servers
_PORT_BASE = 9100
_PORT_RANGE = 900  # 9100–9999


def set_context(app_dir: str, project_id: str, on_event=None, docker_svc=None) -> None:
    """Configure the tools with the current project context."""
    global _app_dir, _project_id, _on_event, _docker_svc
    _app_dir = app_dir
    _project_id = project_id
    _on_event = on_event
    _docker_svc = docker_svc


def _emit(event_type: str, payload: dict) -> None:
    if _on_event:
        _on_event({"type": event_type, "payload": payload})


# ── Port allocation ──────────────────────────────────────────────────────────


def _allocate_port(project_id: str) -> int:
    """Deterministic port from project_id hash, within range 9100-9999."""
    h = hash(project_id) % _PORT_RANGE
    return _PORT_BASE + abs(h)


# ── Background stdout reader ────────────────────────────────────────────────


def _read_output(project_id: str, process: subprocess.Popen) -> None:
    """Background thread: read stdout/stderr and emit build_output events.

    Detects the "is being served at" line to mark the server as ready.
    """
    try:
        for line in iter(process.stdout.readline, ""):
            line = line.rstrip()
            if not line:
                continue
            logger.info("[preview:%s] %s", project_id, line)
            _emit("build_output", {"line": line})

            # Detect server ready
            if "is being served at" in line.lower():
                _preview_ready[project_id] = True
                preview_url = f"/api/projects/{project_id}/preview/"
                _emit("preview_ready", {
                    "url": preview_url,
                    "version": str(int(time.time())),
                })
    except (ValueError, OSError):
        # Process closed
        pass
    finally:
        logger.info("[preview:%s] stdout reader exited", project_id)


# ── Process lifecycle helpers ────────────────────────────────────────────────


def _stop_process(project_id: str) -> None:
    """Gracefully stop a dev server process."""
    proc = _preview_processes.get(project_id)
    if proc and proc.poll() is None:
        try:
            proc.stdin.write("q\n")
            proc.stdin.flush()
            proc.wait(timeout=5)
        except (BrokenPipeError, OSError, subprocess.TimeoutExpired):
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
    _cleanup_process(project_id)


def _cleanup_process(project_id: str) -> None:
    """Remove process entries from registries."""
    _preview_processes.pop(project_id, None)
    _preview_ports.pop(project_id, None)
    _preview_ready.pop(project_id, None)
    _stdout_threads.pop(project_id, None)


def get_port_for_project(project_id: str) -> int | None:
    """Get the port for a running dev server (used by the proxy endpoint)."""
    if project_id in _preview_processes:
        proc = _preview_processes[project_id]
        if proc.poll() is None:
            return _preview_ports.get(project_id)
    return None


def cleanup_all() -> None:
    """Stop all running dev servers. Called on server shutdown."""
    for pid in list(_preview_processes.keys()):
        _stop_process(pid)


atexit.register(cleanup_all)


# ── ADK Tools ────────────────────────────────────────────────────────────────


def web_preview_start() -> dict:
    """Start the Flutter dev server for live web preview.

    Launches 'flutter run -d web-server' as a background process. The server
    supports hot restart via keystroke, enabling near-instant preview updates.
    If a dev server is already running for this project, returns the existing URL.

    Returns:
        dict with dev server status and preview URL.
    """
    # Already running? Return existing URL
    if _project_id in _preview_processes:
        proc = _preview_processes[_project_id]
        if proc.poll() is None:  # Still alive
            preview_url = f"/api/projects/{_project_id}/preview/"
            return {
                "status": "success",
                "result": f"Dev server already running. Preview at {preview_url}",
                "preview_url": preview_url,
            }
        else:
            # Process died, clean up
            _cleanup_process(_project_id)

    port = _allocate_port(_project_id)
    _preview_ports[_project_id] = port
    _preview_ready[_project_id] = False

    _emit("build_output", {"line": f"Starting Flutter dev server on port {port}..."})

    cmd = [
        "flutter", "run",
        "-d", "web-server",
        "--web-port", str(port),
        # Inside Docker the server must bind 0.0.0.0 for port forwarding
        "--web-hostname", "0.0.0.0" if (_docker_svc and _docker_svc.enabled) else "localhost",
    ]

    try:
        if _docker_svc and _docker_svc.enabled:
            proc = _docker_svc.exec_popen(_project_id, cmd, port=port)
        else:
            proc = subprocess.Popen(
                cmd,
                cwd=_app_dir,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,  # Merge stderr into stdout
                text=True,
                bufsize=1,  # Line-buffered
            )
    except FileNotFoundError:
        return {
            "status": "error",
            "error_message": "flutter command not found",
        }

    _preview_processes[_project_id] = proc

    # Start background stdout reader
    t = threading.Thread(
        target=_read_output,
        args=(_project_id, proc),
        daemon=True,
    )
    t.start()
    _stdout_threads[_project_id] = t

    # Wait for server to become ready (poll with timeout)
    timeout = 120  # seconds
    start = time.time()
    while time.time() - start < timeout:
        if _preview_ready.get(_project_id, False):
            break
        if proc.poll() is not None:
            # Process exited before becoming ready
            _cleanup_process(_project_id)
            return {
                "status": "error",
                "error_message": "Dev server exited unexpectedly. Check build_output for details.",
            }
        time.sleep(0.5)
    else:
        # Timeout reached
        _stop_process(_project_id)
        return {
            "status": "error",
            "error_message": f"Dev server did not become ready within {timeout}s",
        }

    preview_url = f"/api/projects/{_project_id}/preview/"
    return {
        "status": "success",
        "result": f"Dev server started. Preview available at {preview_url}",
        "preview_url": preview_url,
    }


def web_preview_refresh(mode: str = "hot") -> dict:
    """Refresh the web preview with different strategies.

    Args:
        mode: Refresh mode — one of:
            - "hot": Send hot restart keystroke (R) to the dev server.
              Best for: text changes, colors, padding, simple widget edits.
            - "hard": Hot restart + tell the browser to do a full page reload.
              Best for: widget tree restructuring, adding new screens.
            - "rebuild": Stop the dev server and start fresh.
              Best for: pubspec.yaml changes, adding packages, or if hot restart fails.

    Returns:
        dict with refresh status.
    """
    if _project_id not in _preview_processes:
        return {
            "status": "error",
            "error_message": "No dev server running. Call web_preview_start first.",
        }

    proc = _preview_processes[_project_id]
    if proc.poll() is not None:
        _cleanup_process(_project_id)
        return {
            "status": "error",
            "error_message": "Dev server has stopped. Call web_preview_start to restart.",
        }

    if mode == "rebuild":
        _stop_process(_project_id)
        return web_preview_start()

    # Hot restart: send "R" keystroke to stdin
    try:
        proc.stdin.write("R\n")
        proc.stdin.flush()
    except (BrokenPipeError, OSError) as e:
        _cleanup_process(_project_id)
        return {
            "status": "error",
            "error_message": f"Failed to send hot restart: {e}. Dev server may have crashed.",
        }

    _emit("build_output", {"line": f"Hot restart triggered (mode={mode})"})

    # Emit refresh event so the browser knows to reload
    version = str(int(time.time()))
    _emit("preview_refresh", {
        "mode": mode,
        "version": version,
    })

    return {
        "status": "success",
        "result": f"Preview refresh ({mode}) triggered successfully.",
    }


def web_preview_status() -> dict:
    """Check if a dev server is running and return its status.

    Returns:
        dict with server running status and preview URL.
    """
    if _project_id not in _preview_processes:
        return {
            "status": "success",
            "result": "No dev server running. Use web_preview_start to launch one.",
            "is_running": False,
        }

    proc = _preview_processes[_project_id]
    if proc.poll() is not None:
        _cleanup_process(_project_id)
        return {
            "status": "success",
            "result": "Dev server has stopped. Use web_preview_start to relaunch.",
            "is_running": False,
        }

    preview_url = f"/api/projects/{_project_id}/preview/"
    return {
        "status": "success",
        "result": f"Dev server is running. Preview at {preview_url}",
        "preview_url": preview_url,
        "is_running": True,
        "port": _preview_ports.get(_project_id),
    }
