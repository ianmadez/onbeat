import { renderDownloadUrl } from '../../services/api'
import type { RenderJob, Timeline, ValidationResult } from '../../types/timeline'
import { VideoPlayer } from '../VideoPlayer/VideoPlayer'
import { Badge, Spinner } from '../Wizard/fields'

export interface RenderExportProps {
  timeline: Timeline | null
  validation: ValidationResult | null
  generating: boolean
  error: string | null
  onGenerate: () => void
  onRender: () => void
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
        <button
          type="button"
          onClick={props.onGenerate}
          disabled={props.generating || running}
          className="rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 px-6 py-3 text-sm font-semibold text-white transition-all hover:scale-[1.02] active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-40"
        >
          {props.generating ? <Spinner /> : null}
          <span className="ml-2">{props.generating ? 'Generating…' : 'Generate timeline'}</span>
        </button>

        {props.timeline && (
          <button
            type="button"
            onClick={props.onRender}
            disabled={running || errors.length > 0}
            className="rounded-xl bg-gradient-to-r from-fuchsia-600 to-pink-600 px-6 py-3 text-sm font-semibold text-white transition-all hover:scale-[1.02] active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-40"
          >
            {running ? <Spinner /> : null}
            <span className="ml-2">{running ? 'Rendering…' : 'Render MP4'}</span>
          </button>
        )}
      </div>

      {props.error && (
        <div className="rounded-xl border border-red-500/30 bg-red-950/40 p-4 font-mono text-xs text-red-300">
          <span className="font-bold text-red-400">Error:</span> {props.error}
        </div>
      )}

      {/* Timeline stats */}
      {props.timeline && (
        <div className="grid grid-cols-3 gap-3">
          <div className="rounded-xl border border-white/5 bg-black/40 p-4">
            <div className="font-mono text-[10px] font-bold uppercase tracking-wider text-zinc-500">
              Clips
            </div>
            <div className="mt-1 font-display text-2xl font-black text-white">{clipCount}</div>
          </div>
          <div className="rounded-xl border border-white/5 bg-black/40 p-4">
            <div className="font-mono text-[10px] font-bold uppercase tracking-wider text-zinc-500">
              Lyric lines
            </div>
            <div className="mt-1 font-display text-2xl font-black text-fuchsia-400">{lineCount}</div>
          </div>
          <div className="rounded-xl border border-white/5 bg-black/40 p-4">
            <div className="font-mono text-[10px] font-bold uppercase tracking-wider text-zinc-500">
              Canvas
            </div>
            <div className="mt-1 font-display text-xl font-bold text-cyan-400">
              {props.timeline.width}×{props.timeline.height}{' '}
              <span className="font-mono text-xs text-zinc-500">@{props.timeline.fps}FPS</span>
            </div>
          </div>
        </div>
      )}

      {/* Validation */}
      {props.validation && (errors.length > 0 || warnings.length > 0) ? (
        <div className="space-y-2 rounded-xl border border-white/10 bg-black/40 p-4">
          <div className="font-mono text-xs font-bold uppercase tracking-wider text-zinc-400 mb-2">
            Validation
          </div>
          {errors.map((issue, i) => (
            <div
              key={`e${i}`}
              className="flex items-center gap-2 rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 font-mono text-xs text-red-300"
            >
              <Badge tone="error">Error</Badge>
              <span>{issue.message}</span>
            </div>
          ))}
          {warnings.map((issue, i) => (
            <div
              key={`w${i}`}
              className="flex items-center gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 font-mono text-xs text-amber-300"
            >
              <Badge tone="warn">Warning</Badge>
              <span>{issue.message}</span>
            </div>
          ))}
        </div>
      ) : props.validation ? (
        <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 px-4 py-3 font-mono text-xs text-emerald-400">
          ✓ No issues found.
        </div>
      ) : null}

      {/* Progress */}
      {props.job && running && (
        <div className="space-y-2 rounded-xl border border-fuchsia-500/30 bg-black/60 p-5 backdrop-blur-md">
          <div className="flex justify-between font-mono text-xs text-zinc-300">
            <span className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-fuchsia-400 animate-ping" />
              Rendering…
            </span>
            <span className="font-bold text-fuchsia-400">{Math.round(props.job.progress * 100)}%</span>
          </div>
          <div className="h-2.5 overflow-hidden rounded-full bg-white/10">
            <div
              className="h-full rounded-full bg-gradient-to-r from-fuchsia-500 to-cyan-400 transition-all duration-300"
              style={{ width: `${Math.round(props.job.progress * 100)}%` }}
            />
          </div>
        </div>
      )}

      {/* Output */}
      {done && props.job && (
        <div className="flex flex-col items-center gap-6 rounded-2xl border border-emerald-500/40 bg-black/70 p-6 backdrop-blur-xl">
          <div className="flex items-center gap-2 font-mono text-xs font-bold uppercase tracking-wider text-emerald-400">
            <Badge tone="ok">Done</Badge> Render complete
          </div>

          <VideoPlayer src={renderDownloadUrl(props.job.id)} />

          <a
            href={renderDownloadUrl(props.job.id)}
            download
            className="inline-flex cursor-pointer items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-500 px-8 py-3.5 font-mono text-xs font-bold uppercase tracking-wider text-black shadow-lg shadow-emerald-950/50 transition-all hover:scale-[1.03] active:scale-[0.98]"
          >
            Download MP4
          </a>
        </div>
      )}

      {failed && props.job && (
        <div className="rounded-xl border border-red-500/40 bg-red-950/50 p-4 font-mono text-xs text-red-300">
          Render failed: {props.job.error ?? 'Unknown error'}
        </div>
      )}
    </div>
  )
}