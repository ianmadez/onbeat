import { useRef } from 'react'

export interface BeatsStripProps {
  beats: number[]
  duration: number
  windowStart: number
  windowEnd: number
  currentTime?: number
  onSeek?: (time: number) => void
  /** Stretches with singing, drawn along the bottom. */
  voiced?: [number, number][]
  /** The part was dragged or resized. */
  onMove?: (start: number, duration: number) => void
}

type Drag = { kind: 'move' | 'start' | 'end'; from: number; start: number; end: number; moved: boolean }

export function BeatsStrip({
  beats,
  duration,
  windowStart,
  windowEnd,
  currentTime = 0,
  onSeek,
  voiced = [],
  onMove,
}: BeatsStripProps) {
  const containerRef = useRef<HTMLDivElement | null>(null)
  const total = Math.max(duration, 0.001)
  const startPct = Math.max(0, (windowStart / total) * 100)
  const endPct = Math.min(100, (windowEnd / total) * 100)
  const playheadPct = Math.max(0, Math.min(100, (currentTime / total) * 100))

  const drag = useRef<Drag | null>(null)

  const timeAt = (clientX: number) => {
    const rect = containerRef.current!.getBoundingClientRect()
    return (Math.max(0, Math.min(rect.width, clientX - rect.left)) / rect.width) * total
  }

  const onPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (e.button !== 0) return
    const at = timeAt(e.clientX)
    const grip = (10 / e.currentTarget.getBoundingClientRect().width) * total // 10 px handles
    const kind =
      Math.abs(at - windowStart) < grip ? 'start' : Math.abs(at - windowEnd) < grip ? 'end' : at > windowStart && at < windowEnd ? 'move' : null
    if (!kind || !onMove) {
      onSeek?.(Number(at.toFixed(2)))
      return
    }
    e.currentTarget.setPointerCapture(e.pointerId)
    drag.current = { kind, from: at, start: windowStart, end: windowEnd, moved: false }
  }

  const onPointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const d = drag.current
    if (!d || !onMove) return
    const by = timeAt(e.clientX) - d.from
    if (!d.moved && Math.abs(by) < (3 / e.currentTarget.getBoundingClientRect().width) * total) return
    d.moved = true
    const length = d.end - d.start
    if (d.kind === 'move') onMove(Math.max(0, Math.min(total - length, d.start + by)), length)
    else if (d.kind === 'start') {
      const start = Math.max(0, Math.min(d.end - 1, d.start + by))
      onMove(start, d.end - start)
    } else onMove(d.start, Math.max(1, Math.min(total, d.end + by) - d.start))
  }

  const onPointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    // a plain click inside the part listens from there
    if (drag.current && !drag.current.moved) onSeek?.(Number(timeAt(e.clientX).toFixed(2)))
    drag.current = null
  }

  return (
    <div
      ref={containerRef}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerCancel={() => (drag.current = null)}
      className="group relative h-16 w-full cursor-pointer touch-none select-none overflow-hidden rounded-xl border border-white/10 bg-black/60 backdrop-blur-md transition-colors hover:border-white/20"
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

      {/* Where the singing is */}
      {voiced.map(([a, b]) => (
        <div
          key={a}
          className="pointer-events-none absolute bottom-0 h-1 bg-cyan-400/60"
          style={{ left: `${(a / total) * 100}%`, width: `${((b - a) / total) * 100}%` }}
        />
      ))}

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
    </div>
  )
}
