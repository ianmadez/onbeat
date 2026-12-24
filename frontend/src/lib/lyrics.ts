/**
 * Lyric helpers for the Lyrics step. Pure functions, no React:
 * `scripts/lyrics-check.mjs` tests them in Node.
 */

export interface TimedWord {
  text: string
  start: number
  end: number
}

export type Span = [start: number, end: number]

const round2 = (n: number) => Math.round(n * 100) / 100

/** Sung stretches inside `[start, end]` where no words were written out. */
export function findGaps(voiced: Span[], words: TimedWord[], start: number, end: number, shortest = 1.6): Span[] {
  const gaps: Span[] = []
  for (const [a, b] of voiced) {
    let at = Math.max(a, start)
    const stop = Math.min(b, end)
    for (const w of words) {
      if (w.end + 0.3 <= at || w.start - 0.3 >= stop) continue
      if (w.start - 0.3 > at) gaps.push([at, w.start - 0.05])
      at = Math.max(at, w.end + 0.05)
    }
    if (stop > at) gaps.push([at, stop])
  }
  gaps.sort((x, y) => x[0] - y[0])
  // One missed verse with breaths in it is one gap, not five.
  const merged: Span[] = []
  for (const gap of gaps) {
    const last = merged[merged.length - 1]
    const between = last && words.some((w) => w.start < gap[0] && w.end > last[1])
    if (last && !between && gap[0] - last[1] < 2) last[1] = Math.max(last[1], gap[1])
    else merged.push([gap[0], gap[1]])
  }
  return merged.filter(([a, b]) => b - a >= shortest).map(([a, b]) => [round2(a), round2(b)])
}

/** Words as lines of text, broken where the singer pauses. */
export function toLines(words: TimedWord[], pause = 0.45, longest = 9): string {
  const lines: string[][] = []
  words.forEach((w, i) => {
    const prev = words[i - 1]
    const current = lines[lines.length - 1]
    if (!current || !prev || w.start - prev.end > pause || current.length >= longest) lines.push([w.text])
    else current.push(w.text)
  })
  return lines.map((l) => l.join(' ')).join('\n')
}

/** Typed lyrics as lines of words, without blank lines and [Chorus] headings. */
export function lyricLines(text: string): string[][] {
  return text
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter((l) => l && !/^\[.*\]$/.test(l))
    .map((l) => l.split(/\s+/))
}

/**
 * Put the edited part back into the whole song. Words outside the part are
 * kept, so moving the part later brings them back.
 */
export function mergePart<W extends TimedWord>(all: W[], part: W[], start: number, end: number): W[] {
  const before = all.filter((w) => w.end <= start)
  const after = all.filter((w) => w.start >= end && w.end > start)
  return [...before, ...part, ...after]
}

/** Join overlapping or touching stretches. */
export function joinSpans(spans: Span[]): Span[] {
  const out: Span[] = []
  for (const [a, b] of [...spans].sort((x, y) => x[0] - y[0])) {
    const last = out[out.length - 1]
    if (last && a <= last[1] + 0.1) last[1] = Math.max(last[1], b)
    else out.push([a, b])
  }
  return out
}

/** Is all of `[start, end]` inside one of the stretches? */
export function covers(spans: Span[], start: number, end: number): boolean {
  return joinSpans(spans).some(([a, b]) => a <= start + 0.1 && b >= end - 0.1)
}

/**
 * Add newly written out words. Where the artist already has lyrics (`done`),
 * theirs win: a fixed word never goes back to the misheard one.
 */
export function addHeard<W extends TimedWord>(mine: W[], done: Span[], heard: W[]): W[] {
  const isNew = (w: W) => {
    const middle = (w.start + w.end) / 2
    return !done.some(([a, b]) => middle >= a && middle < b)
  }
  return [...mine, ...heard.filter(isNew)].sort((a, b) => a.start - b.start)
}

/** Spread a line's words over a time span, longer words getting more of it. */
export function spread(words: string[], start: number, end: number): TimedWord[] {
  const weight = (w: string) => Math.max(1, w.replace(/[^\p{L}\p{N}]/gu, '').length) + 1.5
  const total = words.reduce((sum, w) => sum + weight(w), 0)
  let at = start
  return words.map((text) => {
    const from = at
    at += ((end - start) * weight(text)) / total
    return { text, start: round2(from), end: round2(at) }
  })
}

/** Lines tapped in by ear: a line runs to the next tap, but no longer than it could be sung. */
export function fromTaps(lines: string[][], taps: number[], end: number): TimedWord[] {
  return taps.slice(0, lines.length).flatMap((tap, i) => {
    const line = lines[i]!
    const until = Math.min(taps[i + 1] ?? end, end, tap + 0.6 + line.length * 0.5)
    return spread(line, tap, Math.max(tap + 0.1, until))
  })
}

/** Everything a little earlier or later. */
export function nudge<W extends TimedWord>(words: W[], by: number): W[] {
  return words.map((w) => ({ ...w, start: round2(Math.max(0, w.start + by)), end: round2(Math.max(0.05, w.end + by)) }))
}

/** A new empty word after word `i`, using the pause there or half of the word. */
export function insertAfter(words: TimedWord[], i: number): TimedWord[] {
  const word = words[i]
  if (!word) return words
  const room = (words[i + 1]?.start ?? word.end + 0.4) - word.end
  if (room >= 0.12) {
    const added = { text: '', start: word.end, end: round2(word.end + Math.min(room, 0.4)) }
    return [...words.slice(0, i + 1), added, ...words.slice(i + 1)]
  }
  const middle = round2((word.start + word.end) / 2)
  return [...words.slice(0, i), { ...word, end: middle }, { text: '', start: middle, end: word.end }, ...words.slice(i + 1)]
}

/** Where a new song's part should begin: just before the singing, or at `loudest` when that isn't known yet. */
export function firstPart(voiced: Span[], words: TimedWord[], duration: number, loudest = 0, length = 15): { start: number; duration: number } {
  const size = Math.min(length, Math.max(1, duration))
  const sung = Math.min(voiced[0]?.[0] ?? Infinity, words[0]?.start ?? Infinity)
  const start = Number.isFinite(sung) ? Math.max(0, Math.min(sung - 0.5, duration - size)) : Math.max(0, Math.min(loudest, duration - size))
  return { start: round2(start), duration: round2(size) }
}
