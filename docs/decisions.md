# Decisions

Newest first. One entry per choice: what, why, what we gave up.

## 2026-11-30: Lyric presets never repaint the footage; the beat drives the edit
**What:** The footage comes from the artist (often YouTube), so presets only style the words. grain-stamp's forced mono grain was removed. The song's beats now drive a footage punch-in (harder on cuts) and a lyric kick.
**Why:** Ian: the feature is "your lyrics over your chosen footage", and cuts and beats should hit harder.
**Gave up:** the full Animals film look. That could come back later as an opt-in "footage look" that's separate from lyric style.

## 2026-11-30: Short clips hold their last frame instead of shrinking the edit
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
