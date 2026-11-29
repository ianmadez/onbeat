# ROADMAP: Onbeat

Status board. Every item links to the doc that holds its details. Newest decisions are in [docs/decisions.md](docs/decisions.md).

**Now:** fix the self-inflicted bugs in [docs/audit-2026-11-30.md](docs/audit-2026-11-30.md) (P0 first), then the lyric style work.

## Phase 0: Foundations (in progress)
- [x] README, CLAUDE.md, roadmap and docs (2026-11-30)
- [ ] `git init` and first commit. *Nothing is under version control yet.*
- [ ] P0 fixes: [audit](docs/audit-2026-11-30.md#p0-broken-now)
- [ ] P1 fixes: [audit](docs/audit-2026-11-30.md#p1-slows-you-down-or-hurts-users)

## Phase 1: Lyrics that look good
- [ ] Lyric style engine and presets: [docs/lyrics-style.md](docs/lyrics-style.md)
- [ ] Online fonts (Google Fonts via Fontsource, cached locally): [docs/lyrics-style.md#online-fonts](docs/lyrics-style.md#online-fonts)
- [ ] Preview matches export (same font files in browser and libass)

## Phase 2: One-click for non-coders
- [ ] Single process: FastAPI serves the built frontend and opens the browser: [docs/install.md](docs/install.md)
- [ ] `Start Onbeat.bat` / `Update Onbeat.bat` using `uv`: [docs/install.md](docs/install.md)
- [ ] Bundled ffmpeg, pinned deps, GPU auto-detect

## Phase 3: Public launch
- [ ] Landing and download page, GitHub Releases, donations: [docs/hosting.md](docs/hosting.md)
- [ ] License chosen (MIT likely)
- [ ] First tagged release `v0.1.0`

## Later
- Multi-scene exports (render currently uses `scenes[0]` only)
- 16:9 and 1:1 output presets
- Mac installer
