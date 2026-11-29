/**
 * Two-part pop for long compound words ("mother" + "fuckers").
 * Mirrors backend `split_compound` in services/compiler/lyric_presets.py;
 * keep the two in sync.
 */

const COMPOUND_PREFIXES = [
  'mother', 'every', 'any', 'some', 'under', 'over', 'never', 'nother',
  'after', 'other', 'water', 'counter', 'super', 'inter', 'hyper',
]

const VOWELS = /[aeiouy]+/gi

export function syllables(word: string): number {
  const w = word.toLowerCase().replace(/[^a-z]/g, '')
  let n = (w.match(VOWELS) ?? []).length
  if (w.endsWith('e') && !w.endsWith('le') && !w.endsWith('ee') && n > 1) n -= 1
  return Math.max(1, n)
}

/** Split a 4+ syllable word into two halves, or null. */
export function splitCompound(word: string): [string, string] | null {
  const letters = word.replace(/[^A-Za-z]/g, '')
  if (letters.length < 8 || syllables(word) < 4) return null
  const low = word.toLowerCase()
  for (const pre of COMPOUND_PREFIXES) {
    if (low.startsWith(pre) && low.slice(pre.length).replace(/[^a-z]/g, '').length >= 3) {
      return [word.slice(0, pre.length), word.slice(pre.length)]
    }
  }
  const groups = [...word.matchAll(VOWELS)]
  const half = Math.floor(groups.length / 2)
  const a = groups[half - 1]!.index! + groups[half - 1]![0].length
  const b = groups[half]!.index!
  const cut = b - a >= 2 ? a + Math.max(1, Math.floor((b - a) / 2)) : a
  if (cut <= 2 || cut >= word.length - 2) return null
  return [word.slice(0, cut), word.slice(cut)]
}

/** Share of the word's time taken by the first half (by syllables). */
export function firstHalfShare(parts: [string, string]): number {
  const a = syllables(parts[0])
  return a / (a + syllables(parts[1]))
}
