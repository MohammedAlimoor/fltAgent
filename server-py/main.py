"""FastAPI entry point for fAgent server (replaces Go server)."""

import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from fagent.api import chat, files, projects, preview
from fagent.services.docker_service import DockerService
from fagent.services.file_service import FileService
from fagent.tools import preview_tools
from fagent.services.memory_service import MemoryService
from fagent.services.project_service import ProjectService

load_dotenv()

# ─── Configuration ───────────────────────────────────────────────────────────

DATA_DIR = os.getenv("DATA_DIR", "./data/projects")
MODEL_NAME = os.getenv("MODEL_NAME", "gemini-2.5-flash")
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
USE_DOCKER = os.getenv("USE_DOCKER", "false").lower() == "true"
DOCKER_BASE_IMAGE = os.getenv("DOCKER_BASE_IMAGE", "flt-base")
DOCKER_MEMORY_LIMIT = os.getenv("DOCKER_MEMORY_LIMIT", "2g")
DOCKER_CPU_LIMIT = float(os.getenv("DOCKER_CPU_LIMIT", "2.0"))

# ─── Services ────────────────────────────────────────────────────────────────

project_svc = ProjectService(DATA_DIR)
file_svc = FileService()
memory_svc = MemoryService()
docker_svc = DockerService(
    enabled=USE_DOCKER,
    data_dir=DATA_DIR,
    base_image=DOCKER_BASE_IMAGE,
    memory_limit=DOCKER_MEMORY_LIMIT,
    cpu_limit=DOCKER_CPU_LIMIT,
)

# ─── Inject services into API routers ────────────────────────────────────────

projects.project_svc = project_svc
files.project_svc = project_svc
files.file_svc = file_svc
preview.project_svc = project_svc
chat.project_svc = project_svc
chat.memory_svc = memory_svc
chat.model_name = MODEL_NAME
chat.docker_svc = docker_svc

# ─── FastAPI App ─────────────────────────────────────────────────────────────


@asynccontextmanager
async def lifespan(app):
    """Application lifespan: cleanup dev servers and containers on shutdown."""
    yield
    preview_tools.cleanup_all()
    docker_svc.cleanup_all()


app = FastAPI(title="fAgent Server", version="2.0.0", lifespan=lifespan)

# CORS - allow all origins (same as Go server)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(projects.router)
app.include_router(files.router)
app.include_router(preview.router)
app.include_router(chat.router)


@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL_NAME, "docker": docker_svc.enabled}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=HOST,
        port=PORT,
        reload=True,
        reload_dirs=["fagent"],
        timeout_keep_alive=300,
    )
