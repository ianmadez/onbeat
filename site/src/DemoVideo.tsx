import { useEffect, useRef } from 'react'

/** A real Onbeat export. Plays only while it's on screen, and not at all if the visitor asked for less motion. */
export function DemoVideo({ look, label, loop = true, onEnded, className = '' }: { look: string; label: string; loop?: boolean; onEnded?: () => void; className?: string }) {
  const ref = useRef<HTMLVideoElement>(null)

  useEffect(() => {
    const video = ref.current
    if (!video || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const seen = new IntersectionObserver(([entry]) => {
      if (entry?.isIntersecting) void video.play().catch(() => {})
      else video.pause()
    }, { threshold: 0.25 })
    seen.observe(video)
    return () => seen.disconnect()
  }, [])

  return (
    <video
      ref={ref}
      src={`/demo/${look}.mp4`}
      poster={`/demo/${look}.webp`}
      width={540}
      height={960}
      muted
      playsInline
      preload="none"
      loop={loop}
      onEnded={onEnded}
      aria-label={label}
      className={`block aspect-[9/16] h-auto w-full bg-ink-2 object-cover ${className}`}
    />
  )
}
