/**
 * What a saved project holds, and reading one back safely. Pure functions, no
 * React: `scripts/lyrics-check.mjs` tests them in Node.
 */

export type Format = '9:16' | '1:1' | '16:9'
export type Moments = Record<string, [number, number][]>

/** Choices that belong to the video rather than to one cut style. */
export interface Extras {
  format: Format
  /** [text, highlight, outline]; '' keeps the look's own colour. */
  palette: [string, string, string]
  /** Favourite stretches per clip, seconds. */
  moments: Moments
  /** Goes up with every "Shuffle the shots". */
  shuffle: number
}

export const NO_EXTRAS: Extras = { format: '9:16', palette: ['', '', ''], moments: {}, shuffle: 0 }

export interface SavedWord {
  text: string
  start: number
  end: number
  font?: string | null
  big?: boolean
}

export interface ProjectData {
  version: 1
  audioId: string
  analysis: { bpm: number | null; duration: number | null; highlight: number | null; beats: { time: number; strength: number }[] }
  snippet: { start: number; duration: number }
  words: SavedWord[]
  beats: number[]
  settled: [number, number][]
  voiced: [number, number][]
  selected: string[]
  template: string
  params: Record<string, unknown>
  extras: Extras
  language: string | null
  hearing: 'standard' | 'best'
  step: number
}

const isObject = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)
const num = (v: unknown, fallback: number) => (typeof v === 'number' && Number.isFinite(v) ? v : fallback)
const list = (v: unknown): unknown[] => (Array.isArray(v) ? v : [])
const spans = (v: unknown): [number, number][] =>
  list(v).flatMap((s) => (Array.isArray(s) && typeof s[0] === 'number' && typeof s[1] === 'number' && s[1] > s[0] ? [[s[0], s[1]] as [number, number]] : []))

/** Fill in whatever an older or damaged file is missing; `null` if there's nothing to open. */
export function readProject(raw: unknown): ProjectData | null {
  if (!isObject(raw) || typeof raw.audioId !== 'string' || !raw.audioId) return null
  const analysis = isObject(raw.analysis) ? raw.analysis : {}
  const snippet = isObject(raw.snippet) ? raw.snippet : {}
  const extras = isObject(raw.extras) ? raw.extras : {}
  const palette = list(extras.palette).map((c) => (typeof c === 'string' && /^#[0-9a-f]{6}$/i.test(c) ? c : ''))
  const duration = typeof analysis.duration === 'number' ? analysis.duration : null
  return {
    version: 1,
    audioId: raw.audioId,
    analysis: {
      bpm: typeof analysis.bpm === 'number' ? analysis.bpm : null,
      duration,
      highlight: typeof analysis.highlight === 'number' ? analysis.highlight : null,
      beats: list(analysis.beats).flatMap((b) => (isObject(b) && typeof b.time === 'number' ? [{ time: b.time, strength: num(b.strength, 0) }] : [])),
    },
    snippet: { start: Math.max(0, num(snippet.start, 0)), duration: Math.max(1, num(snippet.duration, 15)) },
    words: list(raw.words).flatMap((w) =>
      isObject(w) && typeof w.text === 'string' && typeof w.start === 'number' && typeof w.end === 'number'
        ? [{ text: w.text, start: w.start, end: w.end, ...(typeof w.font === 'string' ? { font: w.font } : {}), ...(w.big === true ? { big: true } : {}) }]
        : [],
    ),
    beats: list(raw.beats).filter((b): b is number => typeof b === 'number'),
    settled: spans(raw.settled),
    voiced: spans(raw.voiced),
    selected: list(raw.selected).filter((s): s is string => typeof s === 'string'),
    template: typeof raw.template === 'string' ? raw.template : '',
    params: isObject(raw.params) ? raw.params : {},
    extras: {
      format: extras.format === '1:1' || extras.format === '16:9' ? extras.format : '9:16',
      palette: [palette[0] ?? '', palette[1] ?? '', palette[2] ?? ''],
      moments: isObject(extras.moments) ? Object.fromEntries(Object.entries(extras.moments).map(([k, v]) => [k, spans(v)])) : {},
      shuffle: num(extras.shuffle, 0),
    },
    language: typeof raw.language === 'string' ? raw.language : null,
    hearing: raw.hearing === 'best' ? 'best' : 'standard',
    step: Math.min(5, Math.max(1, Math.round(num(raw.step, 1)))),
  }
}

/** Mark the moment around `at`; marks that touch become one. */
export function addMoment(marks: [number, number][], at: number, duration: number): [number, number][] {
  const span: [number, number] = [Math.max(0, at - 1.5), Math.min(duration || at + 2.5, at + 2.5)]
  const out: [number, number][] = []
  for (const [a, b] of [...marks, span].sort((x, y) => x[0] - y[0])) {
    const last = out[out.length - 1]
    if (last && a <= last[1]) last[1] = Math.max(last[1], b)
    else out.push([a, b])
  }
  return out.map(([a, b]) => [Math.round(a * 10) / 10, Math.round(b * 10) / 10])
}
