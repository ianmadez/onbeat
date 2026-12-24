"""Tests run against a throwaway storage folder, never the artist's own."""

from __future__ import annotations

import os
import shutil
import tempfile

_STORAGE = tempfile.mkdtemp(prefix="onbeat-tests-")
os.environ["ONBEAT_STORAGE"] = _STORAGE  # read once, when app.core.config is imported


def pytest_sessionfinish(session, exitstatus) -> None:  # noqa: ARG001
    shutil.rmtree(_STORAGE, ignore_errors=True)
