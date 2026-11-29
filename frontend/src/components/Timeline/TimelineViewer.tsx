import type { Timeline } from '../../types/timeline'

export interface TimelineViewerProps {
    timeline: Timeline | null
    currentTime?: number
}

export function TimelineViewer({ timeline, currentTime = 0 }: TimelineViewerProps) {
    if (!timeline || !timeline.scenes[0]) {
        return (
            <div className="rounded-2xl border border-dashed border-white/10 bg-white/[0.01] p-8 text-center font-mono text-xs text-zinc-500">
                Generate Timeline IR to view the multi-track sequence.
            </div>
        )
    }

    const scene = timeline.scenes[0]
    const videoClips = scene.videoTracks[0]?.clips ?? []
    const lyricLines = scene.lyricTracks[0]?.lines ?? []
    const totalDuration = timeline.scenes[0]
        ? Math.max(...videoClips.map((c) => Number(c.end || c.start)), 1)
        : 15

    const playheadPct = Math.max(0, Math.min(100, (currentTime / totalDuration) * 100))

    const colors = [
        'from-fuchsia-600/40 to-pink-600/30 border-fuchsia-500/50',
        'from-cyan-600/40 to-blue-600/30 border-cyan-500/50',
        'from-purple-600/40 to-indigo-600/30 border-purple-500/50',
        'from-emerald-600/40 to-teal-600/30 border-emerald-500/50',
    ]

    return (
        <div className="relative space-y-4 rounded-2xl border border-white/10 bg-black/70 p-5 backdrop-blur-md">
            <div className="flex items-center justify-between border-b border-white/5 pb-3">
                <span className="font-mono text-xs font-bold uppercase tracking-wider text-zinc-300">
                    Timeline Composition Tracks ({totalDuration.toFixed(1)}s)
                </span>
                <div className="flex items-center gap-3 font-mono text-[11px]">
                    <span className="text-cyan-400">{currentTime.toFixed(1)}s</span>
                    <span className="text-zinc-600">•</span>
                    <span className="text-zinc-500">
                        {videoClips.length} Cuts • {lyricLines.length} Lyric Blocks
                    </span>
                </div>
            </div>

            {/* Video Track */}
            <div className="space-y-1.5">
                <div className="font-mono text-[10px] uppercase tracking-wider text-zinc-500">
                    Video Track (Beat Jump Cuts)
                </div>
                <div className="relative h-12 w-full overflow-hidden rounded-xl border border-white/10 bg-zinc-950">
                    {videoClips.map((clip, i) => {
                        const start = Number(clip.start)
                        const end = Number(clip.end ?? start + 1)
                        const leftPct = (start / totalDuration) * 100
                        const widthPct = Math.max(1, ((end - start) / totalDuration) * 100)
                        const colorClass = colors[i % colors.length]

                        return (
                            <div
                                key={clip.id}
                                className={`absolute top-0 flex h-full items-center overflow-hidden border-r bg-gradient-to-r px-2 font-mono text-[10px] text-white backdrop-blur-sm ${colorClass}`}
                                style={{ left: `${leftPct}%`, width: `${widthPct}%` }}
                                title={`${clip.id}: ${start.toFixed(2)}s - ${end.toFixed(2)}s`}
                            >
                                <span className="truncate font-semibold">#{i + 1}</span>
                            </div>
                        )
                    })}

                    {/* Synced Playhead */}
                    <div
                        className="pointer-events-none absolute top-0 h-full w-[2px] bg-cyan-400 shadow-[0_0_8px_#06b6d4]"
                        style={{ left: `${playheadPct}%` }}
                    />
                </div>
            </div>

            {/* Lyric Track */}
            <div className="space-y-1.5">
                <div className="font-mono text-[10px] uppercase tracking-wider text-zinc-500">
                    Lyric Track (Word Timing Events)
                </div>
                <div className="relative h-10 w-full overflow-hidden rounded-xl border border-white/10 bg-zinc-950">
                    {lyricLines.map((line, i) => {
                        const start = line.start
                        const end = line.end
                        const leftPct = (start / totalDuration) * 100
                        const widthPct = Math.max(2, ((end - start) / totalDuration) * 100)

                        return (
                            <div
                                key={line.id || i}
                                className="absolute top-1 flex h-8 items-center overflow-hidden rounded border border-fuchsia-500/40 bg-fuchsia-500/15 px-1.5 font-mono text-[10px] text-fuchsia-200"
                                style={{ left: `${leftPct}%`, width: `${widthPct}%` }}
                                title={`"${line.text}" (${start.toFixed(2)}s - ${end.toFixed(2)}s)`}
                            >
                                <span className="truncate">{line.text}</span>
                            </div>
                        )
                    })}

                    {/* Synced Playhead */}
                    <div
                        className="pointer-events-none absolute top-0 h-full w-[2px] bg-cyan-400 shadow-[0_0_8px_#06b6d4]"
                        style={{ left: `${playheadPct}%` }}
                    />
                </div>
            </div>
        </div>
    )
}