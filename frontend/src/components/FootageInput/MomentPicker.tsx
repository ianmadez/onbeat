import { useContext, useEffect, useRef, useState } from 'react'
import { ChevronRight, Star, X } from 'lucide-react'

import { PageActive } from '../../hooks/pageActive'
import { fmtTime } from '../../hooks/usePlayer'
import { addMoment } from '../../lib/project'
import { footageFileUrl, footageThumbUrl } from '../../services/api'
import type { AssetRef } from '../../types/timeline'
import { NavButton } from '../Wizard/StepShell'

/** Watch a clip and star the bits you like; the shots then come from those. */
export function MomentPicker({ asset, marks, onMarks }: { asset: AssetRef; marks: [number, number][]; onMarks: (marks: [number, number][]) => void }) {
  const ref = useRef<HTMLVideoElement | null>(null)
  const [open, setOpen] = useState(false)
  const [broken, setBroken] = useState(false)
  const active = useContext(PageActive)
  useEffect(() => {
    if (!active) ref.current?.pause()
  }, [active])

  return (
    <details className="group rounded-xl ring-1 ring-white/10 open:bg-white/[0.02]" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary className="flex cursor-pointer list-none items-center gap-2 px-4 py-3 text-sm text-zinc-300 hover:text-white">
        <ChevronRight size={16} className="shrink-0 transition-transform group-open:rotate-90" aria-hidden />
        <span className="truncate">{asset.filename}</span>
        <span className="ml-auto shrink-0 text-xs text-zinc-500">{marks.length ? `${marks.length} favourite ${marks.length === 1 ? 'moment' : 'moments'}` : 'Uses the whole clip'}</span>
      </summary>
      {open && (
        <div className="space-y-3 px-4 pb-4">
          {broken ? (
            <p className="text-sm text-amber-200">This clip can’t play here, so you can’t mark moments in it. It still works in your video.</p>
          ) : (
            <>
              <video
                ref={ref}
                src={footageFileUrl(asset.id)}
                poster={footageThumbUrl(asset.id)}
                controls
                muted
                playsInline
                preload="metadata"
                onError={() => setBroken(true)}
                className="max-h-72 w-full rounded-lg bg-black"
              />
              <div className="flex flex-wrap items-center gap-3">
                <NavButton variant="secondary" onClick={() => ref.current && onMarks(addMoment(marks, ref.current.currentTime, ref.current.duration || 0))}>
                  <Star size={14} aria-hidden /> Use this moment
                </NavButton>
                <p className="text-xs text-zinc-500">Press it whenever you see something you like. It keeps about 4 seconds.</p>
              </div>
            </>
          )}
          {marks.length > 0 && (
            <ul className="flex flex-wrap gap-2" aria-label="Favourite moments">
              {marks.map(([a, b]) => (
                <li key={a} className="flex items-center rounded-lg bg-white/[0.06] text-sm ring-1 ring-white/10">
                  <button
                    type="button"
                    className="px-3 py-1.5 font-mono text-xs tabular-nums text-zinc-200 hover:text-white"
                    onClick={() => {
                      if (ref.current) ref.current.currentTime = a
                    }}
                  >
                    {fmtTime(a)} to {fmtTime(b)}
                  </button>
                  <button type="button" aria-label={`Remove the moment at ${fmtTime(a)}`} onClick={() => onMarks(marks.filter((m) => m[0] !== a))} className="p-1.5 text-zinc-500 hover:text-red-300">
                    <X size={13} aria-hidden />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </details>
  )
}
