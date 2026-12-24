/**
 * Onbeat timeline data contract — TypeScript mirror.
 *
 * Mirrors `backend/app/models/timeline.py` (Pydantic v2). The single source
 * of truth is `docs/schema/timeline.schema.json`; `docs/schema/timeline.sample.json`
 * is the round-trip fixture this mirror is checked against
 * (see `scripts/roundtrip-check.mjs`).
 *
 * Field mapping (Python -> TS): snake_case -> camelCase
 * (e.g. `source_in` -> `sourceIn`, `volume_db` -> `volumeDb`).
 */

// ── Time ──────────────────────────────────────────────────────────────────

/** Seconds-float time; `"30f"` / `"MM:SS"` accepted on ingest. */
export type Time = number

export const TIME_FPS = 30

/** Mirror of the backend `parse_time` (Diffusion `parseTime`). */
export function parseTime(value: Time | string | null | undefined): number | null {
  if (typeof value === 'number') return Number.isFinite(value) ? value : null
  if (typeof value !== 'string') return null
  const s = value.trim()
  if (!s) return null
  if (/^-?\d+(?:\.\d+)?f$/i.test(s)) return parseFloat(s.slice(0, -1)) / TIME_FPS
  if (s.includes(':')) {
    const negative = s.startsWith('-')
    const parts = s.replace(/^-/, '').split(':').map(Number)
    if (parts.some((n) => !Number.isFinite(n))) return null
    let seconds: number
    if (parts.length === 2) seconds = parts[0]! * 60 + parts[1]!
    else if (parts.length === 3) seconds = parts[0]! * 3600 + parts[1]! * 60 + parts[2]!
    else return null
    return negative ? -seconds : seconds
  }
  const n = Number(s)
  return Number.isFinite(n) ? n : null
}

// ── Transform / style primitives ──────────────────────────────────────────

export interface Transform {
  x: number
  y: number
  offsetX: number
  offsetY: number
  width: number | null
  height: number | null
  rotation: number
  scale: number
  scaleX: number | null
  scaleY: number | null
  opacity: number
  anchorX: number
  anchorY: number
}

export interface ShadowStyle {
  color: string
  blur: number
  offsetX: number
  offsetY: number
  opacity: number
}

export type VerticalAlign = 'auto' | 'top' | 'center' | 'bottom'
export type TextAlign = 'left' | 'center' | 'right'
export type KaraokeMode = 'word' | 'line' | 'none'

export interface LyricStyle {
  fontFamily: string
  fontSize: number
  fontWeight: number | string
  fontStyle: 'normal' | 'italic' | 'oblique'
  color: string
  highlightColor: string
  outlineColor: string
  outline: number
  shadow: ShadowStyle | null
  textAlign: TextAlign
  verticalAlign: VerticalAlign
  marginV: number
  karaoke: KaraokeMode
  textCase: 'original' | 'upper' | 'lower'
  letterSpacing: number
  leading: number
  preset: LyricPreset | null
  /** Most words on screen at once; null leaves it to the preset. */
  maxWords: number | null
  /** [text, highlight, outline]; empty entries keep the look's own colour. */
  palette: string[] | null
}

export type LyricPreset =
  | 'accent-build'
  | 'hero-word'
  | 'echo-stack'
  | 'confetti-type'
  | 'grain-stamp'

// ── Clips / tracks ────────────────────────────────────────────────────────

export type TransitionType =
  | 'dissolve'
  | 'slideFromRight'
  | 'slideFromLeft'
  | 'fadeToBlack'
  | 'fadeToWhite'
  | 'whipLeft'
  | 'whipRight'
  | 'whipUp'
  | 'turnLeft'
  | 'turnRight'
  | 'zoomThrough'
  | 'flash'
  | 'glitch'

/** How the footage moves on each beat. */
export type BeatEffect = 'punch' | 'tilt' | 'shake' | 'none'

export type ObjectFit = 'cover' | 'contain' | 'fill'

export interface TransitionEffect {
  type: TransitionType
  duration: number
}

export interface Clip {
  id: string
  src: string
  name: string | null
  start: Time
  end: Time | null
  sourceIn: Time
  sourceOut: Time | null
  playbackRate: number
  objectFit: ObjectFit
  volumeDb: number
  muted: boolean
  transition: TransitionEffect | null
  transform: Transform
}

export interface ClipTrack {
  id: string
  name: string | null
  clips: Clip[]
}

export interface LyricWord {
  text: string
  start: number
  end: number
  /** Draws just this word in another font. */
  fontFamily: string | null
  /** The artist wants this word big. */
  big: boolean
}

export interface LyricLine {
  id: string
  text: string
  start: number
  end: number
  words: LyricWord[]
}

export interface LyricTrack {
  id: string
  name: string | null
  style: LyricStyle
  lines: LyricLine[]
}

export interface AudioTrack {
  id: string
  src: string
  volumeDb: number
  muted: boolean
  start: Time
  end: Time | null
  sourceIn: Time
}

// ── Scene / Timeline ──────────────────────────────────────────────────────

export interface Scene {
  id: string
  name: string | null
  width: number | null
  height: number | null
  background: string
  workarea: [number, number] | null
  videoTracks: ClipTrack[]
  lyricTracks: LyricTrack[]
}

export interface Timeline {
  version: 1
  fps: number
  width: number
  height: number
  background: string
  audio: AudioTrack | null
  scenes: Scene[]
  /** Detected song beats, timeline seconds. Drives punch-ins and lyric kicks. */
  beats?: number[]
  beatEffect?: BeatEffect
}

// ── Validation ────────────────────────────────────────────────────────────

export type ValidationCode =
  | 'black-frames'
  | 'no-visuals'
  | 'never-visible'
  | 'zero-duration'
  | 'transparent'
  | 'source-error'
  | 'cut-off-beat'
  | 'transition-too-long'
  | 'clip-out-of-source'

export interface ValidationIssue {
  code: ValidationCode
  severity: 'error' | 'warning'
  message: string
  node: string | null
  ranges: [number, number][] | null
}

export interface ValidationResult {
  stats: {
    nodes: number
    byKind: Record<string, number>
    depth: number
    duration: number
  }
  issues: ValidationIssue[]
  ok: boolean
}

// ── Library / jobs (API surface) ──────────────────────────────────────────

export interface AssetRef {
  id: string
  filename: string
  path: string
  mime: string
  size: number
  kind: 'audio' | 'footage'
  createdAt: string
}

export interface BeatOut {
  index: number
  time: number
  bpm: number
  isDownbeat: boolean
  /** How hard it hits, 0..1. */
  strength: number
}

export interface WordOut {
  text: string
  start: number
  end: number
  /** This word's own font, set in the Lyrics step. */
  font?: string | null
  /** Made big in the Lyrics step. */
  big?: boolean
}

export interface AnalysisResult {
  id: string
  status: 'queued' | 'running' | 'done' | 'error'
  error: string | null
  /** `setup`: the audio AI is still being installed; `model`: downloading the listening model. Both first time only. */
  stage: 'beats' | 'setup' | 'vocals' | 'model' | 'lyrics'
  progress: number
  /** The song is usable, but something (usually lyrics) didn't work. */
  warning: string | null
  /** Where the loudest part starts, seconds. */
  highlight: number | null
  /** Stretches whose lyrics are written out; `words` and `voiced` cover these. */
  heard: [number, number][]
  /** Stretches of the song with singing in them, seconds. */
  voiced: [number, number][]
  beats: BeatOut[]
  words: WordOut[]
  bpm: number | null
  duration: number | null
}

export interface TemplateParam {
  name: string
  type: string
  default: unknown
  label: string
  help: string
}

export interface TemplateInfo {
  name: string
  description: string
  params: TemplateParam[]
}

export type RenderStatus = 'queued' | 'running' | 'done' | 'error'

export interface RenderJob {
  id: string
  projectId: string
  status: RenderStatus
  progress: number
  error: string | null
  outputPath: string | null
  createdAt: string
  updatedAt: string
}

/** An exported video, for the Finished videos tab. */
export interface FinishedVideo {
  id: string
  title: string
  createdAt: string
  duration: number
  size: number
  width: number
  height: number
  lyrics: string
}

// ── Type guards (runtime round-trip against the schema fixture) ───────────

export function isTimeline(value: unknown): value is Timeline {
  if (typeof value !== 'object' || value === null) return false
  const t = value as Record<string, unknown>
  return (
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

export function isScene(value: unknown): value is Scene {
  if (typeof value !== 'object' || value === null) return false
  const s = value as Record<string, unknown>
  return (
    typeof s.id === 'string' &&
    (s.width === null || typeof s.width === 'number') &&
    (s.height === null || typeof s.height === 'number') &&
    Array.isArray(s.videoTracks) &&
    Array.isArray(s.lyricTracks)
  )
}

export function isClip(value: unknown): value is Clip {
  if (typeof value !== 'object' || value === null) return false
  const c = value as Record<string, unknown>
  return (
    typeof c.id === 'string' &&
    typeof c.src === 'string' &&
    typeof c.start === 'number' &&
    (c.end === null || typeof c.end === 'number') &&
    typeof c.sourceIn === 'number'
  )
}
