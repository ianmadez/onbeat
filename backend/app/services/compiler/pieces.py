"""Footage compiler: a cut list becomes small, frame-exact ffmpeg jobs.

The song is the clock. Every shot boundary is rounded to a frame once, and the
timeline is split into *pieces* that tile it exactly:

* ``body``  one shot on its own, with the beat move on it;
* ``cut``   the few frames around a cut where two shots share a transition.

Each piece is its own short ffmpeg run producing exactly ``frames`` frames, so
a song can have hundreds of cuts without opening hundreds of decoders in one
process, timing can't drift, and one unreadable moment can't take the whole
video down. ``engine.py`` runs them and joins the results.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from .transitions import TRANSITION_XFADE

#: Beat moves: decay time (s) and strengths.
KICK_DECAY = 0.2
PUNCH_BEAT = 0.055
PUNCH_CUT = 0.10
TILT = 0.032  # radians
SHAKE = 0.016  # of the frame width

#: Longest body rendered in one go (keeps filter expressions short).
MAX_BODY_SECONDS = 8.0
#: Sub-frames blended into each frame of a fast move: real motion blur.
BLUR = 8
#: Whips cross the whole frame in a few frames, so they need more in-between
#: steps or the blur shows as separate ghosts.
WHIP_BLUR = 16
#: How far a turn swings each side of the cut (radians).
TURN = 1.0


@dataclass(frozen=True)
class Shot:
    """One clip on the output timeline, in whole frames."""

    src: str
    start: int
    end: int
    source_in: float = 0.0
    available: float | None = None  # seconds of file after 0, when known
    rate: float = 1.0
    transition: str | None = None
    transition_frames: int = 0
    clip_id: str = ""

    @property
    def frames(self) -> int:
        return self.end - self.start


@dataclass(frozen=True)
class Piece:
    start: int  # first output frame
    frames: int
    a: Shot
    b: Shot | None = None
    kind: str = ""  # transition type, "" for a body
    hard_in: bool = False  # starts on a plain cut


def _fit_source(shot: Shot, head: int, fps: int) -> Shot:
    """Make sure the shot has footage before its start for the transition."""
    need = head / fps * shot.rate
    if shot.source_in >= need:
        return shot
    return replace(shot, source_in=need)


def plan_pieces(shots: list[Shot], fps: int) -> list[Piece]:
    """Tile the timeline with bodies and transitions, frame for frame."""
    shots = [s for s in shots if s.frames > 0]
    halves: list[int] = []  # half-length of the transition after shot i
    for i, s in enumerate(shots):
        if i + 1 >= len(shots) or not s.transition:
            halves.append(0)
            continue
        half = min(max(2, s.transition_frames // 2), s.frames // 2, shots[i + 1].frames // 2)
        halves.append(half if half >= 2 else 0)
    fitted = [_fit_source(s, halves[i - 1] if i else 0, fps) for i, s in enumerate(shots)]

    out: list[Piece] = []
    longest = max(1, int(MAX_BODY_SECONDS * fps))
    for i, s in enumerate(fitted):
        head = halves[i - 1] if i else 0
        first, last = s.start + head, s.end - halves[i]
        at = first
        while at < last:
            n = min(longest, last - at)
            if 0 < last - at - n < fps // 2:  # no crumbs
                n = last - at
            out.append(Piece(at, n, s, hard_in=at == s.start and i > 0))
            at += n
        if halves[i]:
            out.append(Piece(s.end - halves[i], 2 * halves[i], s, fitted[i + 1], s.transition or ""))
    return out


# ── beat moves ─────────────────────────────────────────────────────────────


def kicks_for(piece: Piece, beats: list[float], fps: int) -> list[tuple[int, float, int]]:
    """``(frame in piece, strength, side)`` for each beat inside a body.

    A beat whose move would run into the end of the piece is skipped, so shots
    are always back at rest when a transition starts.
    """
    decay = round(KICK_DECAY * fps)
    out: dict[int, tuple[int, float, int]] = {}
    for k, beat in enumerate(sorted(beats)):
        f = round(beat * fps) - piece.start
        if 0 <= f and f + decay // 2 <= piece.frames:
            out[f] = (f, 1.0, 1 if k % 2 else -1)
    if piece.hard_in:
        for f in [f for f in out if f <= 2]:
            del out[f]
        out[0] = (0, PUNCH_CUT / PUNCH_BEAT, 1 if piece.start % 2 else -1)
    return [out[f] for f in sorted(out)]


def camera(zoom: str, angle: str = "0", dx: str = "0", dy: str = "0") -> str:
    """Zoom / rotate / shift the frame with sub-pixel precision.

    Expressions may use ``(in-1)``, the 0-based frame number. ``perspective``
    keeps the frame size fixed (resizing per frame crashes filters downstream)
    and samples between pixels, so slow moves don't jitter like ``zoompan``.
    """
    pre = f"st(0,{zoom});st(1,{angle});"

    def corner(sx: str, sy: str) -> tuple[str, str]:
        x, y = f"({sx}W/2)", f"({sy}H/2)"
        return (
            f"{pre}W/2+({x}*cos(ld(1))-{y}*sin(ld(1)))/ld(0)+({dx})",
            f"{pre}H/2+({x}*sin(ld(1))+{y}*cos(ld(1)))/ld(0)+({dy})",
        )

    parts = []
    for i, (sx, sy) in enumerate((("-", "-"), ("", "-"), ("-", ""), ("", ""))):
        ex, ey = corner(sx, sy)
        parts.append(f"x{i}='{ex}':y{i}='{ey}'")
    return "perspective=" + ":".join(parts) + ":sense=source:eval=frame:interpolation=linear"


def beat_filter(kicks: list[tuple[int, float, int]], effect: str, fps: int) -> str | None:
    """The footage's move on each beat, or ``None`` when nothing moves."""
    if not kicks or effect == "none":
        return None
    d = max(2, round(KICK_DECAY * fps))
    n = "(in-1)"

    def total(signed: bool) -> str:
        return "+".join(
            f"{amp * (side if signed else 1):.3f}*between({n},{f},{f + d})*pow(1-({n}-{f})/{d},2)"
            for f, amp, side in kicks
        )

    zoom = f"(1+{PUNCH_BEAT}*({total(False)}))"
    if effect == "tilt":
        # zoom in just enough that the tilted frame still covers the corners
        angle = f"{TILT}*({total(True)})"
        cover = f"(cos({angle})+H/W*abs(sin({angle})))"
        return camera(f"{zoom}*{cover}", angle)
    if effect == "shake":
        wobble = f"W*{SHAKE}*({total(True)})"
        return camera(zoom, "0", f"{wobble}*cos({n}*2.4)", f"{wobble}*sin({n}*1.9)")
    return camera(zoom)


# ── ffmpeg jobs ────────────────────────────────────────────────────────────


def _input(shot: Shot, source: float, frames: int, fps: int) -> list[str]:
    """Input options reading ``frames`` frames from ``source`` seconds.

    Footage that runs out loops, so a short clip never freezes the video.
    """
    need = (frames + 2) / fps * shot.rate
    args: list[str] = []
    if shot.available:
        if source >= shot.available - 1.0 / fps:
            source %= max(shot.available, 1.0 / fps)
        if source + need > shot.available:
            args += ["-stream_loop", "-1"]
    return [*args, "-ss", f"{max(0.0, source):.4f}", "-t", f"{need + 0.2:.4f}", "-i", shot.src]


#: Every piece carries the same colour tags. If they differ (one clip has them,
#: the next doesn't), ffmpeg restarts the filters where the pieces join, frame
#: numbers begin at 0 again and the video comes out short.
TAGS = "setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709"


def _normalise(width: int, height: int, fps: int, frames: int, rate: float) -> str:
    """Any footage in, exactly ``frames`` canvas-sized frames out."""
    speed = f"/{rate:g}" if abs(rate - 1.0) > 1e-6 else ""
    return (
        f"setpts=(PTS-STARTPTS){speed},fps={fps}:start_time=0,"
        "scale=w='if(gt(sar,0),trunc(iw*sar/2)*2,iw)':h=ih,setsar=1,"
        f"scale={width}:{height}:force_original_aspect_ratio=increase:force_divisible_by=2:out_range=tv,"
        f"crop={width}:{height},setsar=1,format=yuv420p,{TAGS},"
        f"tpad=stop=-1:stop_mode=clone,trim=end_frame={frames},setpts=N/({fps}*TB)"
    )


def _finish(frames: int, fps: int) -> str:
    return f"tpad=stop=-1:stop_mode=clone,trim=end_frame={frames},setpts=N/({fps}*TB),format=yuv420p,{TAGS}"


def _blurred(move: str, fps: int, steps: int = BLUR) -> str:
    """Run ``move`` at ``steps`` times the frame rate and blend back down."""
    return (
        f"fps={fps * steps},{move},tmix=frames={steps},"
        f"select='eq(mod(n,{steps}),{steps - 1})',setpts=N/({fps}*TB),fps={fps}"
    )


def transition_graph(kind: str, frames: int, width: int, height: int, fps: int) -> str:
    """Filter graph from ``[a][b]`` (``frames`` each) to ``[t]``."""
    half = frames // 2
    mid = half * BLUR
    # both shots back to back, changing on the cut
    joined = (
        f"[a]trim=end_frame={half},setpts=N/({fps}*TB)[a1];"
        f"[b]trim=start_frame={half},setpts=N/({fps}*TB)[b1];"
        "[a1][b1]concat=n=2:v=1:a=0,"
    )
    if kind in ("whipLeft", "whipRight", "whipUp"):
        fine = frames * WHIP_BLUR
        p = f"((n+0.5)/{fine})"
        ease = f"if(lt({p},0.5),4*pow({p},3),1-pow(2-2*{p},3)/2)"
        if kind == "whipUp":
            join, crop = "[a][b]vstack", f"crop={width}:{height}:0:'ih/2*({ease})'"
        elif kind == "whipLeft":
            join, crop = "[a][b]hstack", f"crop={width}:{height}:'iw/2*({ease})':0"
        else:
            join, crop = "[b][a]hstack", f"crop={width}:{height}:'iw/2*(1-({ease}))':0"
        # soften along the move while it's fast, to close the last small steps
        size = max(2, (height if kind == "whipUp" else width) // 90)
        smear = f"avgblur=sizeX={1 if kind == 'whipUp' else size}:sizeY={size if kind == 'whipUp' else 1}"
        smear += f":enable='between(n,{fine * 3 // 10},{fine * 7 // 10})'"
        return f"{join},{_blurred(f'{crop},{smear}', fps, WHIP_BLUR)}[t]"
    n = "(in-1)"
    before, after = f"pow({n}/{mid},3)", f"pow(1-({n}-{mid})/{mid},3)"
    if kind in ("turnLeft", "turnRight"):
        side = 1 if kind == "turnRight" else -1
        angle = f"if(lt({n},{mid}),{side * TURN:g}*{before},{-side * TURN:g}*{after})"
        zoom = f"(cos({angle})+H/W*abs(sin({angle})))"
        return f"{joined}{_blurred(camera(zoom, angle), fps)}[t]"
    if kind == "zoomThrough":
        return f"{joined}{_blurred(camera(f'if(lt({n},{mid}),1+1.6*{before},1+0.8*{after})'), fps)}[t]"
    if kind == "flash":
        return (
            f"{joined}eq=brightness='if(gte(n,{half}),0.5*pow(1-(n-{half})/{half},2),0)':eval=frame[t]"
        )
    if kind == "glitch":
        a, b = half - max(1, half // 2), half + max(1, half // 2)
        s = max(4, width // 45)
        jump = f"if(between({n},{a},{b}),W*0.02*if(mod({n},2),1,-1),0)"
        return (
            f"{joined}{camera(f'if(between({n},{a},{b}),1.06,1)', '0', jump)},"
            f"chromashift=cbh=-{s}:crh={s}:enable='between(n,{a},{b})',"
            f"noise=alls=24:allf=t:all_seed=7:enable='between(n,{a},{b})'[t]"
        )
    name = TRANSITION_XFADE.get(kind, "fade")
    return f"[a][b]xfade=transition={name}:duration={frames / fps:.4f}:offset=0[t]"


def piece_command(
    piece: Piece,
    out: str | Path,
    *,
    width: int,
    height: int,
    fps: int,
    beats: list[float],
    beat_effect: str = "punch",
    ffmpeg: str = "ffmpeg",
    threads: int = 4,
) -> list[str]:
    a, n = piece.a, piece.frames

    def at(shot: Shot) -> float:
        return shot.source_in + (piece.start - shot.start) / fps * shot.rate

    cmd = [ffmpeg, "-y", "-nostdin", "-v", "error", "-threads", str(threads)]
    cmd += _input(a, at(a), n, fps)
    if piece.b is None:
        move = beat_filter(kicks_for(piece, beats, fps), beat_effect, fps)
        chain = _normalise(width, height, fps, n, a.rate) + (f",{move}" if move else "")
        graph = f"[0:v:0]{chain},{_finish(n, fps)}[v]"
    else:
        cmd += _input(piece.b, at(piece.b), n, fps)
        graph = (
            f"[0:v:0]{_normalise(width, height, fps, n, a.rate)}[a];"
            f"[1:v:0]{_normalise(width, height, fps, n, piece.b.rate)}[b];"
            f"{transition_graph(piece.kind, n, width, height, fps)};"
            f"[t]{_finish(n, fps)}[v]"
        )
    return [
        *cmd,
        "-filter_complex", graph, "-map", "[v]", "-an", "-sn", "-dn",
        "-frames:v", str(n),
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "15", "-bf", "0",
        "-pix_fmt", "yuv420p", "-r", str(fps), "-video_track_timescale", str(fps * 1000),
        "-map_metadata", "-1", str(out),
    ]  # fmt: skip
