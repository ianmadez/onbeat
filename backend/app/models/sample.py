"""A canonical sample ``Timeline``.

Used by the schema/sample export script and by the round-trip test, and
mirrored to ``docs/schema/timeline.sample.json`` so the frontend TypeScript
mirror has a fixture to validate against.
"""

from __future__ import annotations

from ..models.timeline import (
    AudioTrack,
    Clip,
    ClipTrack,
    LyricLine,
    LyricStyle,
    LyricTrack,
    LyricWord,
    Scene,
    Timeline,
    TransitionEffect,
)


def sample_timeline() -> Timeline:
    return Timeline(
        fps=30,
        width=1080,
        height=1920,
        audio=AudioTrack(
            id="music",
            src="/audio/song.mp3",
            start=0,
            end=10,
            source_in=13.5,
            volume_db=-3,
        ),
        scenes=[
            Scene(
                id="main",
                name="Main",
                video_tracks=[
                    ClipTrack(
                        id="footage",
                        name="Footage",
                        clips=[
                            Clip(
                                id="clip0",
                                src="/footage/a.mp4",
                                start=0,
                                end=5,
                                source_in=1.0,
                                transition=TransitionEffect(
                                    type="dissolve", duration=1
                                ),
                            ),
                            Clip(id="clip1", src="/footage/b.mp4", start=5, end=10),
                        ],
                    )
                ],
                lyric_tracks=[
                    LyricTrack(
                        id="lyrics",
                        name="Lyrics",
                        style=LyricStyle(
                            font_family="Arial", font_size=72, karaoke="word"
                        ),
                        lines=[
                            LyricLine(
                                id="l0",
                                text="hello world",
                                start=0,
                                end=2.0,
                                words=[
                                    LyricWord(text="hello", start=0, end=1.0),
                                    LyricWord(text="world", start=1.0, end=2.0),
                                ],
                            )
                        ],
                    )
                ],
            )
        ],
    )
