# ROADMAP: Onbeat

Status board. Every item links to the doc that holds its details. Newest decisions are in [docs/decisions.md](docs/decisions.md).

**Now:** Ian's visual walk of 1.6.2; install the Vercel GitHub App for auto-deploys.

## Phase 0: Foundations (done)
- [x] README, CLAUDE.md, roadmap and docs (2026-11-30)
- [x] `git init` and first commit (2026-11-30)
- [x] P0 and P1 fixes: [audit](docs/audit-2026-11-30.md)

## Phase 1: Lyrics that look good
- [x] Lyric style engine and 5 presets (2026-11-30): [docs/lyrics-style.md](docs/lyrics-style.md)
- [x] Beat sync: footage punch on beats and cuts, lyric kicks (2026-11-30)
- [x] Online fonts: Google Fonts search and add, .ttf/.otf upload, cached in `storage/fonts` (2026-11-30)
- [x] Preview uses the same font files as the export (browser `FontFace` from `/api/fonts`)
- [x] Transitions and beat moves on the footage; cuts inside one long video (2026-12-24)
- [x] Fonts installed on the PC, and per-word fonts (2026-12-24)
- [x] Missed verses are flagged; typed lyrics are timed automatically (2026-12-24)
- [x] Only the picked part is transcribed, in the background (2026-12-24)
- [ ] Tune presets on real footage after Ian's visual walk
- [x] Cuts on the song's hardest hits, favourite moments, shuffle; black and blurred stretches skipped (2026-12-24)
- [x] Colours and palettes, big words, real look previews (2026-12-24)
- [x] Other languages and a larger listening model (2026-12-24)
- [x] 1:1 and 16:9 exports, cover image (2026-12-24)

## Phase 1.5: UI and UX pass
- [x] First pass (2026-11-30): ink and grain stage, Outfit type, blue-gradient actions, tracklist steps, always-on 9:16 lyric monitor, style and font pickers: [docs/ui-pass.md](docs/ui-pass.md)
- [x] Second pass (2026-12-24): draggable part, analysis progress with skip, text-first lyrics, automatic preview in Export
- [x] Projects that save themselves, with a list on the Song step (2026-12-24)
- [x] Finished videos tab: watch, download, delete (2026-12-24)
- [ ] Ian's visual walk, then a polish round on the other steps (Song, Footage, Lyrics, Export)

## Phase 2: One-click for non-coders
- [x] Single process: FastAPI serves `frontend/dist` on :8000: [docs/install.md](docs/install.md)
- [x] `start.bat` dev launcher (backend + frontend + browser)
- [x] `Start Onbeat.bat` / `Update Onbeat.bat` with uv, ffmpeg download and GPU auto-detect; clean install verified (2026-11-30): [docs/install.md](docs/install.md)

## Phase 3: Public launch
- [x] Landing page live at https://getonbeat.vercel.app (2026-11-30): Reels-style demo cycling all five styles at 145 BPM: [docs/hosting.md](docs/hosting.md)
- [x] Public repo https://github.com/ianmadez/onbeat (bundled fonts swapped to redistributable OFL/Apache ones first)
- [x] MIT licence
- [x] v0.1.0 released, download button live

## Phase 4: One Onbeat.exe
Rust for the window, setup, updates and starting Python. Python keeps the audio AI and the video engine.
- [x] `Onbeat.exe` in place of the two .bat files and PowerShell scripts (2026-12-24): [docs/install.md](docs/install.md)
- [ ] Code signing, so Windows doesn't warn

## Later
- Multi-scene exports (render currently uses `scenes[0]` only)
- Mac installer
