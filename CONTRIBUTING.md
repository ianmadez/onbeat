# Contributing to Onbeat

Thanks for helping. Onbeat is a free, local lyric-video maker for artists, MIT licensed. Contributions from people who make music are especially welcome, because you can tell when a word lands wrong.

## Run it from source (Windows)
```powershell
cd backend; python -m venv venv; .\venv\Scripts\pip install -r requirements-dev.txt; cd ..
.\start.bat   # backend :8000 + frontend :5173, opens the app
```
Needs `ffmpeg` on PATH. Read [docs/architecture.md](docs/architecture.md) for how it fits together.

Before opening a PR:
```powershell
cd backend; .\venv\Scripts\python -m pytest -q
cd frontend; npm run build; npm run lint
```

## Adding a lyric style
A style has two halves that should look alike:

1. **Export (libass)** in `backend/app/services/compiler/lyric_presets.py`
   - Write `def my_style(track, ctx, ev)`. Use `phrases_of(...)` to get timed phrases. Split words (`W.joined`) are already handled by `gaps()` / `joined_text()`.
   - Lay words out with `fit`, `wrap` / `balanced_two` and `row_x`, then `ev.add(start, end, tags, text)` with ASS override tags (`\pos \fad \t \fscx \1c \blur ...`).
   - Keep it deterministic: use `seeded(index, "salt")`, never `random`.
   - Register it in `RENDERERS` and `PRESETS`, and add it to the `LyricStyle.preset` literal in `backend/app/models/timeline.py`.
2. **Preview (browser)** in `frontend/src/components/Lyric/LyricPreview.tsx` plus `presets.ts` (name and blurb), and the `LyricPreset` type in `frontend/src/types/timeline.ts`.
3. **Check it**: `cd backend; venv/Scripts/python scripts/preview_presets.py --font Anton --only my-style` writes a contact sheet to `storage/temp/presets/`. Add your style to the parametrized tests in `backend/tests/test_lyric_presets.py`.

Open the PR with a contact sheet screenshot so we can see it.

## Other places to help
- **Beat and flow detection** (`backend/app/services/audio/`): downbeats, onset strength, syllable timing.
- **Footage matching**: colour extraction, face and motion awareness.
- **Mac and Linux packaging**: see [docs/install.md](docs/install.md).
- **Testing**: run it on your machine and file issues with the song or clip that broke it.
- **Design, docs, translations.**

## Ground rules
- Keep it free and local: no paid APIs, no accounts.
- Only add fonts or assets whose licence allows redistribution.
- Small PRs with a clear "why" get merged fastest.

The Windows app around it (`desktop/`, Rust) is only needed for releases: `cd desktop; cargo test`. See [docs/install.md](docs/install.md).
