# One-click install (Windows)

An artist downloads `Onbeat.zip` (about 300 KB), unzips it and double-clicks `Start Onbeat.bat`. No Python, Node, git or admin rights needed.

## The zip
Built by `scripts/package_release.py <version>` into `dist/Onbeat.zip`. The sources live in `release/`.
```
Onbeat/
  Start Onbeat.bat      runs app\launcher.ps1
  Update Onbeat.bat     runs a temp copy of app\update.ps1
  README.txt, LICENSE
  app/                  replaced by every update
    VERSION, launcher.ps1, update.ps1
    requirements.release.txt   requirements.lock minus torch and dev tools; whisperx from a GitHub zip (no git needed)
    backend/app/        FastAPI app
    frontend/dist/      prebuilt UI, served by FastAPI on the same port
```
Created on first run, next to `app/`: `tools/` (uv, ffmpeg), `runtime/` (Python 3.13, venv, uv cache) and `storage/` (the artist's songs, renders and fonts).

## What `launcher.ps1` does
1. If Onbeat already answers on `:8000`, it just opens the browser.
2. On first run it downloads `uv` (GitHub release zip) and ffmpeg (gyan.dev essentials build) into `tools/`.
3. It installs Python 3.13 and the packages into `runtime/`. PyTorch 2.6.0 comes from `download.pytorch.org/whl/cu124` when `nvidia-smi` exists, otherwise from `/cpu`. A stamp file (requirements hash + flavour) skips this on later runs and reruns it when an update changes the requirements. `UV_LINK_MODE=copy` is set because OneDrive folders can't hardlink.
4. It sets `ONBEAT_STORAGE`, `ONBEAT_FFMPEG` and `ONBEAT_FFPROBE`, starts uvicorn on `127.0.0.1:8000`, waits for `/api/health` and opens the browser.

Reuse: uv, ffmpeg and Python 3.13 already on the PC are used as-is, and uv's shared cache is reused. To skip package setup entirely, point `ONBEAT_PYTHON` (or a `python-path.txt` next to `Start Onbeat.bat`) at an existing python.exe. It's used only if it can import torch, whisperx, demucs and the server; otherwise normal setup runs.

Overrides: `ONBEAT_TORCH=cpu|cu124`, `ONBEAT_PORT`, `ONBEAT_NO_BROWSER=1`, `ONBEAT_PYTHON`.

## Update
`Update Onbeat.bat` checks the latest GitHub Release. If it's newer than `app/VERSION`, it downloads `Onbeat.zip` and swaps `app/` (rolling back if the move fails), then refreshes the `.bat` files. `storage/`, `tools/` and `runtime/` are never touched.

## Releasing
```
backend/venv/Scripts/python scripts/package_release.py 0.1.1
gh release create v0.1.1 dist/Onbeat.zip --title "Onbeat 0.1.1" --notes "..."
```
The landing page's download button always points at `releases/latest/download/Onbeat.zip`.

## Why not PyInstaller or Electron
torch plus CUDA in a frozen bundle is several GB and fragile. uv gives the same "it just works" with a tiny download.

## Mac and Linux
Not packaged yet (roadmap). Run from source (see README).
