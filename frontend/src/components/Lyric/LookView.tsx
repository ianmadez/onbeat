import type { LyricPreset } from '../../types/timeline'
import type { Format } from '../../lib/project'
import { LyricPreview } from './LyricPreview'
import type { Palette } from './presets'
import { RATIOS } from './ratios'

interface LookViewProps {
  preset: LyricPreset
  /** The real render, once there is one; the sketch shows until then. */
  video?: string
  fontFamily: string
  words?: string[]
  bpm?: number | null
  footage?: { poster: string; video: string } | null
  palette: Palette
  format: Format
  compact?: boolean
  className?: string
}

export function LookView({ video, preset, format, className = '', ...rest }: LookViewProps) {
  const ratio = RATIOS[format]
  if (!video) return <LyricPreview preset={preset} ratio={ratio} className={className} {...rest} />
  return (
    <video
      key={video}
      src={video}
      autoPlay
      muted
      loop
      playsInline
      aria-label={`Your lyrics in the ${preset} look`}
      className={`block w-full bg-ink-2 object-cover ${className}`}
      style={{ aspectRatio: ratio }}
    />
  )
}
