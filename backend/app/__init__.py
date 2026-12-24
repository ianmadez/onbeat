"""Onbeat."""

import os

# Onbeat sends no usage data. Some libraries do unless told not to, so this has
# to run before any of them is imported.
os.environ["PYANNOTE_METRICS_ENABLED"] = "false"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ["DO_NOT_TRACK"] = "1"
