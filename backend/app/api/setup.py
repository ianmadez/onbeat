"""How far the installation is, and whether it's safe to close (read by the
UI and by the desktop app)."""

from __future__ import annotations

from fastapi import APIRouter

from ..models.timeline import CamelModel
from ..services import setup
from ..services.renderer import engine

router = APIRouter(prefix="/api/setup", tags=["setup"])


class SetupOut(CamelModel):
    #: The audio AI is installed.
    ready: bool
    text: str = ""
    progress: float | None = None
    #: A newer version of Onbeat, if there is one.
    update: str | None = None
    #: A video is being made right now.
    busy: bool = False


@router.get("", response_model=SetupOut)
def get_setup() -> SetupOut:
    return SetupOut(**setup.status(), busy=engine.exporting())
