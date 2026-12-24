# CLAUDE.md: Onbeat

Open source, local-first app: an artist drops in their song, pulls footage from YouTube (or uploads it), and gets a 9:16 lyric video with cuts and punches on the song's beats and an animated lyric preset over the footage. Lyric presets style the words only and never repaint the footage. Built for artists, most of whom don't code. Free to use, with a donation link.

Ian is a developer: keep it short and plain. Start each session with `ROADMAP.md`, then open only the `docs/` file for the task at hand.

## Hard rules
1. **Non-coders first.** Every change has to keep the one-click install and the single-window app working (`docs/install.md`). End users never need Node, git or a terminal.
2. **Local and free.** No paid APIs and no accounts. Network is only for downloading models, fonts and updates, and every download is cached under `storage/`.
3. **Deterministic templates.** A template is a pure function of its context: no randomness and no wall clock. Same input, same `Timeline`.
4. **Cache heavy work by content hash.** Separation, transcription, beats, fonts. Never redo a song you've already analysed.
5. **Check before you install.** New Python or npm deps need pinning in `backend/requirements.txt` / `package-lock.json` and a line in `docs/decisions.md`.
6. **Don't lecture.** Status, what you did, what's next, what you need.

## Where things are
| Area | Location |
| :--- | :--- |
| Plan and status | `ROADMAP.md` (links to every task doc) |
| How it fits together | `docs/architecture.md` |
| Why things are the way they are | `docs/decisions.md` |
| API | `backend/app/api/` (FastAPI, port 8000) |
| Audio analysis | `backend/app/services/audio/` (demucs → faster-whisper/whisperx → librosa) |
| Templates | `backend/app/templates/` (context → `Timeline`) |
| Compiler | `backend/app/services/compiler/` (`Timeline` → ASS + ffmpeg `filter_complex`) |
| Render | `backend/app/services/renderer/engine.py` |
| Timeline schema | `backend/app/models/timeline.py` ⇄ `frontend/src/types/timeline.ts` ⇄ `docs/schema/` (keep all three in sync) |
| UI | `frontend/src/` (React 19 + Vite + Tailwind 4) |
| Desktop app | `desktop/` (Rust: window, setup, updates, starts Python) |

## Running it
`start.bat` in the root starts the backend (:8000) and frontend (:5173) and opens the app.

## Checking work
Ian does the visual walk. Claude reads the changed paths end to end, then runs:
- `cd backend; .\venv\Scripts\python -m pytest -q`
- `cd frontend; npm run build` (runs `tsc -b`)
- `node frontend/scripts/roundtrip-check.mjs` after any schema change
- `node --experimental-strip-types frontend/scripts/lyrics-check.mjs` after touching `frontend/src/lib/lyrics.ts`

Say plainly what you could not verify.

## Code
- Python 3.11, type hints, pydantic v2 `CamelModel` for anything crossing the API.
- Heavy imports (torch, demucs, whisper) stay inside functions, never at module import time.
- ffmpeg paths in filters go through `_escape_filter_path`. Test on Windows paths.
- Small commits. Never commit `storage/`, `venv/`, `node_modules/`, `dist/` or model weights.
