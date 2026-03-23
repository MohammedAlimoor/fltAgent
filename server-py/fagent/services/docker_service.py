"""Docker container management for per-project isolation.

Each Flutter project gets its own Docker container with the Flutter SDK.
Project files are mounted as a volume so file_tools can read/write directly
on the host while Flutter commands execute inside the container.

Uses the ``docker`` CLI via subprocess exclusively — no Python Docker SDK
needed, so it inherits the calling user's docker group permissions
without requiring direct socket access from the Python process.
"""

import json
import logging
import os
import subprocess
from typing import Optional

logger = logging.getLogger(__name__)

# Port range for dev servers (same as preview_tools)
_PORT_BASE = 9100
_PORT_RANGE = 900  # 9100–9999


def _allocate_port(project_id: str) -> int:
    """Deterministic port from project_id hash."""
    h = hash(project_id) % _PORT_RANGE
    return _PORT_BASE + abs(h)


def _docker_cmd(args: list[str], timeout: int = 30) -> tuple[str, bool]:
    """Run a ``docker`` CLI command.  Returns (output, success)."""
    try:
        result = subprocess.run(
            ["docker"] + args,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        output = (result.stdout + "\n" + result.stderr).strip()
        return output, result.returncode == 0
    except subprocess.TimeoutExpired:
        return "docker command timed out", False
    except FileNotFoundError:
        return "docker CLI not found", False


class DockerProcess:
    """Wraps a ``docker exec`` subprocess to match the subprocess.Popen API.

    preview_tools expects a process with stdin/stdout and poll()/wait()/
    terminate()/kill() methods.  This thin wrapper delegates to the
    underlying ``subprocess.Popen`` that runs ``docker exec -i``.
    """

    def __init__(self, proc: subprocess.Popen, container_name: str):
        self._proc = proc
        self.container_name = container_name

    # ── Popen-compatible interface ────────────────────────────────────────

    @property
    def stdin(self):
        return self._proc.stdin

    @property
    def stdout(self):
        return self._proc.stdout

    @property
    def stderr(self):
        return self._proc.stderr

    @property
    def pid(self):
        return self._proc.pid

    def poll(self) -> Optional[int]:
        return self._proc.poll()

    def wait(self, timeout: Optional[float] = None) -> int:
        return self._proc.wait(timeout=timeout)

    def terminate(self):
        self._proc.terminate()

    def kill(self):
        self._proc.kill()


class DockerService:
    """Manages per-project Docker containers via the ``docker`` CLI."""

    def __init__(
        self,
        enabled: bool,
        data_dir: str,
        base_image: str = "flt-base",
        memory_limit: str = "2g",
        cpu_limit: float = 2.0,
    ):
        self.enabled = enabled
        self.data_dir = os.path.abspath(data_dir)
        self.base_image = base_image
        self.memory_limit = memory_limit
        self.cpu_limit = cpu_limit
        self.network_name = "flt-network"

        if enabled:
            self._init_docker()

    # ── Initialisation ────────────────────────────────────────────────────

    def _init_docker(self) -> None:
        """Verify Docker CLI works and ensure the bridge network exists."""
        # Quick health check — can we talk to the daemon?
        output, ok = _docker_cmd(["info", "--format", "{{.ServerVersion}}"])
        if not ok:
            logger.error("Docker not available: %s", output)
            self.enabled = False
            return

        logger.info("Docker daemon v%s reachable", output.strip())
        self._ensure_network()
        logger.info("Docker service initialised (image=%s)", self.base_image)

    def _ensure_network(self) -> None:
        """Create the shared bridge network if it doesn't exist."""
        # Check if network exists
        _, exists = _docker_cmd(["network", "inspect", self.network_name])
        if not exists:
            _, ok = _docker_cmd(["network", "create", self.network_name])
            if ok:
                logger.info("Created Docker network: %s", self.network_name)

    # ── Container name helpers ────────────────────────────────────────────

    @staticmethod
    def _container_name(project_id: str) -> str:
        return f"flt-{project_id}"

    def _mobile_dir(self, project_id: str) -> str:
        return os.path.join(self.data_dir, project_id, "mobile")

    # ── Container lifecycle ───────────────────────────────────────────────

    def _container_status(self, name: str) -> Optional[str]:
        """Return container status ('running', 'exited', …) or None if not found."""
        output, ok = _docker_cmd([
            "inspect", "-f", "{{.State.Status}}", name,
        ])
        if ok:
            return output.strip()
        return None

    def ensure_container(self, project_id: str, port: Optional[int] = None) -> str:
        """Return a running container for *project_id*, creating one if needed.

        Returns the container name.
        """
        name = self._container_name(project_id)
        if port is None:
            port = _allocate_port(project_id)

        # 1. Check if container already exists
        status = self._container_status(name)
        if status == "running":
            return name
        if status is not None:
            # Exists but stopped — start it
            _docker_cmd(["start", name])
            logger.info("Restarted container %s", name)
            return name

        # 2. Create new container
        mobile_dir = self._mobile_dir(project_id)
        os.makedirs(mobile_dir, exist_ok=True)

        cmd = [
            "run", "-d",
            "--name", name,
            "--network", self.network_name,
            "-v", f"{mobile_dir}:/workspace",
            "-p", f"{port}:{port}",
            "--memory", self.memory_limit,
            "--cpus", str(self.cpu_limit),
            self.base_image,
        ]
        output, ok = _docker_cmd(cmd, timeout=60)
        if not ok:
            logger.error("Failed to create container %s: %s", name, output)
            raise RuntimeError(f"Failed to create container: {output}")

        logger.info(
            "Created container %s (port=%d, volume=%s)",
            name, port, mobile_dir,
        )
        return name

    def stop_container(self, project_id: str) -> None:
        """Stop and remove the container for *project_id*."""
        name = self._container_name(project_id)
        _docker_cmd(["rm", "-f", name], timeout=15)
        logger.info("Stopped container %s", name)

    def cleanup_all(self) -> None:
        """Stop all flt-* containers.  Called on server shutdown."""
        if not self.enabled:
            return
        # List all containers whose name starts with "flt-"
        output, ok = _docker_cmd([
            "ps", "-a", "--filter", "name=^flt-",
            "--format", "{{.Names}}",
        ])
        if not ok or not output.strip():
            return
        for name in output.strip().split("\n"):
            name = name.strip()
            if name:
                _docker_cmd(["rm", "-f", name], timeout=10)
                logger.info("Cleaned up container %s", name)

    # ── Command execution ─────────────────────────────────────────────────

    def exec_run(
        self,
        project_id: str,
        cmd: list[str],
        timeout: int = 300,
    ) -> tuple[str, bool]:
        """Run a command inside the project container.

        Returns ``(output_text, success)``.  Mirrors the contract of
        ``flutter_tools._run_command``.
        """
        name = self.ensure_container(project_id)

        try:
            result = subprocess.run(
                ["docker", "exec", name] + cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            output = (result.stdout + "\n" + result.stderr).strip()
            return output, result.returncode == 0

        except subprocess.TimeoutExpired:
            return f"command timed out after {timeout}s", False
        except Exception as e:
            return f"docker exec error: {e}", False

    def exec_popen(
        self,
        project_id: str,
        cmd: list[str],
        port: int,
    ) -> DockerProcess:
        """Start a long-running interactive process inside the container.

        Used by preview_tools for the Flutter dev server which needs stdin
        (hot restart keystroke) and continuous stdout reading.

        Returns a ``DockerProcess`` that behaves like ``subprocess.Popen``.
        """
        name = self.ensure_container(project_id, port=port)

        proc = subprocess.Popen(
            ["docker", "exec", "-i", name] + cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,  # Line-buffered
        )
        return DockerProcess(proc, container_name=name)
