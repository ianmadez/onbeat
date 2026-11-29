"""Regenerate the checked-in Timeline JSON schema and sample fixture.

Run from the backend directory:

    C:/Python313/python.exe scripts/export_schema.py

Writes ``docs/schema/timeline.schema.json`` (from the Pydantic model) and
``docs/schema/timeline.sample.json`` (from ``app.models.sample``) — the two
artifacts the frontend TypeScript mirror is checked against.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.models.sample import sample_timeline  # noqa: E402
from app.models.timeline import (  # noqa: E402
    SCHEMA_PATH,
    timeline_to_wire,
    write_json_schema,
)


def main() -> None:
    schema = write_json_schema()
    print(f"Wrote JSON schema to {schema}")

    sample = SCHEMA_PATH.with_name("timeline.sample.json")
    sample.write_text(
        json.dumps(timeline_to_wire(sample_timeline()), indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote sample fixture to {sample}")


if __name__ == "__main__":
    main()
