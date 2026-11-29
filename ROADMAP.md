# ROADMAP: Onbeat

Status board. Every item links to the doc that holds its details. Newest decisions are in [docs/decisions.md](docs/decisions.md).

**Now:** online fonts, then preview matching export ([docs/lyrics-style.md](docs/lyrics-style.md)). The audit is done apart from three items listed in [docs/audit-2026-11-30.md](docs/audit-2026-11-30.md).

## Phase 0: Foundations (in progress)
- [x] README, CLAUDE.md, roadmap and docs (2026-11-30)
- [x] `git init` and first commit (2026-11-30)
- [x] P0 fixes: [audit](docs/audit-2026-11-30.md#p0-broken-now)
- [x] P1 fixes (lyric generator moved to Phase 1): [audit](docs/audit-2026-11-30.md#p1-slows-you-down-or-hurts-users)

## Phase 1: Lyrics that look good
- [x] Lyric style engine and 5 presets (2026-11-30): [docs/lyrics-style.md](docs/lyrics-style.md). Next: Ian's visual walk on real footage, then tuning
- [ ] Online fonts (Google Fonts via Fontsource, cached locally): [docs/lyrics-style.md#online-fonts](docs/lyrics-style.md#online-fonts)
- [ ] Preview matches export (same font files in browser and libass)

## Phase 1.5: UI and UX pass
- [ ] Elevate the existing wizard with the `frontend-design` skill: keep the flow, steps and components, and polish hierarchy, spacing, motion, empty, loading and error states, small widths and copy for non-coders: [docs/ui-pass.md](docs/ui-pass.md)

## Phase 2: One-click for non-coders
- [x] Single process: FastAPI serves `frontend/dist` on :8000 (browser auto-open still to do): [docs/install.md](docs/install.md)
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
