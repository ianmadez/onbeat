"""SQLite persistence (aiosqlite).

Lightweight project/render registry. Connections are created per request via
the FastAPI ``get_db`` dependency; tables are created idempotently on startup.
"""

from __future__ import annotations

from typing import AsyncIterator

import aiosqlite

from ..core.config import get_settings

_SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS renders (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    progress REAL NOT NULL DEFAULT 0,
    error TEXT,
    output_path TEXT,
    timeline_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


async def init_db() -> None:
    settings = get_settings()
    settings.ensure_dirs()
    async with aiosqlite.connect(settings.db_path) as db:
        await db.executescript(_SCHEMA)
        # Anything still "running" belongs to an app that was closed mid-render.
        await db.execute(
            "UPDATE renders SET status = 'error', error = 'Onbeat was closed before this finished.' "
            "WHERE status IN ('queued', 'running')"
        )
        await db.commit()


async def get_db() -> AsyncIterator[aiosqlite.Connection]:
    settings = get_settings()
    db = await aiosqlite.connect(settings.db_path)
    db.row_factory = aiosqlite.Row
    try:
        yield db
    finally:
        await db.close()
