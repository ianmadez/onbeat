# One-click install (Phase 2)

Target: an artist downloads a zip, double-clicks one file, and the app opens in their browser. No Python, Node, git or terminal knowledge needed.

## Shape of the release zip
```
Onbeat/
  Start Onbeat.bat     ← the only thing users touch
  Update Onbeat.bat
  app/                 backend + prebuilt frontend/dist (no node_modules)
  tools/uv.exe         Astral uv, about 30 MB
  tools/ffmpeg.exe     static build
```

## What `Start Onbeat.bat` does
1. First run only: `uv python install 3.11`, then `uv venv`, then `uv pip install -r requirements.lock` with the torch index picked by `nvidia-smi` (CUDA if it's there, CPU if not). Show plain-English progress ("Downloading the lyric reader, about 1.5 GB…").
2. Run `uvicorn app.main:app --host 127.0.0.1 --port 8000`.
3. Open `http://127.0.0.1:8000` once `/api/health` answers.

FastAPI serves `frontend/dist` with `StaticFiles(html=True)` on the same port, so there's one process and one window, and the frontend uses the relative `VITE_API_BASE=""`.

## Update
`Update Onbeat.bat` asks the GitHub Releases API for the latest tag. If it's newer than `app/VERSION`, it downloads the zip, swaps `app/` and re-runs `uv pip sync`. `storage/` (projects, fonts, model cache) is never touched.

## Why not a git clone
Non-coders don't have git, and pulling `main` gives them unreleased code. Releases are versioned, have a checksum and are one zip.

## Why not PyInstaller or Electron yet
torch plus CUDA in a frozen bundle is several GB, slow to build and fragile. uv gets the same "it just works" result with a small download. Revisit a proper installer (Inno Setup) once things are stable.

## Mac and Linux
`start.sh` with the same steps. CPU or MPS torch only.
