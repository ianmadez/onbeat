import { useEffect, useState } from 'react'

import { LyricPreview } from '@app/components/Lyric/LyricPreview'
import { PRESETS } from '@app/components/Lyric/presets'
import { ReelsFrame } from '@app/components/Lyric/ReelsFrame'

/** Each style shown in a font that suits it (all free Google Fonts). */
const FONT_FOR: Record<string, string> = {
  'accent-build': 'Archivo Black',
  'hero-word': 'Anton',
  'echo-stack': 'Bebas Neue',
  'confetti-type': 'Space Mono',
  'grain-stamp': 'Oswald',
}

const BPM = 145
const CYCLE_MS = 6500
const DEMO_WORDS = 'Turn it up loud we been waiting all night for the drop now the whole city singing it back'.split(' ')

const reducedMotion = () =>
  typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches

/**
 * Landing-page demo: a Reels-style phone cycling through every lyric style at
 * 145 BPM. Picking a style pauses the cycle for a while so it can be studied.
 */
export function ReelsDemo() {
  const [index, setIndex] = useState(0)
  const [pausedUntil, setPausedUntil] = useState(0)

  useEffect(() => {
    if (reducedMotion()) return
    const id = window.setInterval(() => {
      if (Date.now() < pausedUntil) return
      setIndex((i) => (i + 1) % PRESETS.length)
    }, CYCLE_MS)
    return () => window.clearInterval(id)
  }, [pausedUntil])

  const preset = PRESETS[index]!
  const font = FONT_FOR[preset.id] ?? 'Anton'

  return (
    <figure className="mx-auto w-full max-w-[340px]">
      <div className="rounded-[34px] bg-black p-2.5 shadow-[0_40px_80px_-30px_rgba(0,0,0,0.95)] ring-1 ring-white/15">
        <ReelsFrame className="rounded-[26px]" username="onbeat.demo" caption="made in 3 clicks with Onbeat" audio="Demo beat · 145 BPM">
          {/* key re-mounts so each style starts its phrase from the top */}
          <LyricPreview key={preset.id} preset={preset.id} fontFamily={font} words={DEMO_WORDS} bpm={BPM} />
        </ReelsFrame>
      </div>

      <figcaption className="mt-5">
        <div role="tablist" aria-label="Lyric styles" className="flex flex-wrap justify-center gap-1.5">
          {PRESETS.map((p, i) => (
            <button
              key={p.id}
              role="tab"
              type="button"
              aria-selected={i === index}
              onClick={() => {
                setIndex(i)
                setPausedUntil(Date.now() + 20_000)
              }}
              className={`rounded-full px-3 py-1 text-xs transition ${
                i === index ? 'bg-white text-ink' : 'text-zinc-400 ring-1 ring-white/15 hover:text-white'
              }`}
            >
              {p.name}
            </button>
          ))}
        </div>
        <p className="mt-3 text-center text-xs text-zinc-500" aria-live="polite">
          {preset.blurb} <span className="text-zinc-400">Set in {font}.</span>
        </p>
      </figcaption>
    </figure>
  )
}
