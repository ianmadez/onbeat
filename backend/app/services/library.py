"""Asset library: filesystem-backed registry of uploaded audio/footage assets.

Each upload lives in ``storage/uploads/{audio|footage}/`` with a sidecar
``.json`` record. The filesystem is the record — no DB dependency for assets.
"""

from __future__ import annotations

import json
import shutil
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO

from ..core.config import get_settings

AUDIO_KIND = "audio"
FOOTAGE_KIND = "footage"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class AssetRef:
    id: str
    filename: str
    path: str
    mime: str
    size: int
    kind: str
    createdAt: str = ""


def _dir(kind: str) -> Path:
    settings = get_settings()
    if kind == AUDIO_KIND:
        return settings.audio_upload_dir
    if kind == FOOTAGE_KIND:
        return settings.footage_upload_dir
    raise ValueError(f"Unknown asset kind: {kind}")


def _record_path(kind: str, asset_id: str) -> Path:
    return _dir(kind) / f"{asset_id}.json"


def save_upload(
    kind: str,
    filename: str,
    data: bytes,
    mime: str = "application/octet-stream",
) -> AssetRef:
    """Persist an uploaded file and return its registry record."""
    directory = _dir(kind)
    directory.mkdir(parents=True, exist_ok=True)
    asset_id = uuid.uuid4().hex[:12]
    safe_name = Path(filename or "upload.bin").name
    suffix = Path(safe_name).suffix.lower()
    path = directory / f"{asset_id}{suffix}"
    path.write_bytes(data)

    record = AssetRef(
        id=asset_id,
        filename=safe_name,
        path=str(path),
        mime=mime,
        size=len(data),
        kind=kind,
        createdAt=_utcnow(),
    )
    _record_path(kind, asset_id).write_text(
        json.dumps(record.__dict__), encoding="utf-8"
    )
    return record


def save_upload_stream(
    kind: str,
    filename: str,
    fileobj: BinaryIO,
    mime: str = "application/octet-stream",
) -> AssetRef | None:
    """Stream an upload to disk in 1 MB chunks. Returns None for an empty file."""
    directory = _dir(kind)
    directory.mkdir(parents=True, exist_ok=True)
    asset_id = uuid.uuid4().hex[:12]
    safe_name = Path(filename or "upload.bin").name
    path = directory / f"{asset_id}{Path(safe_name).suffix.lower()}"
    with path.open("wb") as out:
        shutil.copyfileobj(fileobj, out, length=1 << 20)
    size = path.stat().st_size
    if size == 0:
        path.unlink(missing_ok=True)
        return None
    record = AssetRef(
        id=asset_id,
        filename=safe_name,
        path=str(path),
        mime=mime,
        size=size,
        kind=kind,
        createdAt=_utcnow(),
    )
    _record_path(kind, asset_id).write_text(
        json.dumps(record.__dict__), encoding="utf-8"
    )
    return record


def register_file(
    kind: str,
    path: Path,
    filename: str,
    mime: str = "video/mp4",
) -> AssetRef:
    """Register an existing physical file on disk as an asset."""
    directory = _dir(kind)
    directory.mkdir(parents=True, exist_ok=True)
    asset_id = path.stem
    file_size = path.stat().st_size if path.exists() else 0

    record = AssetRef(
        id=asset_id,
        filename=filename,
        path=str(path),
        mime=mime,
        size=file_size,
        kind=kind,
        createdAt=_utcnow(),
    )
    _record_path(kind, asset_id).write_text(
        json.dumps(record.__dict__), encoding="utf-8"
    )
    return record


def delete_asset(kind: str, asset_id: str) -> bool:
    """Delete an asset file and its json record from disk."""
    record = load_asset(kind, asset_id)
    if not record:
        rec_file = _record_path(kind, asset_id)
        if rec_file.exists():
            rec_file.unlink(missing_ok=True)
            return True
        return False

    target = Path(record.path)
    if target.exists():
        target.unlink(missing_ok=True)

    rec_file = _record_path(kind, asset_id)
    if rec_file.exists():
        rec_file.unlink(missing_ok=True)

    return True


def load_asset(kind: str, asset_id: str) -> AssetRef | None:
    record_path = _record_path(kind, asset_id)
    if not record_path.exists():
        return None
    try:
        return AssetRef(**json.loads(record_path.read_text(encoding="utf-8")))
    except (ValueError, TypeError):
        return None


def list_assets(kind: str, purge_invalid: bool = True) -> list[AssetRef]:
    """List valid assets, automatically purging orphaned or zero-byte mock records."""
    directory = _dir(kind)
    directory.mkdir(parents=True, exist_ok=True)
    assets: list[AssetRef] = []

    for record_path in sorted(directory.glob("*.json")):
        try:
            raw = json.loads(record_path.read_text(encoding="utf-8"))
            asset = AssetRef(**raw)
            media_path = Path(asset.path)

            # Purge mock/empty test entries (e.g. 0.0 MB a.mp4 or missing files)
            if (
                not media_path.exists()
                or media_path.stat().st_size == 0
                or asset.size <= 0
            ):
                if purge_invalid:
                    record_path.unlink(missing_ok=True)
                    if media_path.exists() and media_path.stat().st_size == 0:
                        media_path.unlink(missing_ok=True)
                    continue

                assets.append(asset)
        except (ValueError, TypeError, OSError):
            if purge_invalid:
                record_path.unlink(missing_ok=True)
            continue

    return assets
