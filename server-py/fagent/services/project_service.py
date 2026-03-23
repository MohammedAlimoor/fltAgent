"""Project management service."""

import os
import secrets
from datetime import datetime

from fagent.models.schemas import (
    Project,
    ProjectMemory,
)
from fagent.services.memory_service import MemoryService


class ProjectService:
    """Manages project CRUD and directory structure."""

    def __init__(self, data_dir: str) -> None:
        self.data_dir = data_dir
        os.makedirs(data_dir, exist_ok=True)
        self._memory_svc = MemoryService()

    def project_dir(self, project_id: str) -> str:
        return os.path.join(self.data_dir, project_id)

    def app_dir(self, project_id: str) -> str:
        self._ensure_mobile_dir(project_id)
        return os.path.join(self.data_dir, project_id, "mobile")

    def _ensure_mobile_dir(self, project_id: str) -> None:
        """Lazy migration: rename app/ -> mobile/ for old projects."""
        project_dir = self.project_dir(project_id)
        old_app = os.path.join(project_dir, "app")
        new_mobile = os.path.join(project_dir, "mobile")
        if os.path.isdir(old_app) and not os.path.isdir(new_mobile):
            os.rename(old_app, new_mobile)

    def create(self, name: str, idea: str) -> Project:
        project = Project(
            id=secrets.token_hex(4),
            name=name,
            idea=idea,
            status="active",
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )

        project_dir = self.project_dir(project.id)
        fagent_dir = os.path.join(project_dir, ".fagent")
        app_dir = self.app_dir(project.id)

        for d in [project_dir, fagent_dir, app_dir]:
            os.makedirs(d, exist_ok=True)

        # Save metadata
        self._write_meta(project)

        # Initialize memory with idea as description
        mem = ProjectMemory(project_description=idea)
        self._memory_svc.save_memory(project_dir, mem)

        # Initialize first conversation (creates conversations/ dir + index)
        self._memory_svc.create_conversation(project_dir, title="Initial Conversation")

        # Generate initial README.md
        readme_path = os.path.join(project_dir, "README.md")
        with open(readme_path, "w", encoding="utf-8") as f:
            f.write(self._generate_readme(project))

        return project

    def _generate_readme(self, project: "Project") -> str:
        """Generate initial README.md for a new project."""
        return f"""# {project.name}

## Overview

{project.idea}

## Tech Stack

*To be updated as the project develops.*

## Setup

```bash
cd mobile
flutter pub get
flutter run
```

## Changes Log

*Changes will be documented here as the project is built.*
"""

    def list_all(self) -> list[Project]:
        projects: list[Project] = []
        if not os.path.exists(self.data_dir):
            return projects
        for entry in os.listdir(self.data_dir):
            if not os.path.isdir(os.path.join(self.data_dir, entry)):
                continue
            try:
                p = self.get(entry)
                projects.append(p)
            except Exception:
                continue
        return projects

    def get(self, project_id: str) -> Project:
        import json

        meta_path = os.path.join(
            self.data_dir, project_id, ".fagent", "meta.json"
        )
        try:
            with open(meta_path, "r") as f:
                data = json.load(f)
            return Project.model_validate(data)
        except (FileNotFoundError, Exception) as e:
            raise ValueError(f"project not found: {project_id}") from e

    def delete(self, project_id: str) -> None:
        import shutil

        project_dir = self.project_dir(project_id)
        if not os.path.exists(project_dir):
            raise ValueError(f"project not found: {project_id}")
        shutil.rmtree(project_dir)

    def update_meta(self, project: Project) -> None:
        project.updated_at = datetime.now()
        self._write_meta(project)

    def _write_meta(self, project: Project) -> None:
        import json

        meta_path = os.path.join(
            self.data_dir, project.id, ".fagent", "meta.json"
        )
        os.makedirs(os.path.dirname(meta_path), exist_ok=True)
        with open(meta_path, "w") as f:
            json.dump(project.model_dump(mode="json"), f, indent=2)
