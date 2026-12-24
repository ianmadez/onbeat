// Checks src/lib/lyrics.ts in plain Node: `node --experimental-strip-types scripts/lyrics-check.mjs`
import assert from 'node:assert/strict'

import { addHeard, covers, joinSpans, findGaps, firstPart, fromTaps, insertAfter, lyricLines, mergePart, nudge, spread, toLines } from '../src/lib/lyrics.ts'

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
// nothing heard yet: the loudest part, kept inside the song
assert.deepEqual(firstPart([], [], 200, 62.5), { start: 62.5, duration: 15 })
assert.deepEqual(firstPart([], [], 60, 55), { start: 45, duration: 15 })

// a part is only covered when all of it was heard
assert.ok(covers([[10, 20], [20, 40]], 12, 38))
assert.ok(!covers([[10, 20], [25, 40]], 12, 38))
assert.ok(!covers([], 0, 5))
assert.deepEqual(joinSpans([[20, 30], [0, 5], [4, 8]]), [[0, 8], [20, 30]])

// moving the part adds the new words and never undoes a correction
const fixed = [w('FIXED', 11, 12)]
const merged = addHeard(fixed, [[10, 20]], [w('fist', 11.2, 12), w('gone', 15, 16), w('new', 21, 22), w('early', 8, 9)])
assert.deepEqual(merged.map((x) => x.text), ['early', 'FIXED', 'new'])
// saved projects: what goes in comes out, and broken files don't crash the app
const { addMoment, readProject } = await import('../src/lib/project.ts')
const project = {
  version: 1, audioId: 'abc', analysis: { bpm: 90, duration: 60, highlight: 4, beats: [{ time: 1, strength: 0.5 }] },
  snippet: { start: 4, duration: 15 }, words: [{ text: 'hi', start: 5, end: 6, font: 'Anton', big: true }, w('you', 6, 7)],
  beats: [1, 2], settled: [[3, 20]], voiced: [[4, 9]], selected: ['c1'], template: 'beat_cut', params: { cuts: 'auto' },
  extras: { format: '16:9', palette: ['#FFFFFF', '', '#000000'], moments: { c1: [[1, 5]] }, shuffle: 2 }, language: 'es', hearing: 'best', step: 4,
}
assert.deepEqual(readProject(JSON.parse(JSON.stringify(project))), project)
for (const bad of [null, 3, [], {}, { audioId: '' }]) assert.equal(readProject(bad), null)
const thin = readProject({ audioId: 'x', step: 99, words: [{ text: 'a' }, null], extras: { palette: ['red'], format: '4:3', moments: { a: 'x' } } })
assert.equal(thin.step, 5)
assert.deepEqual([thin.words, thin.extras.palette, thin.extras.format, thin.extras.moments], [[], ['', '', ''], '9:16', { a: [] }])
assert.deepEqual(addMoment([], 0.5, 60), [[0, 3]])
assert.deepEqual(addMoment([[10, 14]], 14, 60), [[10, 16.5]])
assert.deepEqual(addMoment([[10, 14]], 59, 60), [[10, 14], [57.5, 60]])
console.log('lyrics-check: ok')
