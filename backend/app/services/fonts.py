"""Font library: bundled fonts, fonts downloaded from Google Fonts (via
Fontsource), and fonts the user drops in.

Layout on disk::

    backend/app/assets/fonts/          bundled (ship with the app)
    storage/fonts/online/<id>/*.ttf    downloaded on demand, cached forever
    storage/fonts/user/*.ttf|otf       user uploads
    C:/Windows/Fonts, and the per-user Windows folder ("system")
    storage/cache/fonts/*.ttf|otf      prepared copies (see ``prepared``)
    storage/cache/fonts-catalog.json   Fontsource catalog, refreshed weekly

Network is only touched to refresh the catalog and to download a font the
user picked. Offline, everything already on disk keeps working.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import time
import urllib.request
import uuid
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
from typing import BinaryIO
from urllib.parse import quote

from ..core.config import get_settings

CATALOG_URL = "https://api.fontsource.org/v1/fonts"
FILE_URL = "https://cdn.jsdelivr.net/fontsource/fonts/{id}@latest/latin-{weight}-normal.ttf"
CATALOG_MAX_AGE = 7 * 24 * 3600
MAX_FONT_BYTES = 30 * 1024 * 1024
FONT_EXTS = (".ttf", ".otf")
SYSTEM_EXTS = (".ttf", ".otf", ".ttc")
#: Bump when ``prepared`` changes, so old copies aren't reused.
PREPARE_VERSION = "1"
USER_AGENT = "Onbeat (open source lyric video app)"
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}$")


class FontError(RuntimeError):
    pass


@dataclass(frozen=True)
class InstalledFont:
    family: str
    source: str  # bundled | online | user | system
    file: str  # path relative to its source root, forward slashes
    url: str  # browser URL for @font-face


def bundled_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "assets" / "fonts"


def storage_fonts_dir() -> Path:
    return get_settings().storage_dir / "fonts"


def roots() -> dict[str, Path]:
    base = storage_fonts_dir()
    return {"bundled": bundled_dir(), "online": base / "online", "user": base / "user"}


def system_dirs() -> list[Path]:
    """Where Windows keeps fonts installed for everyone and just for this user."""
    dirs = []
    if os.environ.get("WINDIR"):
        dirs.append(Path(os.environ["WINDIR"]) / "Fonts")
    if os.environ.get("LOCALAPPDATA"):
        dirs.append(Path(os.environ["LOCALAPPDATA"]) / "Microsoft" / "Windows" / "Fonts")
    return [d for d in dirs if d.is_dir()]


def font_files() -> list[Path]:
    """Every font in Onbeat's own folders, bundled first (stable order)."""
    out: list[Path] = []
    for root in roots().values():
        if root.exists():
            out += sorted(
                p for p in root.rglob("*") if p.suffix.lower() in FONT_EXTS and not p.name.startswith(".")
            )
    return out


@dataclass(frozen=True)
class Face:
    """One style of one family inside a font file."""

    family: str
    weight: int
    italic: bool
    path: str
    index: int = 0  # position inside a .ttc collection


@lru_cache(maxsize=2048)
def _read_faces(path: str, _mtime: float) -> tuple[Face, ...]:
    """Faces in a file; empty when fontTools can't read it or it has no letters."""
    from fontTools.ttLib import TTCollection, TTFont

    out: list[Face] = []
    try:
        if path.lower().endswith(".ttc"):
            with TTCollection(path, lazy=True) as group:
                count = len(group.fonts)
        else:
            count = 1
        for i in range(count):
            with TTFont(path, lazy=True, fontNumber=i) as font:
                family = (font["name"].getBestFamilyName() or "").strip()
                cmap = font.getBestCmap() or {}
                if not family or family.startswith(".") or not any(ord(c) in cmap for c in "aeAE"):
                    continue
                os2 = font["OS/2"] if "OS/2" in font else None
                mac = font["head"].macStyle
                weight = int(os2.usWeightClass) if os2 else (700 if mac & 1 else 400)
                out.append(Face(family, weight, bool(mac & 2), path, i))
    except Exception:  # noqa: BLE001 - a broken font must never break the list
        return ()
    return tuple(out)


def faces_in(path: Path) -> tuple[Face, ...]:
    try:
        return _read_faces(str(path), path.stat().st_mtime)
    except OSError:
        return ()


def installed() -> list[InstalledFont]:
    """Usable fonts in Onbeat's own folders, one entry per family."""
    seen: set[str] = set()
    out: list[InstalledFont] = []
    for source, root in roots().items():
        if not root.exists():
            continue
        for path in sorted(root.rglob("*")):
            if path.suffix.lower() not in FONT_EXTS:
                continue
            for face in faces_in(path):
                if face.family.lower() in seen:
                    continue
                seen.add(face.family.lower())
                out.append(_entry(source, root, face))
    return out


def system_fonts() -> list[InstalledFont]:
    """Fonts installed on this PC, one entry per family, A to Z."""
    best: dict[str, tuple[Face, Path]] = {}
    for root in system_dirs():
        for path in sorted(root.iterdir()):
            if path.suffix.lower() not in SYSTEM_EXTS:
                continue
            for face in faces_in(path):
                key = face.family.lower()
                if key not in best or _plainness(face) < _plainness(best[key][0]):
                    best[key] = (face, root)
    return [_entry("system", root, face) for _, (face, root) in sorted(best.items())]


def _plainness(face: Face) -> tuple[bool, int]:
    return (face.italic, abs(face.weight - 400))


def _entry(source: str, root: Path, face: Face) -> InstalledFont:
    path = Path(face.path)
    rel = path.name if source == "system" else path.relative_to(root).as_posix()
    # ?v= changes with the file, so a re-uploaded font isn't served from cache
    url = f"/api/fonts/file/{source}/{quote(rel)}?face={face.index}&v={int(path.stat().st_mtime)}"
    return InstalledFont(face.family, source, rel, url)


# ── using a font ───────────────────────────────────────────────────────────


def find_faces(family: str) -> tuple[Face | None, Face | None]:
    """``(regular, bold)`` faces for a family; Onbeat's own folders win."""
    want = family.strip().lower()
    own = [f for p in font_files() for f in faces_in(p) if f.family.lower() == want]
    if not own:
        own = [
            f
            for root in system_dirs()
            for p in sorted(root.iterdir())
            if p.suffix.lower() in SYSTEM_EXTS
            for f in faces_in(p)
            if f.family.lower() == want
        ]
    if not own:
        return None, None
    regular = min(own, key=_plainness)
    heavy = [f for f in own if f.weight >= 600 and f.italic == regular.italic and f != regular]
    bold = min(heavy, key=lambda f: abs(f.weight - 700)) if heavy and regular.weight < 600 else None
    return regular, bold


def alias_for(family: str) -> str:
    """Private family name the export uses, so it can't clash with, or be
    confused by, whatever the font calls itself."""
    return "Onbeat" + hashlib.sha256(family.strip().lower().encode()).hexdigest()[:10]


def prepared(face: Face, bold: bool = False) -> Path:
    """A clean, single-face copy of a font under its private name.

    Fonts from free-font sites often have broken name tables, odd style bits or
    junk tables that make libass skip them or the browser reject them. Browser
    and export both use this copy, so what you pick is what you get. Falls back
    to the original file if it can't be rewritten.
    """
    from fontTools.ttLib import TTFont

    src = Path(face.path)
    alias = alias_for(face.family)
    key = hashlib.sha256(f"{PREPARE_VERSION}|{src}|{src.stat().st_mtime}|{face.index}|{bold}".encode())
    base = get_settings().cache_dir / "fonts" / key.hexdigest()[:24]
    for ext in (".ttf", ".otf"):
        if base.with_suffix(ext).exists():
            return base.with_suffix(ext)
    try:
        with TTFont(src, fontNumber=face.index) as font:
            style = "Bold" if bold else "Regular"
            names = font["name"]
            names.names = []
            for name_id, text in {
                1: alias, 2: style, 3: f"{alias}-{style}", 4: f"{alias} {style}", 6: f"{alias}-{style}",
            }.items():  # fmt: skip
                names.setName(text, name_id, 3, 1, 0x409)
                names.setName(text, name_id, 1, 0, 0)
            font["head"].macStyle = 1 if bold else 0
            if "OS/2" in font:
                font["OS/2"].fsSelection = 0x20 if bold else 0x40
                font["OS/2"].usWeightClass = 700 if bold else 400
            for tag in ("DSIG", "LTSH", "VDMX", "hdmx", "FFTM", "meta"):
                if tag in font:
                    del font[tag]
            out = base.with_suffix(".otf" if font.sfntVersion == "OTTO" else ".ttf")
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_name(f"{out.stem}-{uuid.uuid4().hex[:6]}.part")
            font.save(tmp)
        from PIL import ImageFont

        ImageFont.truetype(str(tmp), 40).getlength("Onbeat")  # FreeType accepts it
        tmp.replace(out)
        return out
    except Exception:  # noqa: BLE001
        return src


def fonts_for_render(families: list[str], out: Path) -> dict[str, str]:
    """Put just these families in ``out`` for libass; ``family -> name to use``.

    A family that's gone missing falls back to a bundled font: lyrics always show.
    """
    out.mkdir(parents=True, exist_ok=True)
    names: dict[str, str] = {}
    for family in dict.fromkeys(families):
        regular, bold = find_faces(family)
        if regular is None:
            regular = next((f for p in font_files() for f in faces_in(p)), None)
            if regular is None:
                names[family] = family
                continue
        name = alias_for(regular.family)
        for face, heavy in ((regular, False), (bold, True)):
            if face is None:
                continue
            file = prepared(face, heavy)
            if str(file) == face.path:  # couldn't be rewritten: use its own name
                name = face.family
            shutil.copyfile(file, out / f"{len(names):02d}{'b' if heavy else 'r'}{file.suffix.lower()}")
        names[family] = name
    return names


def resolve_file(source: str, rel: str) -> Path | None:
    """Safe lookup of a font file for serving (no path traversal)."""
    if source == "system":
        if Path(rel).name != rel or Path(rel).suffix.lower() not in SYSTEM_EXTS:
            return None
        return next((d / rel for d in system_dirs() if (d / rel).is_file()), None)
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
    faces = faces_in(first)
    if not faces:
        raise FontError(f"'{font_id}' did not download as a usable font")
    return _entry("online", roots()["online"], faces[0])


def save_user_font(filename: str, fileobj: BinaryIO) -> InstalledFont:
    name = Path(filename or "font.ttf").name
    if Path(name).suffix.lower() not in FONT_EXTS:
        raise FontError("Only .ttf and .otf fonts are supported")
    safe = re.sub(r"[^\w.-]+", "_", name)
    root = roots()["user"]
    root.mkdir(parents=True, exist_ok=True)
    path = root / safe
    with path.open("wb") as out:
        shutil.copyfileobj(fileobj, out, length=1 << 20)
    faces = faces_in(path) if path.stat().st_size <= MAX_FONT_BYTES else ()
    if not faces:
        path.unlink(missing_ok=True)
        raise FontError("That file isn't a usable font. Try the .ttf or .otf from the font's download.")
    return _entry("user", root, faces[0])


def as_dict(font: InstalledFont) -> dict:
    return asdict(font)
