"""Template engine package.

Importing anything from ``app.templates`` registers the built-in templates in
``app.templates.base.TEMPLATES``. Keep the concrete templates imported here so
``from app.templates.base import TEMPLATES`` always sees the full catalog.
"""

from . import (
    base,  # noqa: F401
    beat_cut,  # noqa: F401
    hard_cut,  # noqa: F401
    rhythm_banner,  # noqa: F401
    stacked_cluster,  # noqa: F401
    titan_kinetic,  # noqa: F401
    type_roulette,  # noqa: F401
)
