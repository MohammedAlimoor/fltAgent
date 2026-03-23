"""Project CRUD API endpoints."""

import os

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from fagent.services.project_service import ProjectService

router = APIRouter(prefix="/api/projects", tags=["projects"])

# Injected by main.py
project_svc: ProjectService | None = None


class CreateProjectRequest(BaseModel):
    name: str = "Untitled Project"
    idea: str


@router.post("")
def create_project(req: CreateProjectRequest):
    if not req.idea:
        raise HTTPException(status_code=400, detail="idea is required")
    project = project_svc.create(req.name, req.idea)
    return project.model_dump()


@router.get("")
def list_projects():
    projects = project_svc.list_all()
    return [p.model_dump() for p in projects]


@router.get("/{project_id}")
def get_project(project_id: str):
    try:
        project = project_svc.get(project_id)
        return project.model_dump()
    except ValueError:
        raise HTTPException(status_code=404, detail="project not found")


@router.delete("/{project_id}")
def delete_project(project_id: str):
    try:
        project_svc.delete(project_id)
        return {"status": "deleted"}
    except ValueError:
        raise HTTPException(status_code=404, detail="project not found")


@router.get("/{project_id}/readme")
def get_readme(project_id: str):
    """Get the project README.md."""
    try:
        project_svc.get(project_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="project not found")

    readme_path = os.path.join(project_svc.project_dir(project_id), "README.md")
    try:
        with open(readme_path, "r", encoding="utf-8") as f:
            return {"content": f.read()}
    except FileNotFoundError:
        return {"content": ""}
