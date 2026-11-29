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

Before building: break each one down into a preset spec (layout, entry and exit, active-word treatment, beat reaction, layers and colour) and add the specs here. Claude can't watch video, so Ian either notes 1 to 2 lines per reference or drops screenshots or short screen recordings into `docs/refs/`.
