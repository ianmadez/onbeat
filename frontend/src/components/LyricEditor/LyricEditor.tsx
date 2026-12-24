import { useState } from 'react'
import { ChevronRight, CircleAlert, Hand, Mic, Pause, Pencil, Play, Plus, RotateCcw, Trash2, X } from 'lucide-react'

import { fmtTime, usePlayer } from '../../hooks/usePlayer'
import { findGaps, insertAfter, lyricLines, nudge, toLines, type Span } from '../../lib/lyrics'
import { alignLyrics, errorText } from '../../services/api'
import type { WordOut } from '../../types/timeline'
import type { Snippet } from '../AudioTrimmer/AudioTrimmer'
import { DecimalInput } from '../Wizard/fields'
import { NavButton } from '../Wizard/StepShell'
import { TapAlong } from './TapAlong'
import { WordTools } from './WordTools'

export interface LyricEditorProps {
  /** Words in snippet time (0 = start of the chosen part). */
  words: WordOut[]
  onWords: (words: WordOut[]) => void
  beats: number[]
  onBeats: (beats: number[]) => void
  snippet: Snippet
  /** The song, so you can hear what you're correcting. */
  audioSrc?: string | null
  assetId: string | null
  /** The whole song's words, in song time. */
  allWords: WordOut[]
  /** `span` is the stretch the artist just gave the lyrics for. */
  onAllWords: (words: WordOut[], span: Span) => void
  /** Stretches of the song with singing in them, song time. */
  voiced: Span[]
  songDuration: number
  /** What went wrong while transcribing, if anything. */
  warning?: string | null
  onRetry?: () => void
  /** Language picked in the Song step (null = automatic). */
  language: string | null
}

const RATES = [0.5, 0.75, 1]

export function LyricEditor(props: LyricEditorProps) {
  const { snippet } = props
  const player = usePlayer(props.audioSrc ?? null, { start: snippet.start, end: snippet.start + snippet.duration })
  const t = player.time - snippet.start // snippet-relative playhead

  const partEnd = snippet.start + snippet.duration
  // Lyrics being typed; null while the word view is showing.
  const [draft, setDraft] = useState<string | null>(props.words.length === 0 ? '' : null)
  const [whole, setWhole] = useState(false)
  const [tapping, setTapping] = useState(false)
  const [matching, setMatching] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [picked, setPicked] = useState<number | null>(null)

  const inPart = props.allWords.filter((w) => w.end > snippet.start && w.start < partEnd)
  const gaps = findGaps(props.voiced, inPart, snippet.start, partEnd)
  const range: Span = whole ? [0, props.songDuration] : [snippet.start, partEnd]
  const typed = lyricLines(draft ?? '')
  const typedCount = typed.reduce((n, l) => n + l.length, 0)
  // nobody sings more than ~7 words a second: that's the whole song pasted in
  const tooMany = !whole && typedCount > snippet.duration * 7

  /** Replace every word between `from` and `to` (song time). */
  const replaceRange = (words: WordOut[], [from, to]: Span) =>
    props.onAllWords([...props.allWords.filter((w) => w.end <= from), ...words, ...props.allWords.filter((w) => w.start >= to)], [from, to])

  const match = async (key: string, text: string, span: Span, heard: WordOut[]): Promise<boolean> => {
    if (!props.assetId || matching) return false
    setMatching(key)
    setError(null)
    try {
      const words = await alignLyrics(props.assetId, { text, start: span[0], end: span[1], heard, language: props.language })
      if (words.length === 0) return false
      replaceRange(words, span)
      return true
    } catch (err) {
      setError(errorText(err))
      return false
    } finally {
      setMatching(null)
    }
  }

  const openText = () => {
    setDraft(toLines(inPart))
    setWhole(false)
    setError(null)
  }
  const setScope = (all: boolean) => {
    // Untouched text follows the scope; typed text is left alone.
    const now = toLines(whole ? props.allWords : inPart)
    if ((draft ?? '').trim() === now.trim()) setDraft(toLines(all ? props.allWords : inPart))
    setWhole(all)
  }

  const update = (i: number, patch: Partial<WordOut>) =>
    props.onWords(props.words.map((w, j) => (j === i ? { ...w, ...patch } : w)))
  const remove = (i: number) => {
    setPicked(null)
    props.onWords(props.words.filter((_, j) => j !== i))
  }
  const activeIndex = player.playing || player.time > 0 ? props.words.findIndex((w) => t >= w.start && t < w.end) : -1

  return (
    <div className="space-y-6">
      {props.warning && (
        <p role="status" className="flex items-start gap-2 rounded-xl bg-amber-500/10 px-4 py-3 text-sm text-amber-100 ring-1 ring-amber-400/30">
          <CircleAlert size={16} className="mt-0.5 shrink-0" aria-hidden />
          <span className="flex-1">{props.warning}</span>
          {props.onRetry && (
            <button type="button" onClick={props.onRetry} className="shrink-0 rounded-lg px-2.5 py-1 ring-1 ring-amber-400/40 hover:text-white">
              Try again
            </button>
          )}
        </p>
      )}
      {/* Player */}
      <div className="flex flex-wrap items-center gap-3 rounded-xl bg-white/[0.03] p-3 ring-1 ring-white/10">
        <NavButton onClick={() => player.toggle()} disabled={!props.audioSrc || !player.ready} aria-label={player.playing ? 'Pause' : 'Play'}>
          {player.playing ? <Pause size={16} aria-hidden /> : <Play size={16} aria-hidden />}
          {player.playing ? 'Pause' : 'Play the part'}
        </NavButton>
        <button
          type="button"
          onClick={() => player.play(snippet.start)}
          className="inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm text-zinc-300 ring-1 ring-white/15 hover:text-white"
        >
          <RotateCcw size={14} aria-hidden /> From the top
        </button>
        <div role="group" aria-label="Playback speed" className="flex items-center gap-1">
          {RATES.map((r) => (
            <button
              key={r}
              type="button"
              aria-pressed={player.rate === r}
              onClick={() => player.setRate(r)}
              className={`rounded-md px-2.5 py-1.5 text-xs tabular-nums ${player.rate === r ? 'bg-white text-ink' : 'text-zinc-400 hover:text-white'}`}
            >
              {r}×
            </button>
          ))}
        </div>
        <span className="ml-auto font-mono text-xs tabular-nums text-zinc-400">
          {fmtTime(Math.max(0, t))} / {fmtTime(snippet.duration)}
        </span>
        {!props.audioSrc && <span className="w-full text-xs text-amber-200">Add your song in step 1 to listen here.</span>}
      </div>

      {error && (
        <p role="alert" className="flex items-start gap-2 rounded-xl bg-red-500/10 px-4 py-3 text-sm text-red-200 ring-1 ring-red-400/30">
          <CircleAlert size={16} className="mt-0.5 shrink-0" aria-hidden /> {error} You can still time it by tapping along.
        </p>
      )}

      {/* Type or paste the lyrics */}
      {draft !== null && tapping && (
        <TapAlong
          lines={typed}
          player={player}
          start={snippet.start}
          end={partEnd}
          onCancel={() => setTapping(false)}
          onDone={(words) => {
            replaceRange(words, [snippet.start, partEnd])
            setTapping(false)
            setDraft(null)
          }}
        />
      )}
      {draft !== null && !tapping && (
        <section aria-labelledby="type-h" className="space-y-3">
          <h3 id="type-h" className="text-base text-white">
            {props.words.length === 0 ? 'No lyrics here yet. Type or paste them' : 'Type or paste your lyrics'}
          </h3>
          <p className="text-sm text-zinc-400">One line per line, the way you’d write them down. Onbeat listens to the song and finds when each word is sung.</p>
          <textarea
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            disabled={matching !== null}
            rows={Math.min(16, Math.max(6, draft.split('\n').length + 1))}
            spellCheck={false}
            aria-labelledby="type-h"
            placeholder={'First line of the part\nSecond line\n…'}
            className="w-full rounded-xl bg-ink p-4 text-[15px] leading-relaxed text-white ring-1 ring-white/10 outline-none placeholder:text-zinc-600 focus:ring-2 focus:ring-blue disabled:opacity-60"
          />
          <div role="radiogroup" aria-label="These lyrics are for" className="flex flex-wrap items-center gap-2 text-sm text-zinc-400">
            These are the words for
            {[false, true].map((all) => (
              <button
                key={String(all)}
                type="button"
                role="radio"
                aria-checked={whole === all}
                onClick={() => setScope(all)}
                className={`rounded-lg px-3 py-1.5 ${whole === all ? 'bg-white text-ink' : 'text-zinc-300 ring-1 ring-white/15 hover:text-white'}`}
              >
                {all ? 'the whole song' : `this part (${fmtTime(snippet.start)} to ${fmtTime(partEnd)})`}
              </button>
            ))}
          </div>
          {tooMany && (
            <p role="status" className="text-sm text-amber-200">
              That’s a lot of words for {Math.round(snippet.duration)} seconds. If you pasted the full lyrics, choose “the whole song”.
            </p>
          )}
          <div className="flex flex-wrap items-center gap-2">
            <NavButton
              loading={matching === 'all'}
              disabled={typedCount === 0 || !props.assetId || matching !== null}
              onClick={async () => {
                const heard = props.allWords.filter((w) => w.end > range[0] && w.start < range[1] && w.text.trim())
                if (await match('all', draft, range, heard)) setDraft(null)
              }}
            >
              {matching !== 'all' && <Mic size={16} aria-hidden />}
              {matching === 'all' ? 'Listening for your words…' : 'Match to the song'}
            </NavButton>
            {!whole && (
              <NavButton variant="secondary" disabled={typedCount === 0 || matching !== null || !player.ready} onClick={() => setTapping(true)}>
                <Hand size={16} aria-hidden /> Tap along instead
              </NavButton>
            )}
            {props.words.length > 0 && (
              <NavButton variant="ghost" disabled={matching !== null} onClick={() => setDraft(null)}>
                Cancel
              </NavButton>
            )}
          </div>
          {matching === 'all' && <p className="text-sm text-zinc-500">{whole ? 'A few minutes for a whole song.' : 'Usually under a minute.'} The first time also downloads a small listening model.</p>}
        </section>
      )}

      {/* Sung bits nothing was picked up from */}
      {draft === null &&
        gaps.map((gap) => (
          <GapCard
            key={`${gap[0]}-${gap[1]}`}
            gap={gap}
            from={snippet.start}
            busy={matching === `gap-${gap[0]}`}
            disabled={matching !== null || !props.assetId}
            onPlay={() => player.play(gap[0])}
            onAdd={(text) => void match(`gap-${gap[0]}`, text, gap, [])}
          />
        ))}

      {/* Lyric sheet */}
      {draft === null && (
      <section aria-labelledby="sheet-h">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 id="sheet-h" className="text-base text-white">
            Your lyrics
          </h3>
          <NavButton variant="secondary" onClick={openText} disabled={matching !== null}>
            <Pencil size={14} aria-hidden /> Type or paste them instead
          </NavButton>
        </div>
        {props.words.length === 0 ? (
          <p className="rounded-xl bg-white/[0.03] px-4 py-10 text-center text-sm text-zinc-400 ring-1 ring-white/10">
            No words in this part. An instrumental is fine too: just carry on.
          </p>
        ) : (
          <ol className="flex flex-wrap gap-2 rounded-xl bg-white/[0.03] p-4 ring-1 ring-white/10" aria-label="Words">
            {props.words.map((w, i) => {
              const active = i === activeIndex
              return (
                <li
                  key={i}
                  className={`group flex items-center rounded-lg transition ${active ? 'bg-blue text-white ring-2 ring-blue-2' : 'bg-white/[0.06] ring-1 ring-white/10 focus-within:ring-2 focus-within:ring-blue'}`}
                >
                  <input
                    aria-label={`Word ${i + 1} at ${w.start.toFixed(2)} seconds`}
                    value={w.text}
                    size={Math.max(2, w.text.length)}
                    onFocus={() => {
                      setPicked(i)
                      player.seek(snippet.start + w.start)
                    }}
                    style={{ fontFamily: w.font ? `"${w.font}"` : undefined, fontSize: w.big ? 20 : undefined, fontWeight: w.big ? 700 : undefined }}
                    onChange={(e) => update(i, { text: e.target.value })}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') {
                        e.preventDefault()
                        player.play(snippet.start + w.start)
                      }
                    }}
                    className="bg-transparent px-2.5 py-1.5 text-[15px] text-inherit outline-none"
                  />
                  <button
                    type="button"
                    onClick={() => remove(i)}
                    aria-label={`Remove “${w.text}”`}
                    className="mr-1 rounded p-1 text-zinc-500 opacity-0 transition group-focus-within:opacity-100 group-hover:opacity-100 hover:text-red-300"
                  >
                    <X size={13} aria-hidden />
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setPicked(null)
                      props.onWords(insertAfter(props.words, i))
                    }}
                    aria-label={`Add a word after “${w.text}”`}
                    title="Add a word here"
                    className="mr-1 rounded p-1 text-zinc-500 opacity-0 transition group-focus-within:opacity-100 group-hover:opacity-100 hover:text-white"
                  >
                    <Plus size={13} aria-hidden />
                  </button>
                </li>
              )
            })}
          </ol>
        )}
        {props.words.length > 0 && (
          <div className="mt-3 rounded-xl bg-white/[0.03] px-4 py-2 ring-1 ring-white/10">
            <WordTools word={(picked !== null && props.words[picked]) || null} onChange={(patch) => picked !== null && update(picked, patch)} />
          </div>
        )}
        {props.words.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
            <p className="text-xs text-zinc-500">Press Enter on a word to hear it. Lots of wrong words? Try picking the language or “Best” listening in the Song step.</p>
            <div className="ml-auto flex items-center gap-2 text-xs text-zinc-400" role="group" aria-label="Move all the lyrics">
              Lyrics out of time?
              <button type="button" onClick={() => props.onWords(nudge(props.words, -0.05))} className="rounded-lg px-2.5 py-1.5 text-zinc-200 ring-1 ring-white/15 hover:text-white">
                Earlier
              </button>
              <button type="button" onClick={() => props.onWords(nudge(props.words, 0.05))} className="rounded-lg px-2.5 py-1.5 text-zinc-200 ring-1 ring-white/15 hover:text-white">
                Later
              </button>
            </div>
          </div>
        )}
      </section>
      )}

      {/* Timing (advanced) */}
      {draft === null && props.words.length > 0 && (
        <details className="group rounded-xl ring-1 ring-white/10">
          <summary className="flex cursor-pointer list-none items-center gap-2 px-4 py-3 text-sm text-zinc-300 hover:text-white">
            <ChevronRight size={16} className="transition-transform group-open:rotate-90" aria-hidden />
            Fine-tune word timing
          </summary>
          <div className="max-h-96 overflow-y-auto border-t border-white/10">
            <table className="w-full text-left text-sm">
              <thead className="sticky top-0 bg-ink-2 text-xs text-zinc-500">
                <tr>
                  <th className="px-4 py-2 font-medium">Word</th>
                  <th className="px-2 py-2 font-medium">Starts (s)</th>
                  <th className="px-2 py-2 font-medium">Ends (s)</th>
                  <th className="px-2 py-2" />
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {props.words.map((w, i) => (
                  <tr key={i} className={i === activeIndex ? 'bg-blue/15' : undefined}>
                    <td className="px-4 py-1.5 text-white">{w.text}</td>
                    <td className="px-2 py-1.5">
                      <DecimalInput aria-label={`Start of ${w.text}`} value={w.start} step={0.05} min={0} max={w.end} onChange={(start) => update(i, { start })} className="w-24 rounded-md bg-ink px-2 py-1 font-mono text-xs text-white ring-1 ring-white/10 outline-none focus:ring-blue" />
                    </td>
                    <td className="px-2 py-1.5">
                      <DecimalInput aria-label={`End of ${w.text}`} value={w.end} step={0.05} min={w.start} max={snippet.duration} onChange={(end) => update(i, { end })} className="w-24 rounded-md bg-ink px-2 py-1 font-mono text-xs text-white ring-1 ring-white/10 outline-none focus:ring-blue" />
                    </td>
                    <td className="px-2 py-1.5 text-right">
                      <button type="button" onClick={() => player.play(snippet.start + w.start)} aria-label={`Play from ${w.text}`} className="rounded p-1.5 text-zinc-400 hover:text-white">
                        <Play size={14} aria-hidden />
                      </button>
                      <button type="button" onClick={() => remove(i)} aria-label={`Remove ${w.text}`} className="rounded p-1.5 text-zinc-500 hover:text-red-300">
                        <Trash2 size={14} aria-hidden />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}

      {/* Beats (advanced) */}
      <details className="group rounded-xl ring-1 ring-white/10">
        <summary className="flex cursor-pointer list-none items-center gap-2 px-4 py-3 text-sm text-zinc-300 hover:text-white">
          <ChevronRight size={16} className="transition-transform group-open:rotate-90" aria-hidden />
          Fine-tune beats <span className="text-zinc-500">({props.beats.length}, cuts land on these)</span>
        </summary>
        <div className="space-y-3 border-t border-white/10 p-4">
          <button
            type="button"
            onClick={() => {
              const at = Number(Math.max(0, t).toFixed(2))
              props.onBeats([...props.beats, at].sort((a, b) => a - b))
            }}
            className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm text-zinc-200 ring-1 ring-white/15 hover:text-white"
          >
            <Plus size={14} aria-hidden /> Add a beat at {fmtTime(Math.max(0, t))}
          </button>
          {props.beats.length === 0 ? (
            <p className="text-sm text-zinc-500">No beats in this part.</p>
          ) : (
            <ul className="flex max-h-40 flex-wrap gap-1.5 overflow-y-auto">
              {props.beats.map((b, i) => (
                <li key={`${b}-${i}`} className="flex items-center gap-1 rounded-md bg-white/[0.06] py-1 pl-2.5 pr-1 font-mono text-xs text-zinc-200 ring-1 ring-white/10">
                  <button type="button" onClick={() => player.seek(snippet.start + b)} className="hover:text-white">
                    {b.toFixed(2)}s
                  </button>
                  <button type="button" onClick={() => props.onBeats(props.beats.filter((_, j) => j !== i))} aria-label={`Remove beat at ${b.toFixed(2)} seconds`} className="rounded p-0.5 text-zinc-500 hover:text-red-300">
                    <X size={12} aria-hidden />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </details>
    </div>
  )
}

/** A sung stretch with no words: listen, type, done. No timing by hand. */
function GapCard(props: { gap: Span; from: number; busy: boolean; disabled: boolean; onPlay: () => void; onAdd: (text: string) => void }) {
  const [text, setText] = useState('')
  const [a, b] = props.gap
  return (
    <section className="space-y-3 rounded-xl bg-amber-500/[0.07] p-4 ring-1 ring-amber-400/30">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-amber-100">
          Someone’s singing from {fmtTime(Math.max(0, a - props.from))} to {fmtTime(b - props.from)}, but the words weren’t clear. What are they?
        </p>
        <button type="button" onClick={props.onPlay} className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm text-zinc-200 ring-1 ring-white/15 hover:text-white">
          <Play size={14} aria-hidden /> Hear it
        </button>
      </div>
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        disabled={props.busy}
        rows={2}
        aria-label="The words in this bit"
        placeholder="Type the words you hear, or leave it empty"
        className="w-full rounded-lg bg-ink p-3 text-[15px] text-white ring-1 ring-white/10 outline-none placeholder:text-zinc-600 focus:ring-2 focus:ring-blue disabled:opacity-60"
      />
      <NavButton loading={props.busy} disabled={props.disabled || !text.trim()} onClick={() => props.onAdd(text)}>
        {props.busy ? 'Listening for your words…' : 'Add these words'}
      </NavButton>
    </section>
  )
}
