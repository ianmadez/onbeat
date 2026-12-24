import { useRef, useState } from 'react'
import { Check, Flag, Pause, Play, Repeat, RotateCcw, Upload, X } from 'lucide-react'

import type { AudioStage } from '../../hooks/useAudioAnalysis'
import { fmtTime, usePlayer } from '../../hooks/usePlayer'
import { audioFileUrl } from '../../services/api'
import type { AnalysisResult } from '../../types/timeline'
import { BeatsStrip } from '../Wizard/BeatsStrip'
import { NumField, Spinner } from '../Wizard/fields'
import { NavButton } from '../Wizard/StepShell'

export interface Snippet {
  start: number
  duration: number
}

export interface AudioTrimmerProps {
  stage: AudioStage
  onUpload: (file: File) => void
  onClear: () => void
  /** Carry on without waiting for the transcription. */
  onSkip: () => void
  snippet: Snippet
  onSnippet: (snippet: Snippet) => void
  songDuration: number | null
}

const chip = (active: boolean) =>
  `rounded-lg px-3 py-1.5 text-sm transition ${active ? 'bg-white text-ink' : 'text-zinc-300 ring-1 ring-white/15 hover:text-white hover:ring-white/30'}`

export function AudioTrimmer(props: AudioTrimmerProps) {
  const inputRef = useRef<HTMLInputElement | null>(null)
  const [loopSnippet, setLoopSnippet] = useState(true)

  const stage = props.stage
  const busy = stage.stage === 'uploading' || stage.stage === 'analyzing'
  const done = stage.stage === 'done'
  const result = stage.stage === 'done' ? stage.result : null
  const songDuration = props.songDuration ?? result?.duration ?? 0
  const end = props.snippet.start + props.snippet.duration

  // Streams from the backend, so the player survives switching steps.
  const src = stage.stage === 'done' || stage.stage === 'analyzing' ? audioFileUrl(stage.asset.id) : null
  const player = usePlayer(done ? src : null, loopSnippet ? { start: props.snippet.start, end } : null)

  const clampSnippet = (next: Snippet): Snippet => {
    const total = songDuration > 0 ? songDuration : next.start + next.duration
    const start = Math.max(0, Math.min(next.start, Math.max(0, total - 1)))
    const duration = Math.min(Math.max(1, next.duration), Math.max(1, total - start))
    return { start: Number(start.toFixed(2)), duration: Number(duration.toFixed(2)) }
  }
  const set = (patch: Partial<Snippet>) => props.onSnippet(clampSnippet({ ...props.snippet, ...patch }))

  return (
    <div className="space-y-6">
      <input
        ref={inputRef}
        type="file"
        accept="audio/*,.mp3,.wav,.m4a,.flac,.ogg,.aac,.opus"
        className="hidden"
        onChange={(event) => {
          const file = event.target.files?.[0]
          if (file) props.onUpload(file)
          event.target.value = ''
        }}
      />

      <div className="flex flex-wrap items-center gap-3">
        <NavButton onClick={() => inputRef.current?.click()} loading={busy} variant={done ? 'secondary' : 'primary'} className="py-3">
          {!busy && <Upload size={16} aria-hidden />}
          {stage.stage === 'uploading'
            ? 'Uploading…'
            : stage.stage === 'analyzing'
              ? 'Listening to your song…'
              : done
                ? 'Use a different song'
                : 'Choose your song'}
        </NavButton>
        {done && (
          <NavButton
            variant="ghost"
            onClick={() => {
              player.pause()
              props.onClear()
            }}
          >
            <X size={16} aria-hidden /> Remove
          </NavButton>
        )}
        {!done && !busy && <span className="text-sm text-zinc-500">MP3, WAV, M4A, FLAC or OGG</span>}
      </div>

      {stage.stage === 'analyzing' && <Listening result={stage.result} onSkip={props.onSkip} />}

      {stage.stage === 'error' && (
        <p role="alert" className="rounded-xl bg-red-500/10 px-4 py-3 text-sm text-red-300 ring-1 ring-red-400/30">
          {stage.message}
        </p>
      )}

      {done && result && (
        <div className="space-y-5">
          {result.warning && (
            <p role="status" className="rounded-xl bg-amber-500/10 px-4 py-3 text-sm text-amber-100 ring-1 ring-amber-400/30">
              {result.warning}
            </p>
          )}
          <dl className="grid grid-cols-3 gap-3">
            {[
              ['Tempo', result.bpm ? `${Math.round(result.bpm)} BPM` : '–'],
              ['Song length', songDuration ? fmtTime(songDuration) : '–'],
              ['Words heard', String(result.words.length)],
            ].map(([k, v]) => (
              <div key={k} className="rounded-xl bg-white/[0.04] px-4 py-3 ring-1 ring-white/10">
                <dt className="text-xs text-zinc-500">{k}</dt>
                <dd className="mt-0.5 font-mono text-lg tabular-nums text-white">{v}</dd>
              </div>
            ))}
          </dl>

          <section aria-label="Pick the part of the song" className="rounded-xl bg-white/[0.03] p-4 ring-1 ring-white/10">
            <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
              <h3 className="text-base text-white">Pick the part</h3>
              <span className="font-mono text-xs tabular-nums text-zinc-400">
                {fmtTime(player.time)} / {fmtTime(songDuration)}
              </span>
            </div>

            <BeatsStrip
              beats={result.beats.map((b) => b.time)}
              duration={songDuration}
              windowStart={props.snippet.start}
              windowEnd={end}
              currentTime={player.time}
              onSeek={player.seek}
              voiced={result.voiced}
              onMove={(start, duration) => props.onSnippet(clampSnippet({ start, duration }))}
            />
            <p className="mt-2 text-xs text-zinc-500">The highlighted part goes in your video. Drag it to move it, drag its edges to resize, click anywhere else to listen from there.</p>

            <div className="mt-4 flex flex-wrap items-center gap-2">
              <NavButton variant="secondary" onClick={player.toggle} disabled={!player.ready} aria-label={player.playing ? 'Pause' : 'Play'}>
                {player.playing ? <Pause size={16} aria-hidden /> : <Play size={16} aria-hidden />}
                {player.playing ? 'Pause' : 'Play'}
                <kbd className="ml-1 rounded bg-white/10 px-1.5 text-[10px] text-zinc-400">Space</kbd>
              </NavButton>
              <button type="button" aria-pressed={loopSnippet} onClick={() => setLoopSnippet((v) => !v)} className={`${chip(loopSnippet)} inline-flex items-center gap-1.5`}>
                <Repeat size={14} aria-hidden /> Loop the part
              </button>
              <button type="button" onClick={() => set({ start: Number(player.time.toFixed(1)) })} className={`${chip(false)} inline-flex items-center gap-1.5`}>
                <Flag size={14} aria-hidden /> Start here
              </button>
              <button type="button" onClick={() => player.seek(props.snippet.start)} className={`${chip(false)} inline-flex items-center gap-1.5`}>
                <RotateCcw size={14} aria-hidden /> Back to start
              </button>
            </div>

            <div className="mt-5 grid gap-4 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
              <NumField label="Starts at (seconds)" value={props.snippet.start} step={0.5} min={0} max={Math.max(0, songDuration - 1)} onChange={(start) => set({ start })} />
              <NumField label="Length (seconds)" value={props.snippet.duration} step={1} min={1} max={songDuration || undefined} onChange={(duration) => set({ duration })} />
              <div className="flex gap-1.5" role="group" aria-label="Length presets">
                {[15, 30].map((d) => (
                  <button key={d} type="button" onClick={() => set({ duration: d })} className={chip(props.snippet.duration === d)}>
                    {d}s
                  </button>
                ))}
                <button
                  type="button"
                  onClick={() => songDuration > 0 && props.onSnippet({ start: 0, duration: Number(songDuration.toFixed(2)) })}
                  className={chip(songDuration > 0 && props.snippet.start === 0 && props.snippet.duration >= songDuration - 0.5)}
                >
                  Whole song
                </button>
              </div>
            </div>
            <p className="mt-2 text-xs text-zinc-500">
              {fmtTime(props.snippet.start)} to {fmtTime(end)}. Reels work best at 15 to 30 seconds.
            </p>
          </section>
        </div>
      )}
    </div>
  )
}

const STAGES = [
  { id: 'beats', label: 'Finding the beat' },
  { id: 'vocals', label: 'Separating the voice' },
  { id: 'lyrics', label: 'Writing out the lyrics' },
] as const

function Listening({ result, onSkip }: { result: AnalysisResult | null; onSkip: () => void }) {
  const at = Math.max(0, STAGES.findIndex((s) => s.id === (result?.stage ?? 'beats')))
  return (
    <div className="space-y-4 rounded-xl bg-white/[0.03] p-5 ring-1 ring-white/10" aria-live="polite">
      <ol className="space-y-2">
        {STAGES.map((s, i) => (
          <li key={s.id} className={`flex items-center gap-3 text-sm ${i === at ? 'text-white' : 'text-zinc-500'}`}>
            <span className="flex w-4 justify-center">{i < at ? <Check size={14} aria-label="done" /> : i === at ? <Spinner /> : null}</span>
            {s.label}
            {i === at && s.id === 'lyrics' && result && <span className="font-mono text-xs tabular-nums text-zinc-400">{Math.round(result.progress * 100)}%</span>}
          </li>
        ))}
      </ol>
      <p className="text-xs text-zinc-500">A few minutes for a full song the first time (a graphics card makes it quicker). It’s remembered after that.</p>
      {at > 0 && result?.duration ? (
        <NavButton variant="secondary" onClick={onSkip}>
          Skip, I’ll add the lyrics myself
        </NavButton>
      ) : null}
    </div>
  )
}
