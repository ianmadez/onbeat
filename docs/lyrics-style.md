# Lyric style engine (Phase 1)

Goal: lyrics on the 1080x1920 reels look designed, not like subtitles. Fonts can come from the internet while the app runs.

## Why they look bad today
`compiler/ass_generator.py` writes one `Default` style and re-emits the growing line once per word. There is no per-word animation, no highlight, no glow, no motion, and `text_align`, `karaoke` and `highlight_color` are ignored. Font names often fall back to Arial (see [audit](audit-2026-11-30.md#p0-broken-now)).

## Plan
1. **Per-word events with absolute positions.** Lay out the line once (measure with Pillow `ImageFont.getlength` on the real font file), then emit each word as its own `Dialogue` with `\pos(x,y)`. Each word can then animate on its own while the others stay put.
2. **Animation vocabulary** (all libass-native), driven by beat and word times:
   - pop: `\fscx130\fscy130\t(0,120,\fscx100\fscy100)`
   - fade or blur in: `\fad(80,0)\blur6\t(0,150,\blur0)`
   - active-word highlight: `\1c` swap or `\t` colour on the word currently being sung
   - beat punch: a scale or `\frz` kick on downbeats from the beat grid
   - glow: a duplicate layer underneath with `\bord12\blur10\3c&accent&\alpha&H80&`
   - slide or rise: `\move(x,y+40,x,y,0,150)`
3. **Presets** as data, not code: `LyricPreset` (font, sizes, colours, layers, entry and exit animation, highlight mode, max words per line, case). It lives in `backend/app/templates/lyric_presets/*.json`, and templates pick one by default while the user can switch.
4. **Line breaking for vertical video:** cap the width at about 80% of the canvas, at most 2 lines, and balance them so you don't get one long line over one short one.
5. **Tests:** snapshot the generated `.ass` for each preset, plus one smoke render per preset (`scripts/smoke_render.py`).

## Online fonts
- **Source:** Fontsource (Google Fonts, OFL), no key. List from `https://api.fontsource.org/v1/fonts`, files from `https://cdn.jsdelivr.net/fontsource/fonts/<id>@latest/latin-<weight>-normal.ttf`. *Check both endpoints before building on them.*
- **Backend:** `GET /api/fonts` (local and online, cached list), `POST /api/fonts/{id}` downloads to `storage/fonts/<id>/` and reads the family name with fontTools. `build_ffmpeg_command` points `fontsdir` at a per-render folder holding bundled, user and downloaded fonts (libass takes one dir, so copy or hardlink).
- **Frontend:** font picker with search. The preview loads the same file through `@font-face` from `/api/fonts/{id}/file`, so preview and export match.
- **User fonts:** drag a `.ttf` or `.otf` into the picker and it's saved to `storage/fonts/user/`.
- **Offline:** downloaded fonts keep working and the picker hides online-only entries.

## Target: native 9:16 (1080x1920)
Confirmed by Ian 2026-11-30. 16:9 is a later output preset.

## Reference looks (from Ian, 2026-11-30)
Every preset takes on the font the user picked, so the motion and layout carry the look, not a fixed typeface.
1. https://www.youtube.com/watch?v=JPyOYoNleFo
2. https://www.youtube.com/watch?v=nrcTcekt7rA
3. https://www.youtube.com/watch?v=6So1S_KimF8
4. https://www.youtube.com/watch?v=TlmrmBr1Sno
5. https://www.youtube.com/watch?v=VZuLielE7Lc

Analysed 2026-11-30 from contact sheets (`docs/refs/<id>_overview.jpg` is a frame every ~12 s, `_motion.jpg` is 5 fps over 4 s; both are gitignored). All five are 16:9, so the layouts below are adapted to 1080x1920.

### What they all share
- **Words build on in sync with the vocal.** The line grows word by word, and nothing is shown before it's sung.
- **One accent at a time.** The newest or most stressed word gets the accent treatment and earlier words calm down.
- **Hard clears.** A phrase stays up until the next phrase starts, then the frame clears completely. No scrolling.
- **The background moves but text stays readable:** thick outline or shadow, or high-contrast flat colour.

### Preset 1: `grain-stamp` (JID "Animals")
- Small condensed caps, white, **left-aligned** at about 40% height, one line that grows to about 85% of the width.
- Words appear on their start time with a 40 ms fade and slight blur (`\fad(40,0)\blur2`), so each one looks stamped on.
- **Emphasis words** (held longer than 0.35 s, or the last word of a phrase) render about 1.3x bigger and bolder inline ("dreadlock**NESS**").
- ~~Frame treatment: film grain, mono.~~ Dropped 2026-11-30: presets never repaint the user's footage.

### Preset 2: `hero-word` (JID "Lauder")
- Two colours: accent cream-lime `#F2FF8C` and ink (black, or `#9B7BFF` on dark footage).
- **Line mode:** 2 to 4 lines of heavy caps, the whole block tilted -3° to -8° (`\frz`), with a slight shear (`\fax`) for the warped feel. Some lines are italic. The newest word flips colour.
- **Hero mode:** when a word is held longer than 0.45 s, it fills about 90% of the width alone, with the phrase so far running small underneath.
- **Side caption:** the phrase rotated 90° (`\frz90`), small, along the left edge.
- **Slice glitch** on some hero words: 3 to 5 horizontal `\clip` bands of the same word, offset ±20 px and alternating colours for 2 to 3 frames.

### Preset 3: `accent-build` (Young Nudy "Judy")
- Rounded sans, sentence case, **centred in the top third**, at most 2 balanced lines.
- Earlier words are white and **the newest word is the accent colour** (gold `#FFB43C`), switching back to white when the next word lands.
- Dark 4 px outline plus a soft shadow. Slight per-word baseline jitter (±3 px, seeded) gives a hand-placed feel.
- The calmest preset, and a good default for readability.

### Preset 4: `confetti-type` (JID "Sun")
- Mono or typewriter style (fits Courier-like fonts, but works with any), bold, a **centred 3 to 4 line block**.
- **Every word gets its own pastel** from a seeded palette (`#9FF5D0 #FFE38A #B7A6FF #FF9FB0 #8FD3FF #F2F2F2`). Colour is set by word index, so renders are repeatable.
- ±4 px baseline jitter per word, a thick black outline and a drop shadow. A thin underline sometimes appears under the newest word.
- The block fills up as words are sung and clears when it's full or the phrase ends.

### Preset 5: `echo-stack` (JID "32 Freestyle")
- The same palette idea as `hero-word`: lime `#E8FF8A` and violet `#9B7BFF` on dark.
- **Echo stack:** a held word repeats 4 to 5 times vertically, alternating lime and violet, with alpha dropping toward the top (the newest copy at the bottom is solid) and a slight perspective squash (`\fscy` stepping down). Each copy appears about 40 ms after the last, like a trail.
- **Hero word** as in preset 2, slightly stretched vertically (`\fscy115`).
- **Running caption** at the bottom: the full phrase, small italic lime caps, always visible.
- Phrase lines mix italic and upright, with the last word of a phrase in violet.

## Status (2026-11-30)
Built in `backend/app/services/compiler/lyric_presets.py`. Picked by the `lyric_preset` select that every template now shows (default `accent-build`), and stored as `LyricStyle.preset`. `None` keeps the old plain renderer.
- Preview any font: `cd backend; venv/Scripts/python scripts/preview_presets.py --font "Bebas Neue"` writes contact sheets to `storage/temp/presets/`.
- Sizes fit the phrase to a share of the 9:16 width (min and max limits), so thin and wide fonts read alike. `font_size` only nudges it (84 = neutral).
- **Beat sync (2026-11-30):** `Timeline.beats` holds the song's detected beats for the snippet (set in `/api/timeline/generate`).
  - **Beat move:** `pieces.beat_filter` punches, tilts or shakes the footage on each beat (`Timeline.beatEffect`), before the lyrics are drawn, so text stays steady.
  - **Lyric kick:** each visible word kicks 8% taller and up to 3% wider on every beat (any wider and words touch). Hero and echo words and captions don't kick (the punch carries them).
- **Layout rules** (tested for every preset): no word leaves the frame, touches its neighbour or sits in the caption area; two phrases never overlap. `verticalAlign` moves a whole look up or down.
- Still to do: strongest-onset cut picking.

## How the presets map to code
- **Emphasis detection** (pure, testable): `held = word.end - word.start`, `long_word = len(text) >= 6`, `phrase_end`, `on_downbeat` (beat within 60 ms). Presets pick per-word treatments from those flags, with no randomness except seeded jitter and colour.
- **Layout:** measure words with Pillow on the actual font file so `\pos` placement and wrapping match libass.
- **Everything is libass-native:** `\pos \fad \blur \frz \fax \fscx \fscy \clip \1c \alpha \t`. The two things ASS can't do (true mesh warp and grain) are approximated with shear and rotation, and grain is an ffmpeg video filter on the frame, not the text.
- **Font:** every preset uses the user's font. Presets only set weight, case, size ratios and colours.
