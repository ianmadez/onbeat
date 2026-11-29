"""Structural timeline validation.

Port of Diffusion Studio's ``dapi check`` semantics (``reference/check.md``)
with Onbeat beat-sync extras:

* ``black-frames`` — spans of a frame or more with no video coverage.
* ``no-visuals`` — a scene with no video clips at all.
* ``never-visible`` — a clip scheduled entirely outside its scene's workarea.
* ``zero-duration`` — a clip that spans no frames.
* ``transparent`` — a clip with static opacity 0.
* ``source-error`` — an empty/missing clip source.
* ``cut-off-beat`` — a clip boundary not within tolerance of a beat (needs
  the beat grid).
* ``transition-too-long`` — a transition longer than half an adjacent clip.
* ``clip-out-of-source`` — a clip window exceeding the probed source length.
"""

from __future__ import annotations

from ...models.timeline import (
    Clip,
    ClipTrack,
    Scene,
    Timeline,
    ValidationIssue,
    ValidationResult,
    ValidationStats,
)

BEAT_TOLERANCE = 0.1  # seconds a boundary may drift off a beat before warning


def _count_nodes(
    timeline: Timeline, scene: Scene, stats: ValidationStats, depth: int
) -> int:
    nodes = 1
    stats.by_kind["scene"] = stats.by_kind.get("scene", 0) + 1
    stats.depth = max(stats.depth, depth)

    for track in scene.video_tracks:
        stats.by_kind["clip-track"] = stats.by_kind.get("clip-track", 0) + 1
        stats.depth = max(stats.depth, depth + 1)
        for clip in track.clips:
            stats.by_kind["clip"] = stats.by_kind.get("clip", 0) + 1
            stats.depth = max(stats.depth, depth + 2)
            nodes += 1
        nodes += 1

    for track in scene.lyric_tracks:
        stats.by_kind["lyric-track"] = stats.by_kind.get("lyric-track", 0) + 1
        stats.depth = max(stats.depth, depth + 1)
        for line in track.lines:
            stats.by_kind["lyric-line"] = stats.by_kind.get("lyric-line", 0) + 1
            nodes += 1
            for _word in line.words:
                stats.by_kind["lyric-word"] = stats.by_kind.get("lyric-word", 0) + 1
                nodes += 1
        nodes += 1
    return nodes


def _clip_spans(scene: Scene) -> list[tuple[Clip, ClipTrack, float, float]]:
    spans: list[tuple[Clip, ClipTrack, float, float]] = []
    for track in scene.video_tracks:
        for clip in track.clips:
            start = max(0.0, float(clip.start))
            end = float(clip.end) if clip.end is not None else start + 16.0
            spans.append((clip, track, start, max(end, start)))
    spans.sort(key=lambda s: s[2])
    return spans


def _coverage_gaps(
    intervals: list[tuple[float, float]],
    total: float,
    min_gap: float,
) -> list[tuple[float, float]]:
    if not intervals:
        return [(0.0, total)]
    merged: list[tuple[float, float]] = []
    for start, end in intervals:
        if merged and start <= merged[-1][1] + 1e-6:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    gaps: list[tuple[float, float]] = []
    cursor = 0.0
    for start, end in merged:
        if start - cursor >= min_gap:
            gaps.append((cursor, start))
        cursor = max(cursor, end)
    if total - cursor >= min_gap:
        gaps.append((cursor, total))
    return gaps


def _near_beat(boundary: float, beats: list[float], duration: float) -> bool:
    if boundary <= 1e-6 or boundary >= duration - 1e-6:
        return True  # timeline edges are allowed boundaries
    return any(abs(boundary - beat) <= BEAT_TOLERANCE for beat in beats)


def validate_timeline(
    timeline: Timeline,
    *,
    beats: list[float] | None = None,
    source_durations: dict[str, float] | None = None,
) -> ValidationResult:
    stats = ValidationStats(duration=0.0)
    issues: list[ValidationIssue] = []
    min_gap = 1.0 / max(timeline.fps or 30, 1)

    for scene in timeline.scenes:
        stats.duration = max(stats.duration, timeline.scene_duration(scene))
        stats.nodes += _count_nodes(timeline, scene, stats, depth=1)

        spans = _clip_spans(scene)
        workarea = scene.workarea
        total = (
            max(0.0, workarea[1] - workarea[0])
            if workarea is not None
            else timeline.scene_duration(scene)
        )

        # ── no-visuals ────────────────────────────────────────────────────
        if not spans:
            has_lyrics = any(track.lines for track in scene.lyric_tracks)
            issues.append(
                ValidationIssue(
                    code="no-visuals",
                    severity="warning" if has_lyrics else "error",
                    message=(
                        f"Scene '{scene.id}' has no video clips"
                        + (" (audio/lyric-only scene)" if has_lyrics else "")
                    ),
                    node=scene.id,
                )
            )

        # ── black-frames / per-clip checks ─────────────────────────────────
        intervals: list[tuple[float, float]] = []
        for clip, track, start, end in spans:
            intervals.append((start, end))
            node = f"{track.id}/{clip.id}"

            if end - start < 1e-6:
                issues.append(
                    ValidationIssue(
                        code="zero-duration",
                        severity="warning",
                        message=f"Clip '{clip.id}' spans no frames",
                        node=node,
                    )
                )
            if clip.transform.opacity <= 0:
                issues.append(
                    ValidationIssue(
                        code="transparent",
                        severity="warning",
                        message=f"Clip '{clip.id}' is fully transparent",
                        node=node,
                    )
                )
            if not clip.src.strip():
                issues.append(
                    ValidationIssue(
                        code="source-error",
                        severity="error",
                        message=f"Clip '{clip.id}' has an empty source",
                        node=node,
                    )
                )
            if workarea is not None and (end <= workarea[0] or start >= workarea[1]):
                issues.append(
                    ValidationIssue(
                        code="never-visible",
                        severity="warning",
                        message=f"Clip '{clip.id}' is outside the scene workarea",
                        node=node,
                    )
                )

            # ── cut-off-beat ──────────────────────────────────────────────
            if beats is not None:
                if not _near_beat(start, beats, total):
                    issues.append(
                        ValidationIssue(
                            code="cut-off-beat",
                            severity="warning",
                            message=f"Clip '{clip.id}' starts off-beat ({start:.2f}s)",
                            node=node,
                        )
                    )
                if not _near_beat(end, beats, total):
                    issues.append(
                        ValidationIssue(
                            code="cut-off-beat",
                            severity="warning",
                            message=f"Clip '{clip.id}' ends off-beat ({end:.2f}s)",
                            node=node,
                        )
                    )

            # ── clip-out-of-source ────────────────────────────────────────
            if source_durations is not None:
                avail = source_durations.get(clip.src)
                if (
                    avail is not None
                    and (end - start) > avail - float(clip.source_in) + 1e-6
                ):
                    issues.append(
                        ValidationIssue(
                            code="clip-out-of-source",
                            severity="warning",
                            message=f"Clip '{clip.id}' exceeds its source length",
                            node=node,
                        )
                    )

            # ── transition-too-long ───────────────────────────────────────
            if clip.transition is not None:
                limit = (end - start) / 2.0
                if clip.transition.duration > limit + 1e-6:
                    issues.append(
                        ValidationIssue(
                            code="transition-too-long",
                            severity="warning",
                            message=(
                                f"Clip '{clip.id}' transition ({clip.transition.duration:.2f}s) "
                                f"exceeds half its own length ({limit:.2f}s)"
                            ),
                            node=node,
                        )
                    )

        # ── black-frames (scene-wide) ─────────────────────────────────────
        if total > 0:
            gaps = _coverage_gaps(intervals, total, min_gap)
            if gaps:
                issues.append(
                    ValidationIssue(
                        code="black-frames",
                        severity="error",
                        message="Timeline spans with no scheduled video",
                        node=scene.id,
                        ranges=gaps,
                    )
                )

    stats.by_kind = dict(sorted(stats.by_kind.items()))
    return ValidationResult(stats=stats, issues=issues)
