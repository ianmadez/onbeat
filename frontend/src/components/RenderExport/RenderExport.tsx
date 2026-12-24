import { renderVideoUrl } from '../../services/api'
import type { RenderJob, Timeline, ValidationResult } from '../../types/timeline'
import { ExportedVideo } from '../VideoPlayer/ExportedVideo'
import { VideoPlayer } from '../VideoPlayer/VideoPlayer'
import { CircleAlert, CircleCheck, RotateCcw, Shuffle, TriangleAlert } from 'lucide-react'

import { Spinner } from '../Wizard/fields'
import { NavButton } from '../Wizard/StepShell'

export interface RenderExportProps {
  timeline: Timeline | null
  validation: ValidationResult | null
  /** Building the edit or starting its preview. */
  generating: boolean
  error: string | null
  /** Build the edit and its preview again. */
  onRebuild: () => void
  onRender: () => void
  /** Same edit, different moments of the footage. */
  onShuffle: () => void
  /** Render request sent, job not created yet. */
  submitting?: boolean
  /** Quick half-size render, made as soon as you get here. */
  preview: RenderJob | null
  job: RenderJob | null
}

const percent = (job: RenderJob | null) => Math.round((job?.progress ?? 0) * 100)

export function RenderExport(props: RenderExportProps) {
  const running = props.job?.status === 'running' || props.job?.status === 'queued'
  const done = props.job?.status === 'done'
  const failed = props.job?.status === 'error'
  const previewing = props.preview?.status === 'running' || props.preview?.status === 'queued'

  const clipCount = props.timeline?.scenes[0]?.videoTracks[0]?.clips.length ?? 0
  const wordCount = props.timeline?.scenes[0]?.lyricTracks[0]?.lines.reduce((n, l) => n + l.words.length, 0) ?? 0

  const width = props.timeline?.width ?? 1080
  const height = props.timeline?.height ?? 1920
  const shape = width < height ? 'Tall 9:16' : width === height ? 'Square 1:1' : 'Wide 16:9'

  const errors = props.validation?.issues.filter((i) => i.severity === 'error') ?? []
  // An off-beat cut is a detail (the outro, or a hand-moved beat), not a problem to fix.
  const warnings = props.validation?.issues.filter((i) => i.severity === 'warning' && i.code !== 'cut-off-beat') ?? []

  return (
    <div className="space-y-6">
      {/* The video: preview first, the finished one when it's ready */}
      {done && props.job ? (
        <div className="flex flex-col items-center gap-5 rounded-2xl bg-white/[0.03] p-6 ring-1 ring-emerald-400/30">
          <p className="flex items-center gap-2 text-sm text-emerald-300">
            <CircleCheck size={16} aria-hidden /> Your video is ready.
          </p>
          <ExportedVideo key={props.job.id} id={props.job.id} width={width} height={height} />
        </div>
      ) : (
        <div className="flex flex-col items-center gap-4 rounded-2xl bg-white/[0.03] p-6 ring-1 ring-white/10" aria-live="polite">
          {props.preview?.status === 'done' ? (
            <>
              <VideoPlayer key={props.preview.id} src={renderVideoUrl(props.preview.id)} width={width} height={height} />
              <p className="text-xs text-zinc-500">Quick preview. The MP4 is full 1080p.</p>
            </>
          ) : props.preview?.status === 'error' ? (
            <div className="w-full space-y-2 text-sm text-red-200" role="alert">
              <p className="flex items-start gap-2">
                <CircleAlert size={16} className="mt-0.5 shrink-0" aria-hidden /> {(props.preview.error ?? 'The preview didn’t work.').split('\n')[0]}
              </p>
              <NavButton variant="secondary" onClick={props.onRebuild}>
                <RotateCcw size={14} aria-hidden /> Try again
              </NavButton>
            </div>
          ) : props.generating || previewing ? (
            <div className="flex w-full max-w-[280px] flex-col items-center justify-center gap-3 rounded-3xl bg-ink-3 text-sm text-zinc-300" style={{ aspectRatio: `${width} / ${height}` }}>
              <Spinner />
              {previewing ? `Making a preview… ${percent(props.preview)}%` : 'Cutting your clips to the beat…'}
            </div>
          ) : null}
        </div>
      )}

      {/* Actions */}
      {props.timeline && (
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-center">
          <NavButton
            onClick={props.onRender}
            variant={done ? 'secondary' : 'primary'}
            loading={props.submitting || running}
            disabled={errors.length > 0 || props.generating}
            className="py-3"
          >
            {props.submitting ? 'Starting…' : running ? `Making your video… ${percent(props.job)}%` : done ? 'Make it again' : 'Make the MP4'}
          </NavButton>
          <NavButton variant="secondary" onClick={props.onShuffle} disabled={props.submitting || running || props.generating || previewing} className="py-3">
            <Shuffle size={16} aria-hidden /> Shuffle the shots
          </NavButton>
        </div>
      )}

      {props.error && (
        <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-red-500/10 px-4 py-3 text-sm text-red-200 ring-1 ring-red-400/30">
          <span className="flex items-start gap-2">
            <CircleAlert size={16} className="mt-0.5 shrink-0" aria-hidden /> {props.error}
          </span>
          <NavButton variant="secondary" onClick={props.onRebuild}>
            <RotateCcw size={14} aria-hidden /> Try again
          </NavButton>
        </div>
      )}

      {/* What's in the edit */}
      {props.timeline && (
        <dl className="grid grid-cols-3 gap-3">
          {[
            ['Shots', String(clipCount)],
            ['Words', String(wordCount)],
            ['Shape', `${shape}, 1080p`],
          ].map(([k, v]) => (
            <div key={k} className="rounded-xl bg-white/[0.04] px-4 py-3 ring-1 ring-white/10">
              <dt className="text-xs text-zinc-500">{k}</dt>
              <dd className="mt-0.5 text-base text-white">{v}</dd>
            </div>
          ))}
        </dl>
      )}

      {/* Checks */}
      {props.validation && (errors.length > 0 || warnings.length > 0) ? (
        <ul className="space-y-2" aria-label="Checks">
          {errors.map((issue, i) => (
            <li key={`e${i}`} className="flex items-start gap-2 rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-200 ring-1 ring-red-400/30">
              <CircleAlert size={16} className="mt-0.5 shrink-0" aria-label="Problem" /> {issue.message}
            </li>
          ))}
          {warnings.map((issue, i) => (
            <li key={`w${i}`} className="flex items-start gap-2 rounded-lg bg-amber-500/10 px-3 py-2 text-sm text-amber-100 ring-1 ring-amber-400/30">
              <TriangleAlert size={16} className="mt-0.5 shrink-0" aria-label="Heads up" /> {issue.message}
            </li>
          ))}
        </ul>
      ) : null}

      {/* Progress */}
      {props.job && running && (
        <div className="space-y-2 rounded-xl bg-white/[0.03] p-4 ring-1 ring-white/10" aria-live="polite">
          <div className="flex justify-between text-sm text-zinc-300">
            <span>Making your video…</span>
            <span className="font-mono tabular-nums text-white">{Math.round(props.job.progress * 100)}%</span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-white/10" role="progressbar" aria-valuenow={Math.round(props.job.progress * 100)} aria-valuemin={0} aria-valuemax={100}>
            <div className="h-full rounded-full bg-gradient-to-r from-blue to-blue-2 transition-all duration-300" style={{ width: `${Math.round(props.job.progress * 100)}%` }} />
          </div>
        </div>
      )}

      {failed && props.job && (
        <div role="alert" className="space-y-3 rounded-xl bg-red-500/10 p-4 ring-1 ring-red-400/30">
          <p className="flex items-center gap-2 text-sm text-red-200">
            <CircleAlert size={16} aria-hidden /> {(props.job.error ?? 'The video didn’t finish.').split('\n')[0]}
          </p>
          <div className="flex flex-wrap gap-2">
            <NavButton variant="secondary" onClick={props.onRender}>
              <RotateCcw size={14} aria-hidden /> Try again
            </NavButton>
            <a href="https://github.com/ianmadez/onbeat/issues" target="_blank" rel="noreferrer" className="rounded-xl px-4 py-2.5 text-sm text-zinc-300 ring-1 ring-white/15 hover:text-white">
              Report it
            </a>
          </div>
          <details className="text-xs text-zinc-400">
            <summary className="cursor-pointer hover:text-zinc-200">Show details</summary>
            <pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap rounded-lg bg-black/40 p-3 font-mono text-[11px]">{props.job.error ?? 'Unknown error'}</pre>
          </details>
        </div>
      )}
    </div>
  )
}