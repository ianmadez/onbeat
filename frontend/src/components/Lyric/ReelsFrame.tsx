import type { ReactNode } from 'react'

/**
 * Short-form video chrome (Reels-style) over a 9:16 preview, so artists see
 * their lyrics where they'll actually live: under the action rail and above
 * the caption. Generic icons drawn here; no platform logos or assets.
 *
 * Sizes are in container units, so it scales from thumbnail to hero.
 */

interface ReelsFrameProps {
  children: ReactNode
  username?: string
  caption?: string
  audio?: string
  className?: string
  /** Just the video, without the app around it (square and wide videos). */
  plain?: boolean
}

const stroke = { fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round' } as const

const Icon = {
  heart: (
    <path {...stroke} d="M12 20s-7-4.4-9.2-8.6C1.2 8.3 3 5 6.3 5c2 0 3.2 1.1 3.9 2.2h3.6C14.5 6.1 15.7 5 17.7 5 21 5 22.8 8.3 21.2 11.4 19 15.6 12 20 12 20z" />
  ),
  comment: <path {...stroke} d="M20.5 12a8.5 8.5 0 0 1-12.4 7.5L3.5 20.5l1-4.4A8.5 8.5 0 1 1 20.5 12z" />,
  repost: (
    <g {...stroke}>
      <path d="M4 10V8a3 3 0 0 1 3-3h11l-3-3M20 14v2a3 3 0 0 1-3 3H6l3 3" />
    </g>
  ),
  share: <path {...stroke} d="M21.5 3 10.2 14.3M21.5 3l-6.8 18-4.5-6.7L3.5 9.8 21.5 3z" />,
  more: (
    <g fill="currentColor">
      <circle cx="5" cy="12" r="1.7" />
      <circle cx="12" cy="12" r="1.7" />
      <circle cx="19" cy="12" r="1.7" />
    </g>
  ),
  camera: (
    <g {...stroke}>
      <rect x="3" y="6" width="18" height="14" rx="3" />
      <circle cx="12" cy="13" r="3.6" />
      <path d="M8.5 6 10 3.8h4L15.5 6" />
    </g>
  ),
  note: <path fill="currentColor" d="M9 18.5a2.5 2.5 0 1 1-1.5-2.3V5l10-2v12.5a2.5 2.5 0 1 1-1.5-2.3V7.3L9 8.7v9.8z" />,
}

function Action({ icon, count }: { icon: ReactNode; count?: string }) {
  return (
    <span className="flex flex-col items-center gap-[0.6cqw]">
      <svg viewBox="0 0 24 24" className="h-[7.6cqw] w-[7.6cqw] drop-shadow-[0_1px_2px_rgba(0,0,0,.5)]">
        {icon}
      </svg>
      {count && <span className="text-[3cqw] font-semibold leading-none">{count}</span>}
    </span>
  )
}

export function ReelsFrame({
  children,
  username = 'your.artist.name',
  caption = 'new single out friday, lyrics on every beat',
  audio = 'Original audio',
  className = '',
  plain = false,
}: ReelsFrameProps) {
  if (plain) return <div className={`lyric-frame relative overflow-hidden ${className}`}>{children}</div>
  return (
    <div className={`lyric-frame relative overflow-hidden ${className}`}>
      {children}

      {/* Chrome layer: never intercepts clicks on the preview's host page */}
      <div aria-hidden className="pointer-events-none absolute inset-0 text-white" style={{ fontFamily: 'Outfit, system-ui, sans-serif' }}>
        {/* readability scrims, like the real app */}
        <div className="absolute inset-x-0 top-0 h-[14%] bg-gradient-to-b from-black/45 to-transparent" />
        <div className="absolute inset-x-0 bottom-0 h-[30%] bg-gradient-to-t from-black/70 to-transparent" />

        {/* top bar */}
        <div className="absolute inset-x-[4.5%] top-[3.2%] flex items-center justify-between">
          <span className="text-[5.6cqw] font-bold tracking-tight">Reels</span>
          <svg viewBox="0 0 24 24" className="h-[7cqw] w-[7cqw]">
            {Icon.camera}
          </svg>
        </div>

        {/* right action rail */}
        <div className="absolute bottom-[5%] right-[3.5%] flex flex-col items-center gap-[4.2cqw]">
          <Action icon={Icon.heart} count="48.2K" />
          <Action icon={Icon.comment} count="1,204" />
          <Action icon={Icon.repost} count="3,917" />
          <Action icon={Icon.share} count="8,330" />
          <Action icon={Icon.more} />
          <span className="h-[7.6cqw] w-[7.6cqw] rounded-[1.6cqw] bg-gradient-to-br from-[#3d7bff] to-[#19c3ff] ring-[0.5cqw] ring-white" />
        </div>

        {/* creator, caption, audio */}
        <div className="absolute bottom-[4.5%] left-[4.5%] right-[20%] space-y-[2.2cqw]">
          <div className="flex items-center gap-[2.4cqw]">
            <span className="h-[8cqw] w-[8cqw] shrink-0 rounded-full bg-gradient-to-br from-[#e4ff4f] to-[#9b7bff] ring-[0.4cqw] ring-white/80" />
            <span className="truncate text-[3.8cqw] font-semibold">{username}</span>
            <span className="rounded-[1.6cqw] px-[2.4cqw] py-[0.7cqw] text-[3.2cqw] font-semibold ring-[0.3cqw] ring-white/80">Follow</span>
          </div>
          <p className="truncate text-[3.5cqw] leading-snug text-white/95">
            {caption} <span className="text-white/60">… more</span>
          </p>
          <div className="flex items-center gap-[1.6cqw] text-[3.2cqw] text-white/90">
            <svg viewBox="0 0 24 24" className="h-[3.6cqw] w-[3.6cqw] shrink-0">
              {Icon.note}
            </svg>
            <span className="truncate">
              {username} · {audio}
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}
