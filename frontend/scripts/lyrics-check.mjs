// Checks src/lib/lyrics.ts in plain Node: `node --experimental-strip-types scripts/lyrics-check.mjs`
import assert from 'node:assert/strict'

import { findGaps, firstPart, fromTaps, insertAfter, lyricLines, mergePart, nudge, spread, toLines } from '../src/lib/lyrics.ts'

const w = (text, start, end) => ({ text, start, end })

// a missed verse shows up as one gap, breaths included
assert.deepEqual(findGaps([[5, 12], [13, 20], [20.5, 40]], [w('hey', 30, 30.5), w('you', 30.6, 40)], 0, 40), [[5, 29.95]])
// normal pauses between words aren't gaps, silence isn't either
assert.deepEqual(findGaps([[0, 4]], [w('a', 0.2, 1), w('b', 1.9, 3.5)], 0, 60), [])
// only the chosen part counts
assert.deepEqual(findGaps([[0, 30]], [], 10, 20), [[10, 20]])
assert.deepEqual(findGaps([], [], 0, 20), [])

// lines break at pauses, and survive the round trip
const words = [w('one', 0, 0.3), w('two', 0.3, 0.6), w('three', 2, 2.4)]
assert.equal(toLines(words), 'one two\nthree')
assert.deepEqual(lyricLines('[Verse 1]\r\none two\n\n  three '), [['one', 'two'], ['three']])

// editing the part never loses the rest of the song
const all = [w('before', 1, 2), w('in', 11, 12), w('after', 30, 31)]
assert.deepEqual(mergePart(all, [w('IN', 11, 12)], 10, 25).map((x) => x.text), ['before', 'IN', 'after'])
assert.deepEqual(mergePart(all, [], 10, 25).map((x) => x.text), ['before', 'after'])

// taps: ordered, inside their line, no overlaps
const tapped = fromTaps([['hello', 'there'], ['general']], [1, 3], 20)
assert.deepEqual(tapped.map((x) => x.text), ['hello', 'there', 'general'])
assert.equal(tapped[0].start, 1)
assert.ok(tapped[1].end <= 3 && tapped[2].start === 3 && tapped[2].end < 5)
assert.equal(fromTaps([['a'], ['b']], [1], 9).length, 1)
assert.equal(spread(['a', 'elephant'], 0, 2)[1].end, 2)

assert.deepEqual(nudge([w('a', 0.05, 0.3)], -0.1)[0], w('a', 0, 0.2))
for (const list of [[w('a', 0, 1), w('b', 1, 2)], [w('a', 0, 1), w('b', 1.5, 2)], [w('a', 0, 1)]]) {
  const got = insertAfter(list, 0)
  assert.equal(got.length, list.length + 1)
  assert.equal(got[1].text, '')
  got.forEach((x, i) => assert.ok(x.end > x.start && (i === 0 || x.start >= got[i - 1].end)))
}

// the first part starts where the singing does
assert.deepEqual(firstPart([[12.2, 40]], [], 200), { start: 11.7, duration: 15 })
assert.deepEqual(firstPart([], [], 8), { start: 0, duration: 8 })
assert.deepEqual(firstPart([[195, 199]], [], 200), { start: 185, duration: 15 })
console.log('lyrics-check: ok')
