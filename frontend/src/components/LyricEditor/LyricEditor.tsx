import { ChevronRight, Pause, Play, Plus, RotateCcw, Trash2, X } from 'lucide-react'

import { fmtTime, usePlayer } from '../../hooks/usePlayer'
import type { WordOut } from '../../types/timeline'
import type { Snippet } from '../AudioTrimmer/AudioTrimmer'
import { DecimalInput } from '../Wizard/fields'
import { NavButton } from '../Wizard/StepShell'

export interface LyricEditorProps {
  /** Words in snippet time (0 = start of the chosen part). */
  words: WordOut[]
  onWords: (words: WordOut[]) => void
  beats: number[]
  onBeats: (beats: number[]) => void
  snippet: Snippet
  /** The song, so you can hear what you're correcting. */
  audioSrc?: string | null
}

const RATES = [0.5, 0.75, 1]

export function LyricEditor(props: LyricEditorProps) {
  const { snippet } = props
  const player = usePlayer(props.audioSrc ?? null, { start: snippet.start, end: snippet.start + snippet.duration })
  const t = player.time - snippet.start // snippet-relative playhead

  const update = (i: number, patch: Partial<WordOut>) =>
    props.onWords(props.words.map((w, j) => (j === i ? { ...w, ...patch } : w)))
  const remove = (i: number) => props.onWords(props.words.filter((_, j) => j !== i))
  const activeIndex = player.playing || player.time > 0 ? props.words.findIndex((w) => t >= w.start && t < w.end) : -1

  return (
    <div className="space-y-6">
      {/* Player */}
      <div className="flex flex-wrap items-center gap-3 rounded-xl bg-white/[0.03] p-3 ring-1 ring-white/10">
        <NavButton onClick={() => player.toggle()} disabled={!props.audioSrc || !player.ready} aria-label={player.playing ? 'Pause' : 'Play'}>
          {player.playing ? <Pause size={16} aria-hidden /> : <Play size={16} aria-hidden />}
          {player.playing ? 'Pause' : 'Play the part'}
        </NavButton>
        <button
          type="button"
          onClick={() => player.seek(snippet.start)}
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

      {/* Lyric sheet */}
      <section aria-labelledby="sheet-h">
        <div className="mb-3 flex items-baseline justify-between">
          <h3 id="sheet-h" className="text-base text-white">
            Your lyrics
          </h3>
          <span className="text-xs text-zinc-500">Click a word to fix it. The song jumps there so you can hear it.</span>
        </div>
        {props.words.length === 0 ? (
          <p className="rounded-xl bg-white/[0.03] px-4 py-10 text-center text-sm text-zinc-400 ring-1 ring-white/10">
            No words in this part. Go back to step 1 and move or lengthen the part.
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
                    onFocus={() => player.seek(snippet.start + w.start)}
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
                </li>
              )
            })}
          </ol>
        )}
        <p className="mt-2 text-xs text-zinc-500">Tip: press Enter in a word to hear it, slow the song to 0.5× for fast verses.</p>
      </section>

      {/* Timing (advanced) */}
      {props.words.length > 0 && (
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
