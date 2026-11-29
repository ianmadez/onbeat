"""Render job persistence helpers (SQLite)."""

from __future__ import annotations

import aiosqlite

from ..core.config import get_settings
from ..models.db_models import RenderRecord, utcnow


def _row_to_record(row: aiosqlite.Row) -> RenderRecord:
    return RenderRecord(
        id=row["id"],
        project_id=row["project_id"],
        status=row["status"],
        progress=row["progress"],
        error=row["error"],
        output_path=row["output_path"],
        timeline_json=row["timeline_json"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


async def insert_render(db: aiosqlite.Connection, record: RenderRecord) -> None:
    await db.execute(
        """INSERT INTO renders
           (id, project_id, status, progress, error, output_path, timeline_json, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            record.id,
            record.project_id,
            record.status,
            record.progress,
            record.error,
            record.output_path,
            record.timeline_json,
            record.created_at,
            record.updated_at,
        ),
    )
    await db.commit()


async def update_render(
    db: aiosqlite.Connection,
    job_id: str,
    *,
    status: str | None = None,
    progress: float | None = None,
    error: str | None = None,
    output_path: str | None = None,
) -> None:
    fields: list[str] = ["updated_at = ?"]
    values: list[object] = [utcnow()]
    if status is not None:
        fields.append("status = ?")
        values.append(status)
    if progress is not None:
        fields.append("progress = ?")
        values.append(progress)
    if error is not None:
        fields.append("error = ?")
        values.append(error)
    if output_path is not None:
        fields.append("output_path = ?")
        values.append(output_path)
    values.append(job_id)
    await db.execute(f"UPDATE renders SET {', '.join(fields)} WHERE id = ?", values)
    await db.commit()


async def get_render(db: aiosqlite.Connection, job_id: str) -> RenderRecord | None:
    cursor = await db.execute("SELECT * FROM renders WHERE id = ?", (job_id,))
    row = await cursor.fetchone()
    return _row_to_record(row) if row is not None else None


async def get_render_standalone(job_id: str) -> RenderRecord | None:
    """Fetch a render record using a fresh connection (for background tasks)."""
    settings = get_settings()
    async with aiosqlite.connect(settings.db_path) as db:
        db.row_factory = aiosqlite.Row
        return await get_render(db, job_id)
