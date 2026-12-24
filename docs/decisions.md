# Decisions

Newest first. One entry per choice: what, why, what we gave up.

## 2026-12-24: One Onbeat.exe in Rust; Python keeps the audio AI and the video engine
**What:** `desktop/` is a small Rust program (tao + wry for the window, ureq for downloads, zip, windows-sys; pinned in `desktop/Cargo.lock`). It replaces the .bat files and PowerShell scripts. The audio AI installs while Onbeat is already open.
**Why:** One thing to double-click, its own window, downloads that resume, updates from inside the app.
**Gave up:** a Rust web server in front of Python that closes it when idle. The server alone is small; the listening models are what holds memory, so those are let go after 5 idle minutes instead. No code signing, so SmartScreen asks once.

## 2026-12-24: "Best" listening is Whisper large-v3-turbo, and it's opt-in
**What:** Standard stays Whisper small. Best downloads about 1.6 GB on first use and is suggested only from 5.5 GB of graphics memory. No new packages.
**Why:** It hears some songs better and some not (on the test song it fixed a few lines and broke others), and it is slower on a small card.
**Gave up:** picking it automatically.

## 2026-12-24: Look previews are real renders
**What:** The Style step shows 3 s from the real renderer for each look. The CSS sketch only fills in until it's ready, or when there are no words or footage yet.
**Why:** The sketch never matched the export exactly, least of all with palettes, big words and other shapes.
**Gave up:** about 1.5 s of work per look when something changes.

## 2026-12-24: Projects are plain JSON files, saved by themselves
**What:** One file per song upload in `storage/projects`, no Save button. A project whose song was deleted isn't listed.
**Why:** Closing the window used to lose the part, lyrics and style.
**Gave up:** named versions and undo history.

## 2026-12-24: Square and wide videos keep the lyrics in a centre column
**What:** The looks are laid out as for 9:16 in a centred column 80% of the height wide.
**Why:** One layout to tune, and lines stay short enough to read.
**Gave up:** using the full width of a 16:9 frame.

## 2026-12-24: Only the picked part of the song is listened to
**What:** Upload finds the beat only. Pressing Next on the Song step writes out the lyrics of the chosen part, in the background, while the artist picks footage and style. Heard stretches are cached and joined when the part moves; "Whole song" still works.
**Why:** Ian: listening to a whole song for a 15 s video wasted minutes (about 5 on a GTX 1650, now about 1).
**Gave up:** lyrics for the whole song up front, and starting the part where the singing starts. It now starts at the loudest stretch.

## 2026-12-24: Finished videos come from the render table
**What:** The Finished videos tab lists `done` renders whose file is still in `storage/outputs`. Previews are left out.
**Why:** Everything needed was already stored, so older exports show up too.

## 2026-12-24: The audio AI stays in Python; Rust is for the app around it
**What:** A future Rust `Onbeat.exe` handles the window, packages, updates and server. Separation, transcription, alignment and beats stay in Python.
**Why:** Ian: accuracy first. In Mark-X the Rust whisper port had more word errors (13.7% against 12.1%).

## 2026-12-24: Footage renders as short pieces, then joins
**What:** Each shot and each transition is its own small ffmpeg job (`compiler/pieces.py`), checked for its exact frame count, then joined with the lyrics and song. Clips that run out loop. Replaces the single giant `filter_complex`.
**Why:** One process with hundreds of inputs crashed, drifted off the beat and froze during crossfades. Pieces run in parallel, a bad clip can be named, and transitions use moving footage on both sides.
**Gave up:** one extra (near-lossless) encode of the footage.

## 2026-12-24: One video is enough; every cut jumps to another moment
**What:** `cut_slots` makes the shots from the beats (about one a second by default) and `footage_track` picks a different part of the footage for each. Transitions: whip, turn, zoom, flash, glitch and the soft ones.
**Why:** One slot per clip meant one long video became one uncut shot.

## 2026-12-24: Lyrics are heard in short windows, and typed lyrics are timed for you
**What:** Whisper gets 7 to 12 s windows of the vocal stem instead of the whole song. Typed or pasted lyrics are matched to the vocal by forced alignment, with tap-along as the manual way.
**Why:** Whole-song decoding skipped verses silently. Nobody should have to type in timings.
**Also:** GTX 16xx cards use `int8_float32`: half precision is broken on them and hung for minutes.

## 2026-12-24: yt-dlp gets its solver packages: `yt-dlp-ejs` 0.9.0 and `deno` 2.9.10
**What:** Both pinned from PyPI (deno adds about 43 MB), yt-dlp to 2026.12.12. `pillow` is now listed directly (it was already installed).
**Why:** YouTube needs a JavaScript engine to list all formats, and end users don't have one.

## 2026-11-30: Lyric presets never repaint the footage; the beat drives the edit
**What:** The footage comes from the artist (often YouTube), so presets only style the words. grain-stamp's forced mono grain was removed. The song's beats now drive a footage punch-in (harder on cuts) and a lyric kick.
**Why:** Ian: the feature is "your lyrics over your chosen footage", and cuts and beats should hit harder.
**Gave up:** the full Animals film look. That could come back later as an opt-in "footage look" that's separate from lyric style.

## 2026-11-30: Short clips hold their last frame instead of shrinking the edit (replaced 2026-12-24: they loop)
**What:** A clip shorter than its beat slot plays from 0 and freezes on its last frame until the cut.
**Why:** The old clamp made the video shorter than the song and broke the beat grid.
**Gave up:** nothing. A loop or slow-motion option can come later.

## 2026-11-30: fontTools reads font family names; deps are pinned in `requirements.lock`
**What:** `fonttools` added (the hand-written parser was broken). `requirements.lock` is `pip freeze` from the working venv, with whisperx pinned to commit `2cfd7b7`. Dev deps are in `requirements-dev.txt`.
**Why:** libass matches on the internal family name ("Most Wazted", not "MostWanted"), and one-click installs need reproducible versions.

## 2026-11-30: Distribution is GitHub Releases plus a static landing page, not Firebase
**What:** Landing and download page on a free static host. The app zip lives on GitHub Releases. Donations go through Ko-fi or GitHub Sponsors.
**Why:** The app runs locally (torch, demucs, ffmpeg), so the only thing to host is the download. Releases give free bandwidth and versioned assets. Firebase Storage needs the paid Blaze plan for new buckets and bills for egress, so a popular release would cost money.
**Gave up:** download analytics beyond GitHub's counts. Details: [hosting.md](hosting.md).

## 2026-11-30: Lyrics stay on ASS/libass, with a much richer generator
**What:** Improve `ass_generator` (per-word events, `\t` transforms, `\fad`, `\blur`, layered glow, multiple styles) before considering a Pillow or Remotion text renderer.
**Why:** It stays inside one ffmpeg pass, it's fast on CPU and it needs no Node at runtime. libass can do far more than the generator uses today.
**Gave up:** arbitrary shaders and gradients inside letters. Revisit if presets hit that ceiling. Details: [lyrics-style.md](lyrics-style.md).

## 2026-11-30: Online fonts come from Fontsource, cached in `storage/fonts`
**What:** Fetch TTFs for Google Fonts families from the Fontsource CDN when a user picks one, then pass a merged `fontsdir` to libass.
**Why:** No API key, direct TTF URLs and OFL licences, and the browser preview can load the same family.
**Gave up:** commercial fonts. Users can still drop their own files in.

## License: open
MIT is the likely pick: simplest for artists and contributors. Check the licences of bundled fonts before release (`backend/app/assets/fonts/` has four display fonts of unknown licence).
