import { useCallback, useRef } from 'react'

export interface BeatsStripProps {
  beats: number[]
  duration: number
  windowStart: number
  windowEnd: number
  currentTime?: number
  onSeek?: (time: number) => void
}

export function BeatsStrip({
  beats,
  duration,
  windowStart,
  windowEnd,
  currentTime = 0,
  onSeek,
}: BeatsStripProps) {
  const containerRef = useRef<HTMLDivElement | null>(null)
  const total = Math.max(duration, 0.001)
  const startPct = Math.max(0, (windowStart / total) * 100)
  const endPct = Math.min(100, (windowEnd / total) * 100)
  const playheadPct = Math.max(0, Math.min(100, (currentTime / total) * 100))

  const handlePointerSeek = useCallback(
    (e: React.PointerEvent<HTMLDivElement>) => {
      if (!onSeek || !containerRef.current) return
      const rect = containerRef.current.getBoundingClientRect()
      const clickX = Math.max(0, Math.min(rect.width, e.clientX - rect.left))
      const seekTime = (clickX / rect.width) * total
      onSeek(Number(seekTime.toFixed(2)))
    },
    [onSeek, total],
  )

  return (
    <div
      ref={containerRef}
      onPointerDown={handlePointerSeek}
      className="group relative h-16 w-full cursor-pointer select-none overflow-hidden rounded-xl border border-white/10 bg-black/60 backdrop-blur-md transition-colors hover:border-white/20"
    >
      {/* Background Grid Pattern */}
      <div className="pointer-events-none absolute inset-0 bg-[linear-gradient(to_right,#ffffff05_1px,transparent_1px)] bg-[size:5%_100%]" />

      {/* Beat Transient Markers */}
      {beats.map((beat, i) => {
        const inWindow = beat >= windowStart && beat <= windowEnd
        return (
          <div
            key={i}
            className={`pointer-events-none absolute top-0 h-full w-[2px] transition-colors ${inWindow ? 'bg-fuchsia-400/80 shadow-[0_0_8px_rgba(217,70,239,0.4)]' : 'bg-white/15'
              }`}
            style={{ left: `${(beat / total) * 100}%` }}
          />
        )
      })}

      {/* Snippet Selection Region */}
      <div
        className="pointer-events-none absolute top-0 h-full border-x-2 border-fuchsia-400 bg-fuchsia-500/20 backdrop-brightness-125"
        style={{ left: `${startPct}%`, width: `${Math.max(0, endPct - startPct)}%` }}
      >
        <div className="absolute -left-[3px] top-1/2 h-5 w-1.5 -translate-y-1/2 rounded-full bg-white shadow-md" />
        <div className="absolute -right-[3px] top-1/2 h-5 w-1.5 -translate-y-1/2 rounded-full bg-white shadow-md" />
      </div>

      {/* Synced Audio Playhead */}
      <div
        className="pointer-events-none absolute top-0 h-full w-[2px] bg-cyan-400 shadow-[0_0_12px_#06b6d4] transition-all duration-75"
        style={{ left: `${playheadPct}%` }}
      >
        <div className="absolute -left-1.5 top-0 h-3 w-3 rounded-full border-2 border-black bg-cyan-400 shadow-sm" />
      </div>

      {/* Metadata Badges */}
      <div className="pointer-events-none absolute bottom-1.5 left-3 flex items-center gap-2 rounded-md border border-white/10 bg-black/80 px-2 py-0.5 font-mono text-[10px] text-zinc-300">
        <span className="font-bold text-fuchsia-400">{beats.length} beats</span>
        <span>•</span>
        <span>{duration.toFixed(1)}s total</span>
      </div>

      <div className="pointer-events-none absolute right-3 top-1.5 font-mono text-[10px] text-zinc-500 group-hover:text-zinc-300">
        Click or drag anywhere to scrub audio
      </div>
    </div>
  )
}