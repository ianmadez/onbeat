import { useContext, useEffect, useRef } from 'react'

import { PageActive } from '../../hooks/pageActive'

export interface VideoPlayerProps {
  src: string
  poster?: string
  autoPlay?: boolean
  /** Frame size of the video, for its shape. */
  width?: number
  height?: number
  /** The playhead moved (for picking a cover). */
  onTime?: (seconds: number) => void
}

export function VideoPlayer({ src, poster, autoPlay, width = 1080, height = 1920, onTime }: VideoPlayerProps) {
  const ref = useRef<HTMLVideoElement | null>(null)
  const active = useContext(PageActive)
  useEffect(() => {
    if (!active) ref.current?.pause()
  }, [active])
  const size = height > width ? 'max-w-[280px]' : height === width ? 'max-w-[380px]' : 'max-w-[560px]'

  return (
    <div className={`relative mx-auto flex w-full ${size} overflow-hidden rounded-3xl border-4 border-zinc-800 bg-black shadow-[0_0_50px_rgba(0,0,0,0.8)]`}>
      <video
        ref={ref}
        className="h-auto w-full object-cover"
        style={{ aspectRatio: `${width} / ${height}` }}
        src={src}
        poster={poster}
        controls
        autoPlay={autoPlay}
        playsInline
        onTimeUpdate={(e) => onTime?.(e.currentTarget.currentTime)}
        onSeeked={(e) => onTime?.(e.currentTarget.currentTime)}
      />
    </div>
  )
}
