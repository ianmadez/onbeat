import { useState } from 'react'
import { Hand, Play } from 'lucide-react'

import type { usePlayer } from '../../hooks/usePlayer'
import { fromTaps, type TimedWord } from '../../lib/lyrics'
import { NavButton } from '../Wizard/StepShell'

interface TapAlongProps {
  lines: string[][]
  player: ReturnType<typeof usePlayer>
  /** Part of the song, in seconds. */
  start: number
  end: number
  onDone: (words: TimedWord[]) => void
  onCancel: () => void
}

/** Time lyrics by ear: tap once as each line starts. */
export function TapAlong({ lines, player, start, end, onDone, onCancel }: TapAlongProps) {
  const [taps, setTaps] = useState<number[] | null>(null)
  const next = taps?.length ?? 0

  const begin = () => {
    setTaps([])
    player.play(start)
  }
  const finish = (all: number[]) => {
    player.pause()
    onDone(fromTaps(lines, all, end))
  }
  const tap = () => {
    if (!taps) return begin()
    // hands land a little after the ear
    const at = Math.max(start, player.now() - 0.08)
    if (taps.length && at <= taps[taps.length - 1]! + 0.1) return // looped round, or a double tap
    const all = [...taps, at]
    if (all.length >= lines.length) finish(all)
    else setTaps(all)
  }

  return (
    <div data-own-space className="space-y-4 rounded-xl bg-white/[0.03] p-5 text-center ring-1 ring-blue/50">
      <p className="text-sm text-zinc-400">{taps ? `Line ${next + 1} of ${lines.length}. Tap when it starts:` : 'The song plays. Tap the button (or press Space) as each line starts.'}</p>
      <p className="font-display text-2xl text-white" aria-live="polite">
        {lines[next]?.join(' ')}
      </p>
      {lines[next + 1] && <p className="text-sm text-zinc-500">then: {lines[next + 1]!.join(' ')}</p>}
      <button type="button" autoFocus onPointerDown={(e) => e.button === 0 && tap()} onKeyDown={(e) => {
          if ((e.code === 'Space' || e.key === 'Enter') && !e.repeat) {
            e.preventDefault()
            tap()
          }
        }}
        className="btn-primary mx-auto flex w-full max-w-sm items-center justify-center gap-2 rounded-2xl py-6 text-lg font-semibold"
      >
        {taps ? <Hand size={20} aria-hidden /> : <Play size={20} aria-hidden />}
        {taps ? 'Tap' : 'Start'}
      </button>
      <div className="flex justify-center gap-2">
        {taps && (
          <NavButton variant="ghost" onClick={begin}>
            Start over
          </NavButton>
        )}
        {taps && taps.length > 0 && (
          <NavButton variant="secondary" onClick={() => finish(taps)}>
            Use what I tapped
          </NavButton>
        )}
        <NavButton
          variant="ghost"
          onClick={() => {
            player.pause()
            onCancel()
          }}
        >
          Cancel
        </NavButton>
      </div>
    </div>
  )
}
