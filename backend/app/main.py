"""Onbeat FastAPI application.

Runs entirely locally: uploads, analysis (local whisper/demucs/librosa),
template-driven timeline generation, and native FFmpeg compilation. No cloud
dependencies.
"""

from __future__ import annotations

import shutil
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api import audio, fonts, footage, projects, render, setup, timeline
from .core.config import get_settings
from .core.database import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await init_db()
    _clear_temp()
    yield


def _clear_temp() -> None:
    """Leftovers from a crash or a closed window (hours old, so never in use)."""
    for path in get_settings().temp_dir.glob("*-*"):
        if path.is_dir() and path.name.startswith(("render-", "analysis-")):
            if time.time() - path.stat().st_mtime > 6 * 3600:
                shutil.rmtree(path, ignore_errors=True)


app = FastAPI(
    title="Onbeat",
    version="0.1.0",
    description="Beat-synced lyric video editor — local, zero-LLM-API.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(audio.router)
app.include_router(footage.router)
app.include_router(timeline.router)
app.include_router(render.router)
app.include_router(fonts.router)
app.include_router(projects.router)
app.include_router(setup.router)

# One process for end users: serve the built frontend on the same port.
_dist = get_settings().frontend_dist
if (_dist / "index.html").exists():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="frontend")
