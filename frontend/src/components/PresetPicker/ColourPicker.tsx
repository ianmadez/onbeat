import { PALETTES, type Palette } from '../Lyric/presets'
import type { LyricPreset } from '../../types/timeline'

const PARTS = ['Text', 'Highlight', 'Outline'] as const
const FALLBACK: Palette = ['#ffffff', '#ffb43c', '#000000']

/** Ready palettes for the look, or pick each colour. */
export function ColourPicker({ preset, value, onChange }: { preset: LyricPreset; value: Palette; onChange: (palette: Palette) => void }) {
  const own = value.every((c) => !c)
  const same = (a: Palette) => a.every((c, i) => c.toLowerCase() === value[i]!.toLowerCase())
  const chip = (active: boolean) =>
    `inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm transition ${active ? 'bg-white text-ink' : 'text-zinc-300 ring-1 ring-white/15 hover:text-white hover:ring-white/30'}`

  return (
    <div className="space-y-4">
      <div role="radiogroup" aria-label="Colours" className="flex flex-wrap gap-2">
        <button type="button" role="radio" aria-checked={own} onClick={() => onChange(['', '', ''])} className={chip(own)}>
          The look’s own
        </button>
        {PALETTES[preset].map((p) => (
          <button key={p.name} type="button" role="radio" aria-checked={same(p.colors)} onClick={() => onChange(p.colors)} className={chip(same(p.colors))}>
            <span className="flex overflow-hidden rounded-full ring-1 ring-black/30" aria-hidden>
              {p.colors.filter(Boolean).map((c, i) => (
                <span key={i} className="h-4 w-4" style={{ background: c }} />
              ))}
            </span>
            {p.name}
          </button>
        ))}
      </div>
      <div className="flex flex-wrap gap-4">
        {PARTS.map((label, i) => (
          <label key={label} className="flex items-center gap-2 text-sm text-zinc-300">
            <input
              type="color"
              value={value[i] || FALLBACK[i]}
              onChange={(e) => onChange(value.map((c, j) => (j === i ? e.target.value : c)) as Palette)}
              className="h-8 w-10 cursor-pointer rounded bg-transparent"
            />
            {label}
            {!value[i] && <span className="text-xs text-zinc-500">(look’s own)</span>}
          </label>
        ))}
      </div>
    </div>
  )
}
