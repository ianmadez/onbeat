"""Onbeat FastAPI application.

Runs entirely locally: uploads, analysis (local whisper/demucs/librosa),
template-driven timeline generation, and native FFmpeg compilation. No cloud
dependencies.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api import audio, fonts, footage, render, timeline
from .core.config import get_settings
from .core.database import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await init_db()
    yield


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

# One process for end users: serve the built frontend on the same port.
_dist = get_settings().frontend_dist
if (_dist / "index.html").exists():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="frontend")
