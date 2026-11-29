"""Font library: bundled fonts, fonts downloaded from Google Fonts (via
Fontsource), and fonts the user drops in.

Layout on disk::

    backend/app/assets/fonts/          bundled (ship with the app)
    storage/fonts/online/<id>/*.ttf    downloaded on demand, cached forever
    storage/fonts/user/*.ttf|otf       user uploads
    storage/cache/fonts-catalog.json   Fontsource catalog, refreshed weekly

Network is only touched to refresh the catalog and to download a font the
user picked. Offline, everything already on disk keeps working.
"""

from __future__ import annotations

import json
import re
import shutil
import time
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import BinaryIO

from ..core.config import get_settings

CATALOG_URL = "https://api.fontsource.org/v1/fonts"
FILE_URL = "https://cdn.jsdelivr.net/fontsource/fonts/{id}@latest/latin-{weight}-normal.ttf"
CATALOG_MAX_AGE = 7 * 24 * 3600
MAX_FONT_BYTES = 8 * 1024 * 1024
FONT_EXTS = (".ttf", ".otf")
USER_AGENT = "Onbeat (open source lyric video app)"
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}$")


class FontError(RuntimeError):
    pass


@dataclass(frozen=True)
class InstalledFont:
    family: str
    source: str  # bundled | online | user
    file: str  # path relative to its source root, forward slashes
    url: str  # browser URL for @font-face


def bundled_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "assets" / "fonts"


def storage_fonts_dir() -> Path:
    return get_settings().storage_dir / "fonts"


def roots() -> dict[str, Path]:
    base = storage_fonts_dir()
    return {"bundled": bundled_dir(), "online": base / "online", "user": base / "user"}


def font_files() -> list[Path]:
    """Every usable font file, bundled first (stable order)."""
    out: list[Path] = []
    for root in roots().values():
        if root.exists():
            out += sorted(
                p for p in root.rglob("*") if p.suffix.lower() in FONT_EXTS and not p.name.startswith(".")
            )
    return out


def installed() -> list[InstalledFont]:
    from ..templates.base import get_font_family_name

    seen: set[str] = set()
    out: list[InstalledFont] = []
    for source, root in roots().items():
        if not root.exists():
            continue
        for path in sorted(root.rglob("*")):
            if path.suffix.lower() not in FONT_EXTS:
                continue
            family = get_font_family_name(path)
            if family in seen:
                continue
            seen.add(family)
            rel = path.relative_to(root).as_posix()
            out.append(InstalledFont(family, source, rel, f"/api/fonts/file/{source}/{rel}"))
    return out


def resolve_file(source: str, rel: str) -> Path | None:
    """Safe lookup of a font file for serving (no path traversal)."""
    root = roots().get(source)
    if root is None:
        return None
    path = (root / rel).resolve()
    if root.resolve() not in path.parents or path.suffix.lower() not in FONT_EXTS:
        return None
    return path if path.is_file() else None


# ── catalog ────────────────────────────────────────────────────────────────


def _fetch(url: str, timeout: float = 20.0) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - fixed https hosts
        data = resp.read(MAX_FONT_BYTES + 1)
    if len(data) > MAX_FONT_BYTES:
        raise FontError("Download too large")
    return data


def catalog(refresh: bool = False) -> list[dict]:
    """Google Fonts with a Latin subset: ``[{id, family, category, weights}]``.

    Cached on disk; a failed refresh falls back to the cache (or ``[]``).
    """
    cache = get_settings().cache_dir / "fonts-catalog.json"
    fresh = cache.exists() and time.time() - cache.stat().st_mtime < CATALOG_MAX_AGE
    if not fresh or refresh:
        try:
            raw = json.loads(_fetch(CATALOG_URL, timeout=30))
            slim = [
                {
                    "id": f["id"],
                    "family": f["family"],
                    "category": f.get("category", ""),
                    "weights": f.get("weights", [400]),
                }
                for f in raw
                if f.get("type") == "google" and "latin" in f.get("subsets", []) and "normal" in f.get("styles", [])
            ]
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(slim), encoding="utf-8")
            return slim
        except Exception:  # noqa: BLE001 - offline or API change: use what we have
            pass
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    return []


def search(query: str = "", limit: int = 40, category: str = "") -> list[dict]:
    q = query.strip().lower()
    items = [f for f in catalog() if not category or f["category"] == category]
    if q:
        starts = [f for f in items if f["family"].lower().startswith(q)]
        contains = [f for f in items if q in f["family"].lower() and f not in starts]
        items = starts + contains
    return items[:limit]


# ── install / upload ───────────────────────────────────────────────────────


def _is_font(data: bytes) -> bool:
    return data[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true")


def install(font_id: str) -> InstalledFont:
    """Download a catalog font (regular, plus bold when it exists)."""
    from ..templates.base import get_font_family_name

    if not _ID_RE.match(font_id):
        raise FontError(f"Bad font id '{font_id}'")
    entry = next((f for f in catalog() if f["id"] == font_id), None)
    weights = (entry or {}).get("weights") or [400]
    wanted = [w for w in (400, 700) if w in weights] or [weights[0]]

    target = roots()["online"] / font_id
    target.mkdir(parents=True, exist_ok=True)
    first: Path | None = None
    for weight in wanted:
        path = target / f"{font_id}-{weight}.ttf"
        if not path.exists():
            try:
                data = _fetch(FILE_URL.format(id=font_id, weight=weight))
            except FontError:
                raise
            except Exception as exc:  # noqa: BLE001
                raise FontError(f"Could not download '{font_id}' ({exc})") from exc
            if not _is_font(data):
                raise FontError(f"'{font_id}' did not download as a font file")
            path.write_bytes(data)
        first = first or path
    if first is None:  # pragma: no cover - wanted is never empty
        raise FontError("Nothing downloaded")
    family = get_font_family_name(first)
    return InstalledFont(family, "online", first.relative_to(roots()["online"]).as_posix(),
                         f"/api/fonts/file/online/{first.relative_to(roots()['online']).as_posix()}")


def save_user_font(filename: str, fileobj: BinaryIO) -> InstalledFont:
    from ..templates.base import get_font_family_name

    name = Path(filename or "font.ttf").name
    if Path(name).suffix.lower() not in FONT_EXTS:
        raise FontError("Only .ttf and .otf fonts are supported")
    safe = re.sub(r"[^\w.-]+", "_", name)
    root = roots()["user"]
    root.mkdir(parents=True, exist_ok=True)
    path = root / safe
    with path.open("wb") as out:
        shutil.copyfileobj(fileobj, out, length=1 << 20)
    data = path.read_bytes()[:4]
    if not _is_font(data) or path.stat().st_size > MAX_FONT_BYTES:
        path.unlink(missing_ok=True)
        raise FontError("That file isn't a usable font")
    return InstalledFont(get_font_family_name(path), "user", safe, f"/api/fonts/file/user/{safe}")


def render_fonts_dir(workdir: Path) -> Path:
    """One folder holding every font, for libass's single ``fontsdir``.

    Hardlinks where possible (instant, no extra disk), copies otherwise.
    """
    out = workdir / "fonts"
    out.mkdir(parents=True, exist_ok=True)
    for i, src in enumerate(font_files()):
        dst = out / f"{i:03d}-{src.name}"
        if dst.exists():
            continue
        try:
            dst.hardlink_to(src)
        except OSError:
            shutil.copy2(src, dst)
    return out


def as_dict(font: InstalledFont) -> dict:
    return asdict(font)
