"""Asset library: filesystem-backed registry of uploaded audio/footage assets.

Each upload lives in ``storage/uploads/{audio|footage}/`` with a sidecar
``.json`` record. The filesystem is the record — no DB dependency for assets.
"""

from __future__ import annotations

import json
import re
import shutil
import uuid
from dataclasses import dataclass, replace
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
    """Delete an asset file, its record and its thumbnail."""
    record = load_asset(kind, asset_id)
    if record is None:
        return False
    Path(record.path).unlink(missing_ok=True)
    _record_path(kind, asset_id).unlink(missing_ok=True)
    thumb_path(asset_id).unlink(missing_ok=True)
    (get_settings().cache_dir / "scans" / f"{asset_id}.json").unlink(missing_ok=True)
    return True


def thumb_path(asset_id: str) -> Path:
    return get_settings().cache_dir / "thumbs" / f"{asset_id}.jpg"


def load_asset(kind: str, asset_id: str) -> AssetRef | None:
    if not re.fullmatch(r"[\w-]+", asset_id):
        return None
    record_path = _record_path(kind, asset_id)
    if not record_path.exists():
        return None
    try:
        asset = AssetRef(**json.loads(record_path.read_text(encoding="utf-8")))
    except (ValueError, TypeError, OSError):
        return None
    if not Path(asset.path).exists():
        # the Onbeat folder was moved or renamed: the file is next to its record
        beside = record_path.with_name(Path(asset.path).name)
        if beside.exists():
            return replace(asset, path=str(beside))
    return asset


def list_assets(kind: str) -> list[AssetRef]:
    """Usable assets, newest first.

    Records whose file is missing or empty are left out, not deleted: a drive
    that's unplugged or a cloud folder still syncing comes back.
    """
    directory = _dir(kind)
    directory.mkdir(parents=True, exist_ok=True)
    assets: list[AssetRef] = []
    for record_path in directory.glob("*.json"):
        asset = load_asset(kind, record_path.stem)
        if asset is None:
            continue
        try:
            if Path(asset.path).stat().st_size > 0:
                assets.append(asset)
        except OSError:
            continue
    return sorted(assets, key=lambda a: a.createdAt, reverse=True)
