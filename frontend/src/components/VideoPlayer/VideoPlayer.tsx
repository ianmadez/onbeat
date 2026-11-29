export interface VideoPlayerProps {
  src: string
  poster?: string
}

export function VideoPlayer({ src, poster }: VideoPlayerProps) {
  return (
    <div className="relative mx-auto flex max-w-[280px] overflow-hidden rounded-3xl border-4 border-zinc-800 bg-black shadow-[0_0_50px_rgba(0,0,0,0.8)]">
      <video
        className="aspect-[9/16] h-auto w-full object-cover"
        src={src}
        poster={poster}
        controls
        playsInline
      />
    </div>
  )
}