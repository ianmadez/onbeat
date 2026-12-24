"""Transition math and xfade mapping (the overlap transitions; whips, turns
and the rest are built in ``pieces.py``).

Ports of Diffusion Studio's ``packages/runtime/src/utils/transition.ts``
(``getTransitionWindow``) plus the mapping from Onbeat transition types to
FFmpeg ``xfade`` transition names.
"""

from __future__ import annotations

import math

from ...models.timeline import TIME_FPS

#: Onbeat transition type -> FFmpeg ``xfade`` transition name.
TRANSITION_XFADE: dict[str, str] = {
    "dissolve": "fade",
    "slideFromRight": "slideleft",
    "slideFromLeft": "slideright",
    "fadeToBlack": "fadeblack",
    "fadeToWhite": "fadewhite",
}


def xfade_name(transition_type: str) -> str:
    return TRANSITION_XFADE.get(transition_type, "fade")


def _floor_frames(seconds: float) -> float:
    return math.floor(seconds * TIME_FPS) / TIME_FPS


def get_transition_window(
    left_end: float,
    right_start: float,
    duration: float,
) -> tuple[float, float]:
    """Compute the transition window between two adjacent clips (Diffusion rule).

    The window is centered on the cut and never starts before the left clip
    ends: ``midpoint = max(floor_frames((left_end + right_start) / 2), left_end)``.
    Returns ``(start, end)`` in timeline seconds.
    """
    midpoint = max(_floor_frames((left_end + right_start) / 2.0), left_end)
    return midpoint - duration / 2.0, midpoint + duration / 2.0
