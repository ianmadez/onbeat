import type { LyricPreset } from '../../types/timeline'
import type { Looks } from '../../hooks/useLooks'
import type { Format } from '../../lib/project'
import { LookView } from './LookView'
import { PRESETS, type Palette } from './presets'

interface LyricStylePickerProps {
  value: LyricPreset
  onChange: (preset: LyricPreset) => void
  fontFamily: string
  words?: string[]
  looks: Looks
  palette: Palette
  format: Format
}

/** Every look on the artist's own words; behaves as a radio group (arrow keys move). */
export function LyricStylePicker({ value, onChange, fontFamily, words, looks, palette, format }: LyricStylePickerProps) {
  const move = (dir: 1 | -1, group: HTMLElement) => {
    const i = PRESETS.findIndex((p) => p.id === value)
    const n = (i + dir + PRESETS.length) % PRESETS.length
    onChange(PRESETS[n]!.id)
    group.querySelectorAll<HTMLButtonElement>('[role="radio"]')[n]?.focus() // focus follows selection
  }

  return (
    <div
      role="radiogroup"
      aria-label="Lyric style"
      className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5"
      onKeyDown={(e) => {
        const dir = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key] as 1 | -1 | undefined
        if (dir) {
          e.preventDefault()
          move(dir, e.currentTarget)
        }
      }}
    >
      {PRESETS.map((p) => {
        const active = p.id === value
        return (
          <button
            key={p.id}
            type="button"
            role="radio"
            aria-checked={active}
            tabIndex={active ? 0 : -1}
            onClick={() => onChange(p.id)}
            className={`group flex flex-col gap-2 rounded-xl p-2 text-left transition-colors ${
              active ? 'bg-white/[0.06] ring-2 ring-blue' : 'ring-1 ring-white/10 hover:bg-white/[0.03] hover:ring-white/25'
            }`}
          >
            <LookView preset={p.id} video={looks[p.id]} fontFamily={fontFamily} words={words} palette={palette} format={format} compact className="rounded-lg" />
            <span className={`px-1 text-sm font-medium ${active ? 'text-white' : 'text-zinc-400'}`} title={p.blurb}>
              {p.name}
            </span>
          </button>
        )
      })}
    </div>
  )
}
