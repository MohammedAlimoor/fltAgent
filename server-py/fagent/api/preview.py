"""Web preview reverse proxy endpoint.

Proxies requests to the Flutter dev server running on a per-project port.
"""

import asyncio
import logging
import time

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from fagent.services.project_service import ProjectService
from fagent.tools import preview_tools
from fagent.tools.preview_tools import get_port_for_project

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/projects", tags=["preview"])

# Injected by main.py
project_svc: ProjectService | None = None

# Reusable async HTTP client
_http_client: httpx.AsyncClient | None = None


async def _get_client() -> httpx.AsyncClient:
    """Lazy-init a shared httpx.AsyncClient."""
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(timeout=30.0)
    return _http_client


@router.get("/{project_id}/preview/{file_path:path}")
async def serve_preview(request: Request, project_id: str, file_path: str = ""):
    """Reverse-proxy preview requests to the Flutter dev server."""
    try:
        project_svc.get(project_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="project not found")

    port = get_port_for_project(project_id)
    if port is None:
        raise HTTPException(
            status_code=503,
            detail="Dev server not running. The agent needs to call web_preview_start first.",
        )

    # Build target URL
    target_path = file_path or ""
    target_url = f"http://localhost:{port}/{target_path}"

    # Forward query string
    if request.url.query:
        target_url += f"?{request.url.query}"

    client = await _get_client()

    try:
        upstream = await client.get(
            target_url,
            headers={
                k: v for k, v in request.headers.items()
                if k.lower() not in ("host", "connection")
            },
        )
    except httpx.ConnectError:
        raise HTTPException(
            status_code=503,
            detail="Cannot connect to dev server. It may still be starting up.",
        )
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="Dev server request timed out.",
        )

    # Map response headers (skip hop-by-hop headers)
    response_headers = {}
    for k, v in upstream.headers.items():
        if k.lower() not in ("transfer-encoding", "connection", "keep-alive"):
            response_headers[k] = v

    # Prevent stale content
    response_headers["Cache-Control"] = "no-cache, no-store, must-revalidate"

    # CORS headers for cross-origin requests (hot reload fetches from iframe)
    response_headers["Access-Control-Allow-Origin"] = "*"
    response_headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    response_headers["Access-Control-Allow-Headers"] = "*"

    content = upstream.content
    content_type = upstream.headers.get("content-type", "")

    # Rewrite <base href="/"> in HTML responses so sub-resources (JS, CSS,
    # manifest.json, etc.) are loaded through the proxy path instead of the
    # root "/", which would cause 404s.
    if "text/html" in content_type and (not file_path or file_path == "index.html"):
        base_href = f"/api/projects/{project_id}/preview/"
        text = content.decode("utf-8", errors="replace")
        text = text.replace('<base href="/">', f'<base href="{base_href}">')
        content = text.encode("utf-8")
        # Remove stale content-length after rewrite
        response_headers.pop("content-length", None)

    return Response(
        content=content,
        status_code=upstream.status_code,
        headers=response_headers,
        media_type=content_type or None,
    )


@router.get("/{project_id}/preview-status")
async def preview_status(project_id: str):
    """Check if a dev server is running for this project."""
    try:
        project_svc.get(project_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="project not found")

    port = get_port_for_project(project_id)
    preview_url = f"/api/projects/{project_id}/preview/"
    return {
        "is_running": port is not None,
        "preview_url": preview_url if port else None,
        "port": port,
    }


@router.post("/{project_id}/preview-start")
async def start_preview(project_id: str):
    """Manually start the dev server for a project (without going through the agent)."""
    try:
        project_svc.get(project_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="project not found")

    app_dir = project_svc.app_dir(project_id)

    # Set context for preview_tools (no event callback needed for manual start)
    preview_tools.set_context(app_dir, project_id)

    # Run the blocking web_preview_start in a thread to avoid blocking the event loop
    result = await asyncio.to_thread(preview_tools.web_preview_start)

    if result.get("status") == "error":
        raise HTTPException(status_code=500, detail=result.get("error_message", "Failed to start"))

    return {
        "status": "ok",
        "preview_url": result.get("preview_url"),
        "version": str(int(time.time())),
    }
