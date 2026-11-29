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
   demucs `htdemucs` isolates vocals → faster-whisper `small.en` word timestamps → whisperx alignment → librosa beat grid and BPM.
3. **Generate.** `POST /api/timeline/generate` builds a `TemplateContext` (canvas, beats, words, footage) and a template in `templates/` returns a `Timeline`.
4. **Edit.** The frontend edits the `Timeline` JSON directly (lyrics, cuts, style).
5. **Render** (`services/renderer/engine.py`):
   - `ass_generator.build_ass` turns `LyricTrack` into an `.ass` file (libass);
   - `filter_builder.build_ffmpeg_command` builds per-clip `scale/crop/fps/tpad` chains, then `xfade` or `concat`, then `subtitles=` with `fontsdir=backend/app/assets/fonts`, then the audio bed with a limiter;
   - ffmpeg runs with `-progress pipe:1` and progress goes into the SQLite `renders` table.

## Data contract
`Timeline` is the single source of truth: `backend/app/models/timeline.py` (pydantic, camelCase over the wire) mirrors `frontend/src/types/timeline.ts` and `docs/schema/timeline.schema.json` (`backend/scripts/export_schema.py`). `frontend/scripts/roundtrip-check.mjs` checks they agree.

## Templates
`beat_cut`, `hard_cut`, `rhythm_banner`, `stacked_cluster`, `titan_kinetic`, `type_roulette`. All of them register through `templates/base.py` `register()` and use its helpers (`lyric_line`, `beat_slots`, `scatter_footage_clips`).

## State
| What | Where | Survives restart |
| :--- | :--- | :--- |
| Uploads | `storage/uploads/` + sidecar JSON | yes |
| Analysis results | in-memory `_JOBS` dict | **no** (see audit) |
| Render jobs | SQLite `onbeat.db` | yes |
| Outputs | `storage/outputs/` | yes |

Note: `REPO_ROOT` in `core/config.py` actually resolves to `backend/`, so today all of this lives under `backend/storage/`, not the root `storage/`. See the audit.
