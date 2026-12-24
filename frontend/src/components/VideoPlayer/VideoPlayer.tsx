import { useContext, useEffect, useRef } from 'react'

import { PageActive } from '../../hooks/pageActive'

export interface VideoPlayerProps {
  src: string
  poster?: string
  autoPlay?: boolean
}

export function VideoPlayer({ src, poster, autoPlay }: VideoPlayerProps) {
  const ref = useRef<HTMLVideoElement | null>(null)
  const active = useContext(PageActive)
  useEffect(() => {
    if (!active) ref.current?.pause()
  }, [active])

  return (
    <div className="relative mx-auto flex max-w-[280px] overflow-hidden rounded-3xl border-4 border-zinc-800 bg-black shadow-[0_0_50px_rgba(0,0,0,0.8)]">
      <video
        ref={ref}
        className="aspect-[9/16] h-auto w-full object-cover"
        src={src}
        poster={poster}
        controls
        autoPlay={autoPlay}
        playsInline
      />
    </div>
  )
}
