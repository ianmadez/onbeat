import type { WordOut } from '../../types/timeline'
import type { Snippet } from '../AudioTrimmer/AudioTrimmer'

export interface LyricEditorProps {
  words: WordOut[]
  onWords: (words: WordOut[]) => void
  beats: number[]
  onBeats: (beats: number[]) => void
  snippet: Snippet
}

export function LyricEditor(props: LyricEditorProps) {
  const updateWord = (index: number, patch: Partial<WordOut>) => {
    props.onWords(props.words.map((word, i) => (i === index ? { ...word, ...patch } : word)))
  }

  const addBeat = () => {
    const next = props.beats.length > 0 ? props.beats[props.beats.length - 1] + 0.5 : 0.0
    props.onBeats([...props.beats, Number(next.toFixed(2))])
  }

  return (
    <div className="space-y-6">
      {/* Beat grid */}
      <div className="rounded-xl border border-white/10 bg-black/50 p-5 backdrop-blur-md">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <span className="font-mono text-xs font-bold uppercase tracking-wider text-zinc-300">
              Beat grid ({props.beats.length})
            </span>
            <p className="mt-0.5 text-xs text-zinc-500">Cuts snap to these timestamps</p>
          </div>
          <button
            type="button"
            onClick={addBeat}
            className="cursor-pointer rounded-lg border border-fuchsia-500/30 bg-fuchsia-500/10 px-3 py-1.5 font-mono text-xs font-semibold text-fuchsia-300 transition-all hover:bg-fuchsia-500/20 active:scale-95"
          >
            + Add beat
          </button>
        </div>

        {props.beats.length === 0 ? (
          <p className="py-2 font-mono text-xs text-zinc-500">No beats in the snippet window.</p>
        ) : (
          <div className="flex max-h-32 flex-wrap gap-2 overflow-y-auto pt-1">
            {props.beats.map((beat, i) => (
              <span
                key={i}
                className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 font-mono text-xs text-zinc-300 transition-colors hover:border-fuchsia-500/40"
              >
                <span className="text-zinc-500">#{i + 1}</span>
                <span className="font-semibold text-white">{beat.toFixed(2)}s</span>
                <button
                  type="button"
                  onClick={() => props.onBeats(props.beats.filter((_, j) => j !== i))}
                  className="ml-1 cursor-pointer text-zinc-500 transition-colors hover:text-red-400"
                >
                  ✕
                </button>
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Word table */}
      <div className="overflow-hidden rounded-xl border border-white/10 bg-black/50 backdrop-blur-md">
        <div className="flex items-center justify-between border-b border-white/10 bg-white/5 px-5 py-3">
          <span className="font-mono text-xs font-bold uppercase tracking-wider text-zinc-300">
            Lyric words ({props.words.length})
          </span>
        </div>

        {props.words.length === 0 ? (
          <div className="px-4 py-12 text-center font-mono text-xs text-zinc-500">
            No words in the snippet window. Widen the snippet or adjust its start.
          </div>
        ) : (
          <div className="max-h-96 overflow-y-auto">
            <table className="w-full text-left font-mono text-xs">
              <thead className="sticky top-0 bg-zinc-950/90 text-zinc-400 backdrop-blur-md">
                <tr className="border-b border-white/10">
                  <th className="px-4 py-3 font-semibold">#</th>
                  <th className="px-3 py-3 font-semibold">Word</th>
                  <th className="px-3 py-3 font-semibold">START (S)</th>
                  <th className="px-3 py-3 font-semibold">END (S)</th>
                  <th className="px-3 py-3 font-semibold">DURATION</th>
                  <th className="px-4 py-3 text-right" />
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {props.words.map((word, i) => {
                  const duration = Math.max(0, (word.end || 0) - (word.start || 0))
                  return (
                    <tr key={i} className="transition-colors hover:bg-white/[0.03]">
                      <td className="px-4 py-2 font-mono text-zinc-500">{i + 1}</td>
                      <td className="px-3 py-2">
                        <input
                          className="w-full rounded-lg border border-transparent bg-white/5 px-2.5 py-1.5 font-display text-sm font-semibold text-white outline-none transition-colors hover:border-white/20 focus:border-fuchsia-500 focus:bg-black"
                          value={word.text}
                          onChange={(event) => updateWord(i, { text: event.target.value })}
                        />
                      </td>
                      <td className="px-3 py-2">
                        <input
                          type="number"
                          step={0.05}
                          className="w-24 rounded-lg border border-transparent bg-white/5 px-2.5 py-1.5 font-mono text-xs text-cyan-300 outline-none transition-colors hover:border-white/20 focus:border-fuchsia-500 focus:bg-black"
                          value={Number.isFinite(word.start) ? word.start : ''}
                          onChange={(event) =>
                            updateWord(i, {
                              start: event.target.value === '' ? 0 : Number(event.target.value),
                            })
                          }
                        />
                      </td>
                      <td className="px-3 py-2">
                        <input
                          type="number"
                          step={0.05}
                          className="w-24 rounded-lg border border-transparent bg-white/5 px-2.5 py-1.5 font-mono text-xs text-cyan-300 outline-none transition-colors hover:border-white/20 focus:border-fuchsia-500 focus:bg-black"
                          value={Number.isFinite(word.end) ? word.end : ''}
                          onChange={(event) =>
                            updateWord(i, {
                              end: event.target.value === '' ? 0 : Number(event.target.value),
                            })
                          }
                        />
                      </td>
                      <td className="px-3 py-2 text-zinc-500">
                        {duration.toFixed(2)}s
                      </td>
                      <td className="px-4 py-2 text-right">
                        <button
                          type="button"
                          onClick={() => props.onWords(props.words.filter((_, j) => j !== i))}
                          className="cursor-pointer rounded p-1 text-zinc-600 transition-colors hover:bg-red-500/10 hover:text-red-400"
                        >
                          ✕
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="flex items-center gap-2 rounded-xl border border-white/5 bg-white/5 px-4 py-3 font-mono text-xs text-zinc-400">
        <span className="text-amber-400">Note:</span> Keep cut boundaries within 0.1s of a beat to avoid cut-off-beat warnings.
      </div>
    </div>
  )
}