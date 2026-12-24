# Architecture

```
Browser (React wizard, :5173 in dev)
   │  axios → VITE_API_BASE (default http://localhost:8000)
FastAPI (backend/app/main.py)
   ├─ /api/audio     upload → analyze job (in-memory) → poll
   ├─ /api/footage   upload / yt-dlp download / list
   ├─ /api/timeline  templates, generate, validate, render job (SQLite)
   └─ /api/render    poll status, download MP4
```

## Pipeline
1. **Upload.** `services/library.py` writes the file plus a `.json` sidecar to `storage/uploads/{audio,footage}/`.
2. **Analyze** (`services/audio/analysis.py`, background task):
   beats and BPM (librosa) first, then demucs isolates the vocals (kept as FLAC in `storage/cache/vocals`), then faster-whisper `small.en` hears them in 7 to 12 s windows (`voice.py` finds where the singing is) and whisperx pins each word. A failed transcription is a warning, not an error: the song stays usable and lyrics can be typed. Typed lyrics go through `transcriber.align_lyrics` (`POST /api/audio/{id}/align`).
3. **Generate.** `POST /api/timeline/generate` builds a `TemplateContext` (canvas, beats, words, footage) and a template in `templates/` returns a `Timeline`.
4. **Edit.** The frontend edits the `Timeline` JSON directly (lyrics, cuts, style).
5. **Render** (`services/renderer/engine.py`, one at a time):
   - `filter_builder.shots_from` turns clips into whole-frame shots that touch;
   - `pieces.py` cuts the timeline into short pieces (shot bodies with the beat move, and transitions), a few ffmpeg processes render them in parallel, and every piece's frame count is checked;
   - `ass_generator` + `lyric_presets` write `lyrics.ass`, `fonts.fonts_for_render` copies only the fonts used, under safe names;
   - `final_command` joins the pieces, burns the lyrics and adds the song in one pass inside the work folder. The MP4 moves to `storage/outputs` only once it's complete. `quality="preview"` does the same at half size.

## Data contract
`Timeline` is the single source of truth: `backend/app/models/timeline.py` (pydantic, camelCase over the wire) mirrors `frontend/src/types/timeline.ts` and `docs/schema/timeline.schema.json` (`backend/scripts/export_schema.py`). `frontend/scripts/roundtrip-check.mjs` checks they agree.

## Templates
`beat_cut`, `hard_cut`, `rhythm_banner`, `stacked_cluster`, `titan_kinetic`, `type_roulette`. All of them register through `templates/base.py` `register()` and use its helpers (`assemble`, `common_specs`, `lyric_line`). They only choose words and settings; `assemble` does the cuts, transitions and beat moves the same way for all of them.

## State
| What | Where | Survives restart |
| :--- | :--- | :--- |
| Uploads | `storage/uploads/` + sidecar JSON | yes |
| Analysis results | `storage/cache/analysis` by content hash (running jobs: in memory) | finished ones |
| Render jobs | SQLite `onbeat.db` | yes |
| Outputs | `storage/outputs/` | yes |

In development `storage/` is under `backend/`; the installed app sets `ONBEAT_STORAGE`.
