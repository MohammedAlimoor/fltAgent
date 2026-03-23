"""File management API endpoints."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from typing import Optional

from fagent.services.file_service import FileService
from fagent.services.project_service import ProjectService

router = APIRouter(prefix="/api/projects", tags=["files"])

# Injected by main.py
file_svc: FileService | None = None
project_svc: ProjectService | None = None


class UpdateFileRequest(BaseModel):
    content: str


@router.get("/{project_id}/files")
def list_files(project_id: str):
    """List all project files (from project root, excluding .fagent)."""
    project_dir = project_svc.project_dir(project_id)
    try:
        nodes = file_svc.list_files(project_dir, "")
        return [n.model_dump() for n in nodes]
    except Exception:
        return []


@router.get("/{project_id}/files/{file_path:path}")
def read_file(project_id: str, file_path: str):
    if not file_path:
        raise HTTPException(status_code=400, detail="path is required")
    project_dir = project_svc.project_dir(project_id)
    try:
        content = file_svc.read_file(project_dir, file_path)
        return {"path": file_path, "content": content}
    except (FileNotFoundError, ValueError) as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.put("/{project_id}/files/{file_path:path}")
async def update_file(project_id: str, file_path: str, request: Request):
    if not file_path:
        raise HTTPException(status_code=400, detail="path is required")

    project_dir = project_svc.project_dir(project_id)

    # Accept either JSON body or raw text
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        body = await request.json()
        content = body.get("content", "")
    else:
        raw = await request.body()
        content = raw.decode("utf-8")

    try:
        file_svc.create_file(project_dir, file_path, content)
        return {"status": "updated", "path": file_path}
    except ValueError as e:
        raise HTTPException(status_code=500, detail=str(e))
