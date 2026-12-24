# One-click install (Windows)

An artist downloads `Onbeat.zip` (about 3 MB), unzips it and double-clicks `Onbeat.exe`. No Python, Node, git or admin rights needed. `Onbeat.exe` also works on its own: without an `app/` folder next to it, it gets the latest release and lives in `%LOCALAPPDATA%\Onbeat`.

The exe isn't signed, so Windows SmartScreen asks once ("More info", "Run anyway").

## The zip
Built by `scripts/package_release.py <version>` into `dist/`. Sources: `desktop/` (Rust) and `release/`.
```
Onbeat/
  Onbeat.exe            window, setup, updates, starts the server
  README.txt, LICENSE
  app/                  replaced by every update
    VERSION, Onbeat.exe (the copy updates use)
    requirements.core.txt    enough to open Onbeat
    requirements.ai.txt      the audio AI
    requirements.nodeps.txt  whisperx from a GitHub zip (no git needed)
    launcher.ps1, update.ps1 shims: the .bat files of 1.5 and older call them
    backend/app/        FastAPI app
    frontend/dist/      prebuilt UI, served by FastAPI on the same port
```
Created on first run, next to `app/`: `tools/` (uv, ffmpeg), `runtime/` (Python 3.13, venv, logs, WebView2 data) and `storage/` (the artist's songs, projects, renders and fonts).

## What `Onbeat.exe` does
1. One window per folder; a second start brings the first to the front.
2. Gets uv, ffmpeg, Python 3.13 and the core packages, with progress in the window. Downloads continue where they stopped, also after a restart.
3. Starts uvicorn on `127.0.0.1:8000` (or the next free port) and shows it in the window. If the server crashes it's started again. Closing the window ends the server and everything it started.
4. Installs the audio AI while Onbeat is open. PyTorch 2.6.0 is the `cu124` build when `nvidia-smi` exists, otherwise `cpu`. Progress goes to `runtime/setup.json`, which the server hands to the UI (`GET /api/setup`); lyrics wait for it.
5. Looks for a newer GitHub Release and shows an Update button. Updating swaps `app/` (the old one goes back if that fails) and the exe. `storage/`, `tools/` and `runtime/` stay.

`runtime/core.installed.txt` and `ai.installed.txt` hold the lists that were installed, so packages are only touched when they change.

Reuse: uv, ffmpeg and Python 3.13 already on the PC are used. `ONBEAT_PYTHON` or a `python-path.txt` next to the exe points to an existing python.exe, used only if it can import everything.

Overrides: `ONBEAT_TORCH=cpu|cu124`, `ONBEAT_PORT`, `ONBEAT_PYTHON`, `ONBEAT_ROOT`; for tests `ONBEAT_HIDDEN=1` and `ONBEAT_RELEASES=<url>`.

Logs: `runtime/setup.log`, `runtime/server.log`.

## Releasing
Set the version in `desktop/Cargo.toml` (then `cargo check` in `desktop/`), and:
```
backend/venv/Scripts/python scripts/package_release.py 1.6.1
gh release create v1.6.1 dist/Onbeat.zip dist/Onbeat.exe --title "Onbeat 1.6.1" --notes "..."
```
The landing page's download button always points at `releases/latest/download/Onbeat.zip`.

## Why not PyInstaller or Electron
torch plus CUDA in a frozen bundle is several GB and fragile. uv gives the same "it just works" with a tiny download, and WebView2 is already part of Windows.

## Mac and Linux
Not packaged yet (roadmap). Run from source (see README).
