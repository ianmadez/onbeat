# ROADMAP: Onbeat

Status board. Every item links to the doc that holds its details. Newest decisions are in [docs/decisions.md](docs/decisions.md).

**Now:** Ian's visual walk of the new UI (`start.bat`), then the landing page ([docs/hosting.md](docs/hosting.md)).

## Phase 0: Foundations (done)
- [x] README, CLAUDE.md, roadmap and docs (2026-11-30)
- [x] `git init` and first commit (2026-11-30)
- [x] P0 and P1 fixes: [audit](docs/audit-2026-11-30.md)

## Phase 1: Lyrics that look good
- [x] Lyric style engine and 5 presets (2026-11-30): [docs/lyrics-style.md](docs/lyrics-style.md)
- [x] Beat sync: footage punch on beats and cuts, lyric kicks (2026-11-30)
- [x] Online fonts: Google Fonts search and add, .ttf/.otf upload, cached in `storage/fonts` (2026-11-30)
- [x] Preview uses the same font files as the export (browser `FontFace` from `/api/fonts`)
- [ ] Tune presets on real footage after Ian's visual walk
- [ ] Cuts on the song's strongest hits (onset strength), not just evenly spaced beats

## Phase 1.5: UI and UX pass
- [x] First pass (2026-11-30): ink and grain stage, Outfit type, blue-gradient actions, tracklist steps, always-on 9:16 lyric monitor, style and font pickers: [docs/ui-pass.md](docs/ui-pass.md)
- [ ] Ian's visual walk, then a polish round on the other steps (Song, Footage, Lyrics, Export)

## Phase 2: One-click for non-coders
- [x] Single process: FastAPI serves `frontend/dist` on :8000: [docs/install.md](docs/install.md)
- [x] `start.bat` dev launcher (backend + frontend + browser)
- [ ] `Start Onbeat.bat` / `Update Onbeat.bat` for end users using `uv`: [docs/install.md](docs/install.md)
- [ ] Bundled ffmpeg, GPU auto-detect

## Phase 3: Public launch
- [ ] Landing and download page: a static `site/` in the same design language, deployed free (Cloudflare Pages or Vercel Hobby). Its download button points at the latest GitHub Release: [docs/hosting.md](docs/hosting.md)
- [ ] License chosen (MIT likely)
- [ ] Public GitHub repo and first tagged release `v0.1.0` (the download button needs this)

## Later
- Multi-scene exports (render currently uses `scenes[0]` only)
- 16:9 and 1:1 output presets
- Mac installer
