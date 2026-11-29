import { renderDownloadUrl } from '../../services/api'
import type { RenderJob, Timeline, ValidationResult } from '../../types/timeline'
import { VideoPlayer } from '../VideoPlayer/VideoPlayer'
import { CircleAlert, CircleCheck, Download, RotateCcw, TriangleAlert } from 'lucide-react'

import { NavButton } from '../Wizard/StepShell'

export interface RenderExportProps {
  timeline: Timeline | null
  validation: ValidationResult | null
  generating: boolean
  error: string | null
  onGenerate: () => void
  onRender: () => void
  /** Render request sent, job not created yet. */
  submitting?: boolean
  job: RenderJob | null
}

export function RenderExport(props: RenderExportProps) {
  const running = props.job?.status === 'running' || props.job?.status === 'queued'
  const done = props.job?.status === 'done'
  const failed = props.job?.status === 'error'

  const clipCount = props.timeline?.scenes[0]?.videoTracks[0]?.clips.length ?? 0
  const lineCount = props.timeline?.scenes[0]?.lyricTracks[0]?.lines.length ?? 0

  const errors = props.validation?.issues.filter((i) => i.severity === 'error') ?? []
  const warnings = props.validation?.issues.filter((i) => i.severity === 'warning') ?? []

  return (
    <div className="space-y-6">
      {/* Actions */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <NavButton
          variant={props.timeline ? 'secondary' : 'primary'}
          onClick={props.onGenerate}
          loading={props.generating}
          disabled={running || props.submitting}
          className="py-3"
        >
          {props.generating ? 'Building the edit…' : props.timeline ? 'Rebuild the edit' : 'Build the edit'}
        </NavButton>

        {props.timeline && (
          <NavButton
            onClick={props.onRender}
            loading={props.submitting || running}
            disabled={errors.length > 0 || props.generating}
            className="py-3"
          >
            {props.submitting ? 'Starting…' : running ? `Rendering… ${Math.round((props.job?.progress ?? 0) * 100)}%` : done ? 'Render again' : 'Make the MP4'}
          </NavButton>
        )}
      </div>

      {props.error && (
        <p role="alert" className="flex items-start gap-2 rounded-xl bg-red-500/10 px-4 py-3 text-sm text-red-200 ring-1 ring-red-400/30">
          <CircleAlert size={16} className="mt-0.5 shrink-0" aria-hidden /> {props.error}
        </p>
      )}

      {/* What's in the edit */}
      {props.timeline && (
        <dl className="grid grid-cols-3 gap-3">
          {[
            ['Clips', String(clipCount)],
            ['Lyric lines', String(lineCount)],
            ['Format', 'Vertical 9:16, 1080p'],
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
      ) : props.validation ? (
        <p className="flex items-center gap-2 text-sm text-emerald-300">
          <CircleCheck size={16} aria-hidden /> Everything checks out.
        </p>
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

      {/* Output */}
      {done && props.job && (
        <div className="flex flex-col items-center gap-5 rounded-2xl bg-white/[0.03] p-6 ring-1 ring-emerald-400/30">
          <p className="flex items-center gap-2 text-sm text-emerald-300">
            <CircleCheck size={16} aria-hidden /> Your video is ready.
          </p>
          <VideoPlayer src={renderDownloadUrl(props.job.id)} />
          <a href={renderDownloadUrl(props.job.id)} download className="btn-primary inline-flex items-center gap-2 rounded-xl px-6 py-3 text-sm font-semibold">
            <Download size={16} aria-hidden /> Download MP4
          </a>
        </div>
      )}

      {failed && props.job && (
        <div role="alert" className="space-y-3 rounded-xl bg-red-500/10 p-4 ring-1 ring-red-400/30">
          <p className="flex items-center gap-2 text-sm text-red-200">
            <CircleAlert size={16} aria-hidden /> The video didn’t finish rendering.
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