"""Model contract tests: time parsing, JSON round-trip, schema export."""

from __future__ import annotations

import json

from app.models.sample import sample_timeline
from app.models.timeline import (
    SCHEMA_PATH,
    Timeline,
    parse_time,
    write_json_schema,
)


def test_parse_time() -> None:
    assert parse_time(1.5) == 1.5
    assert parse_time("30f") == 1.0
    assert parse_time("1:30") == 90.0
    assert parse_time("1:02:03") == 3723.0
    assert parse_time("-1.5") == -1.5
    assert parse_time(True) is None
    assert parse_time("junk") is None
    assert parse_time("") is None


def test_time_coercion_on_ingest() -> None:
    timeline = Timeline(
        audio={"id": "music", "src": "song.mp3", "source_in": "1:30", "end": 100},
    )
    assert timeline.audio is not None
    assert timeline.audio.source_in == 90.0
    assert timeline.audio.end == 100.0


def test_round_trip() -> None:
    timeline = sample_timeline()
    data = timeline.model_dump(mode="json")
    again = Timeline.model_validate(data)
    assert again == timeline


def test_scene_size_and_duration() -> None:
    timeline = sample_timeline()
    scene = timeline.scenes[0]
    assert timeline.scene_size(scene) == (1080, 1920)
    assert timeline.scene_duration(scene) == 10.0

    with_workarea = Timeline(
        scenes=[{"id": "s", "workarea": (2.0, 8.0)}],
    )
    assert with_workarea.scene_duration(with_workarea.scenes[0]) == 6.0


def test_schema_and_sample_export() -> None:
    path = write_json_schema()
    assert path.exists()
    doc = json.loads(path.read_text(encoding="utf-8"))
    assert doc["title"] == "Timeline"

    # The sample must round-trip through the model (the schema is the contract).
    sample = sample_timeline()
    Timeline.model_validate(sample.model_dump(mode="json"))

    sample_path = SCHEMA_PATH.with_name("timeline.sample.json")
    if sample_path.exists():
        Timeline.model_validate(json.loads(sample_path.read_text(encoding="utf-8")))
