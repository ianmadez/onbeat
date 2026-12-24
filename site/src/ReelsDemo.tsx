import { useState } from 'react'

import { PRESETS } from '@app/components/Lyric/presets'
import { ReelsFrame } from '@app/components/Lyric/ReelsFrame'

import { DemoVideo } from './DemoVideo'

/** The font each demo was exported in. */
const FONT_FOR: Record<string, string> = {
  'accent-build': 'Anton',
  'hero-word': 'Anton',
  'echo-stack': 'Bebas Neue',
  'confetti-type': 'Archivo Black',
  'grain-stamp': 'Archivo Black',
}

/** A phone playing one real export per look. Picking a look keeps it on repeat. */
export function ReelsDemo() {
  const [index, setIndex] = useState(0)
  const [picked, setPicked] = useState(false)

  const preset = PRESETS[index]!
  const font = FONT_FOR[preset.id] ?? 'Anton'

  return (
    <figure className="mx-auto w-full max-w-[340px]">
      <div className="rounded-[34px] bg-black p-2.5 shadow-[0_40px_80px_-30px_rgba(0,0,0,0.95)] ring-1 ring-white/15">
        <ReelsFrame className="rounded-[26px]" username="onbeat.demo" caption="made with Onbeat" audio="Demo · 92 BPM">
          <DemoVideo
            key={preset.id}
            look={preset.id}
            label={`Lyric video made in Onbeat with the ${preset.name} look`}
            loop={picked}
            onEnded={() => setIndex((i) => (i + 1) % PRESETS.length)}
          />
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
                setPicked(true)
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
