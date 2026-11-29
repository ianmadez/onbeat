/**
 * Round-trip check for the TypeScript timeline mirror (Option A: hand-mirrored
 * TS + round-trip test).
 *
 * Loads `docs/schema/timeline.sample.json` (exported by
 * `backend/scripts/export_schema.py`) and verifies it satisfies the same
 * structural guards as the `isTimeline` / `isScene` type guards in
 * `src/types/timeline.ts`.
 *
 * Run from the frontend directory:
 *
 *     node scripts/roundtrip-check.mjs
 */

import { readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..')
const sample = JSON.parse(
  readFileSync(resolve(repoRoot, 'docs/schema/timeline.sample.json'), 'utf8'),
)

// Mirror of `isScene` in src/types/timeline.ts.
function isScene(s) {
  return (
    !!s &&
    typeof s === 'object' &&
    typeof s.id === 'string' &&
    (s.width === null || typeof s.width === 'number') &&
    (s.height === null || typeof s.height === 'number') &&
    Array.isArray(s.videoTracks) &&
    Array.isArray(s.lyricTracks)
  )
}

// Mirror of `isTimeline` in src/types/timeline.ts.
function isTimeline(t) {
  return (
    !!t &&
    typeof t === 'object' &&
    t.version === 1 &&
    typeof t.fps === 'number' &&
    typeof t.width === 'number' &&
    typeof t.height === 'number' &&
    typeof t.background === 'string' &&
    (t.audio === null || typeof t.audio === 'object') &&
    Array.isArray(t.scenes) &&
    t.scenes.every(isScene)
  )
}

if (!isTimeline(sample)) {
  console.error('✗ timeline.sample.json does not match the TypeScript Timeline shape')
  process.exit(1)
}

const clips = sample.scenes[0].videoTracks[0].clips.length
const words = sample.scenes[0].lyricTracks[0].lines[0].words.length
console.log(`✓ timeline.sample.json round-trips the TS mirror (${clips} clips, ${words} karaoke words)`)
