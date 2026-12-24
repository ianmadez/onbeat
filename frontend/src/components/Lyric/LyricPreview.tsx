import { useEffect, useMemo, useState, type CSSProperties } from 'react'

import type { LyricPreset } from '../../types/timeline'
import type { Palette } from './presets'
import { firstHalfShare, splitCompound } from './syllables'

/**
 * Live 9:16 approximation of a lyric preset.
 *
 * The real look is rendered by libass at export (backend
 * `services/compiler/lyric_presets.py`); this mirrors its layout, colours and
 * rhythm in CSS so artists can pick a style and font at a glance. Sizes use
 * container units (cqw), so the same markup works as a thumbnail or a monitor.
 */


const LIME = '#E4FF4F'
const VIOLET = '#9B7BFF'
const GOLD = '#FFB43C'
const PASTELS = ['#9FF5D0', '#FFE38A', '#B7A6FF', '#FF9FB0', '#8FD3FF', '#F2F2F2']

/** Sample line (JID "Lauder" chorus) with its flow at 92 BPM, 4/4. */
/**
 * Demo lyrics: one entry per line, shown one line at a time.
 * `rhythm` = each word's length in 16th notes; leave it out and every word
 * gets an 8th note (2). Add as many lines as you like.
 */
const SAMPLE_LINES: { text: string; rhythm?: number[] }[] = [
  { text: 'Okay, I told motherfuckers I was sick as a bitch', rhythm: [3, 1, 2, 4, 1, 1, 2, 1, 1, 4] },
]
const SAMPLE_BPM = 92

/** Deterministic 0..1 per index, so jitter doesn't shuffle on re-render. */
const seeded = (i: number) => {
  const x = Math.sin(i * 12.9898 + 78.233) * 43758.5453
  return x - Math.floor(x)
}

const isHeld = (w: string) => w.replace(/[^\p{L}\p{N}]/gu, '').length >= 6

function phrasesOf(words: string[], size = 6): string[][] {
  const out: string[][] = []
  for (let i = 0; i < words.length; i += size) out.push(words.slice(i, i + size))
  return out.filter((p) => p.length > 0)
}

const outline = (w: string, colour: string): CSSProperties => ({
  WebkitTextStroke: `${w} ${colour}`,
  paintOrder: 'stroke fill',
})

interface LyricPreviewProps {
  preset: LyricPreset
  fontFamily: string
  /** Real lyrics when available; falls back to a sample line. */
  words?: string[]
  bpm?: number | null
  /** Per-word lengths in 16th notes; with `bpm` the words land on the flow. */
  rhythm?: number[]
  /** Thumbnails can run slower and skip the beat pulse. */
  compact?: boolean
  /** Centre every style vertically (demo / showcase use). */
  centered?: boolean
  /** A chosen clip to play behind the lyrics. */
  footage?: { poster: string; video: string } | null
  className?: string
  /** The artist's colours; '' keeps the look's own. */
  palette?: Palette
  /** Width over height, as in the CSS `aspect-ratio` property. */
  ratio?: string
}

/**
 * Frame schedule: for every tick, which phrase and word is on screen.
 * Timed (rhythm + bpm): one tick = one 16th note, words take their rhythm
 * length, phrases flow straight into each other and the loop pads to a whole
 * bar. Untimed: one tick per word, two-tick hold after each phrase.
 */
type Frame = [phrase: number, word: number, half: 0 | 1]

function schedule(phrases: string[][], rhythm: number[] | null): Frame[] {
  const frames: Frame[] = []
  let g = 0
  phrases.forEach((phrase, pi) => {
    phrase.forEach((word, k) => {
      const len = rhythm ? Math.max(1, rhythm[g % rhythm.length]!) : 1
      const parts = splitCompound(word)
      if (parts) {
        // "mother" then "fuckers": first half takes its syllable share of the word
        const first = rhythm ? Math.max(1, Math.min(len - 1, Math.round(len * firstHalfShare(parts)))) : 1
        const second = rhythm ? Math.max(1, len - first) : 1
        for (let i = 0; i < first; i++) frames.push([pi, k, 0])
        for (let i = 0; i < second; i++) frames.push([pi, k, 1])
      } else {
        for (let i = 0; i < len; i++) frames.push([pi, k, 1])
      }
      g++
    })
    if (!rhythm) frames.push([pi, phrase.length - 1, 1], [pi, phrase.length - 1, 1])
  })
  if (rhythm && frames.length) {
    const last = frames[frames.length - 1]!
    const target = Math.max(frames.length + 4, Math.ceil(frames.length / 16) * 16)
    while (frames.length < target) frames.push(last) // hold the full line to the bar line
  }
  return frames.length ? frames : [[0, 0, 1]]
}

/**
 * A word as it appears right now. For a split word on its first half, the
 * second half is laid out but invisible (no reflow), then pops in.
 */
function Word({ text, live, half, upper, popKey }: { text: string; live: boolean; half: 0 | 1; upper?: boolean; popKey: string }) {
  const shown = upper ? text.toUpperCase() : text
  const parts = live ? splitCompound(shown) : null
  if (!parts) return <>{shown}</>
  return (
    <>
      {parts[0]}
      <span
        key={`${popKey}-${half}`}
        style={half === 0 ? { opacity: 0 } : { display: 'inline-block', animation: 'word-pop 120ms ease-out' }}
      >
        {parts[1]}
      </span>
    </>
  )
}

export function LyricPreview({ preset, fontFamily, words, bpm, rhythm, compact, centered, footage, className = '', palette, ratio = '9 / 16' }: LyricPreviewProps) {
  const [text = '', highlight = '', edge = ''] = palette ?? []
  const lime = text || LIME
  const violet = highlight || VIOLET
  const pastels = text || highlight ? [text, highlight].filter(Boolean) : PASTELS
  // Square and wide videos keep the lyrics in a column in the middle, like the export.
  const column = { '9 / 16': 100, '1 / 1': 80, '16 / 9': 45 }[ratio] ?? 100
  // `translate` is separate from `transform`, so it composes with a preset's tilt
  const mid: CSSProperties = centered ? { top: '50%', translate: '0 -50%' } : {}
  const usingSample = !(words && words.length >= 3)
  // The sample line always plays with its own flow; real lyrics use the song's BPM.
  const flow = rhythm ?? (usingSample ? SAMPLE_LINES.flatMap((l) => l.rhythm ?? l.text.split(' ').map(() => 2)) : null)
  const tempo = bpm && bpm > 40 ? bpm : usingSample ? SAMPLE_BPM : null
  const timed = !!flow && !!tempo

  const phrases = useMemo(() => {
    if (usingSample) return SAMPLE_LINES.map((l) => l.text.split(' ')) // one line = one phrase
    return phrasesOf(words!.slice(0, 36), preset === 'confetti-type' ? 10 : 6)
  }, [words, usingSample, preset])

  const frames = useMemo(() => schedule(phrases, timed ? flow : null), [phrases, timed, flow])

  const [tick, setTick] = useState(0)
  const tickMs = timed ? 60000 / tempo! / 4 : compact ? 520 : 430
  useEffect(() => {
    const id = window.setInterval(() => setTick((t) => t + 1), tickMs)
    return () => window.clearInterval(id)
  }, [tickMs])

  const [pi, k, half] = frames[tick % frames.length]!
  const phrase = phrases[pi] ?? []
  const shown = phrase.slice(0, k + 1)
  const current = phrase[k] ?? ''

  const beatSeconds = tempo ? 60 / tempo : 0.5
  const family = `"${fontFamily}", 'Outfit', sans-serif`

  return (
    <div
      className={`lyric-frame relative w-full overflow-hidden bg-ink-2 ${className}`}
      style={{ aspectRatio: ratio }}
      aria-label={`Preview of the ${preset} lyric style`}
      role="img"
    >
      {/* Stand-in for footage: a dim, slow-moving frame so text reads as "over video". */}
      <div
        className="absolute inset-0"
        style={{
          background:
            'radial-gradient(120% 70% at 30% 20%, #2a2f3d 0%, transparent 60%), radial-gradient(90% 60% at 80% 85%, #1d2433 0%, transparent 65%), #0d0e12',
          animation: compact ? undefined : `beat ${beatSeconds}s ease-out infinite`,
        }}
      />
      {footage && (
        <div key={footage.video} className="absolute inset-0" style={{ animation: compact ? undefined : `beat ${beatSeconds}s ease-out infinite` }}>
          <img src={footage.poster} alt="" className="absolute inset-0 h-full w-full object-cover" onError={(e) => (e.currentTarget.style.display = 'none')} />
          <video src={footage.video} autoPlay muted loop playsInline className="absolute inset-0 h-full w-full object-cover" onError={(e) => (e.currentTarget.style.display = 'none')} />
        </div>
      )}
      <div
        className={column === 100 ? 'absolute inset-0' : 'lyric-frame absolute inset-y-0'}
        style={{
          ...(column === 100 ? {} : { left: `${(100 - column) / 2}%`, width: `${column}%` }),
          fontFamily: family,
          // timed previews punch on the bar: hard on 1, lighter on 2-4
          animation: timed && !compact ? `bar-punch ${beatSeconds * 4}s linear infinite` : undefined,
        }}
      >
        {preset === 'accent-build' && (
          <div className="absolute inset-x-[8%] top-[13%] flex flex-wrap justify-center gap-x-[0.28em] leading-[1.25]" style={{ fontSize: '8.4cqw', fontWeight: 600, ...mid }}>
            {shown.map((w, i) => (
              <span
                key={`${pi}-${i}`}
                style={{ color: i === k ? highlight || GOLD : text || '#fff', ...outline('0.55cqw', edge || '#000'), animation: i === k ? 'word-pop 140ms ease-out' : undefined, display: 'inline-block', transform: `translateY(${(seeded(i) - 0.5) * 0.6}cqw)` }}
              >
                <Word text={w} live={i === k} half={half} popKey={`${pi}-${i}`} />
              </span>
            ))}
          </div>
        )}

        {(preset === 'hero-word' || preset === 'echo-stack') &&
          (isHeld(current) ? (
            <HeroOrEcho preset={preset} word={current} half={half} phraseSoFar={shown.join(' ')} pi={pi} k={k} lime={lime} violet={violet} />
          ) : (
            <div
              className="absolute left-[9%] right-[8%] top-[30%] flex flex-wrap gap-x-[0.25em] uppercase leading-[1.02]"
              style={{
                ...mid,
                justifyContent: centered ? 'center' : undefined,
                fontSize: '11cqw',
                fontWeight: 800,
                transform: preset === 'hero-word' ? `rotate(${-(3 + seeded(pi) * 5)}deg) skewX(-4deg)` : undefined,
                fontStyle: pi % 2 ? 'italic' : 'normal',
              }}
            >
              {shown.map((w, i) => (
                <span key={`${pi}-${i}`} style={{ color: i === k && preset === 'hero-word' ? violet : lime, animation: i === k ? 'word-stamp 120ms ease-out' : undefined }}>
                  <Word text={w} live={i === k} half={half} popKey={`${pi}-${i}`} />
                </span>
              ))}
            </div>
          ))}
        {preset === 'echo-stack' && (
          <div className="absolute inset-x-[6%] bottom-[18%] text-center font-semibold italic uppercase" style={{ fontSize: '4.6cqw', color: lime }}>
            {shown.join(' ')}
          </div>
        )}

        {preset === 'confetti-type' && (
          <div className="absolute inset-x-[7%] top-[22%] flex flex-wrap justify-center gap-x-[0.32em] leading-[1.3]" style={{ fontSize: '7.6cqw', fontWeight: 800, ...mid }}>
            {shown.map((w, i) => (
              <span
                key={`${pi}-${i}`}
                style={{
                  color: pastels[Math.floor(seeded(i * 7 + pi) * pastels.length)],
                  ...outline('0.8cqw', edge || '#000'),
                  textShadow: '0.6cqw 0.6cqw 0 rgba(0,0,0,.45)',
                  transform: `translateY(${(seeded(i + 3) - 0.5) * 1.2}cqw)`,
                  display: 'inline-block',
                  textDecoration: i === k && w.length >= 4 ? 'underline' : undefined,
                  textUnderlineOffset: '0.18em',
                  animation: i === k ? 'word-stamp 100ms ease-out' : undefined,
                }}
              >
                <Word text={w} live={i === k} half={half} popKey={`${pi}-${i}`} />
              </span>
            ))}
          </div>
        )}

        {preset === 'grain-stamp' && (
          <div className="absolute left-[8%] right-[10%] top-[42%] flex flex-wrap items-baseline gap-x-[0.3em] uppercase" style={{ color: text || '#fff', fontSize: '6.2cqw', ...mid, justifyContent: centered ? 'center' : undefined }}>
            {shown.map((w, i) => (
              <span
                key={`${pi}-${i}`}
                style={{
                  color: isHeld(w) && highlight ? highlight : undefined,
                  fontSize: isHeld(w) ? '1.3em' : undefined,
                  fontWeight: isHeld(w) ? 800 : 500,
                  animation: i === k ? 'word-stamp 160ms ease-out' : undefined,
                  textShadow: '0 0.3cqw 0.6cqw rgba(0,0,0,.5)',
                }}
              >
                <Word text={w} live={i === k} half={half} popKey={`${pi}-${i}`} />
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

function HeroOrEcho(props: { preset: LyricPreset; word: string; half: 0 | 1; phraseSoFar: string; pi: number; k: number; lime: string; violet: string }) {
  const { word } = props
  const text = word.toUpperCase()
  // Fit ~82% of the frame width; heavy grotesks run ~0.62em per glyph.
  const size = Math.min(26, 82 / Math.max(1, text.length * 0.62))
  if (props.preset === 'echo-stack') {
    return (
      <div className="absolute inset-x-0 top-[26%] flex flex-col items-center" style={{ fontSize: `${Math.min(size, 15)}cqw`, fontWeight: 800, lineHeight: 0.62 }}>
        {[4, 3, 2, 1, 0].map((i) => (
          <span
            key={`${props.pi}-${props.k}-${i}`}
            style={{
              color: i % 2 === 0 ? props.lime : props.violet,
              opacity: 1 - i * 0.19,
              transform: `scaleY(${1 - i * 0.09})`,
              animation: `word-stamp 140ms ease-out ${i * 40}ms both`,
            }}
          >
            <Word text={word} upper live half={props.half} popKey={`${props.pi}-${props.k}-${i}`} />
          </span>
        ))}
      </div>
    )
  }
  return (
    <>
      <div className="absolute inset-x-0 top-[34%] text-center" style={{ fontSize: `${size}cqw`, fontWeight: 800, lineHeight: 1, color: props.lime, animation: 'hero-in 180ms steps(3) both' }} key={`${props.pi}-${props.k}`}>
        <Word text={word} upper live half={props.half} popKey={`${props.pi}-${props.k}`} />
      </div>
      <div className="absolute inset-x-[8%] top-[52%] text-center font-semibold uppercase" style={{ fontSize: '3.8cqw', color: props.violet }}>
        {props.phraseSoFar}
      </div>
      <div
        className="absolute left-[5%] top-1/2 origin-left whitespace-nowrap font-semibold uppercase"
        style={{ fontSize: '3.2cqw', color: props.violet, transform: 'rotate(-90deg) translateX(-50%)' }}
      >
        {props.phraseSoFar}
      </div>
    </>
  )
}
