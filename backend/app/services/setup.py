"""What the desktop app (`desktop/`) is still installing.

It opens Onbeat before the audio AI is there and writes its progress to the
file named by ``ONBEAT_SETUP``. Without that file (development) all is ready.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Callable


def status() -> dict:
    """``ready``, ``text``, ``progress`` (0..1 or None) and ``update`` (a newer version)."""
    found = {"ready": True, "text": "", "progress": None, "update": None}
    name = os.environ.get("ONBEAT_SETUP")
    if name:
        try:
            found |= json.loads(Path(name).read_text(encoding="utf-8"))
        except (OSError, ValueError):  # just being replaced
            found["ready"] = False
    return found


def wait_for_ai(on_wait: Callable[[float], None]) -> None:
    """Return once the audio AI is installed. ``on_wait`` may raise to give up."""
    while not (now := status())["ready"]:
        on_wait(float(now["progress"] or 0.0))
        time.sleep(1.0)
