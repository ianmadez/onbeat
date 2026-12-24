import { ALargeSmall } from 'lucide-react'

import { useFonts } from '../../hooks/useFonts'
import type { WordOut } from '../../types/timeline'

/** Make the selected word big, or give it its own font. */
export function WordTools({ word, onChange }: { word: WordOut | null; onChange: (patch: Partial<WordOut>) => void }) {
  const { fonts } = useFonts()
  if (!word) return <p className="py-2 text-sm text-zinc-500">Click a word to fix it, make it big or change its font.</p>
  const known = !word.font || fonts.some((f) => f.family === word.font)
  return (
    <div className="flex flex-wrap items-center gap-3 text-sm" role="group" aria-label={`Settings for “${word.text}”`}>
      <span className="max-w-40 truncate text-white">“{word.text}”</span>
      <button
        type="button"
        aria-pressed={!!word.big}
        onClick={() => onChange({ big: !word.big })}
        className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 ${word.big ? 'bg-white text-ink' : 'text-zinc-300 ring-1 ring-white/15 hover:text-white'}`}
      >
        <ALargeSmall size={16} aria-hidden /> Make it big
      </button>
      <label className="flex items-center gap-2 text-zinc-400">
        Font
        <select
          value={word.font ?? ''}
          onChange={(e) => onChange({ font: e.target.value || null })}
          className="max-w-48 rounded-lg bg-ink px-3 py-1.5 text-white ring-1 ring-white/10 outline-none focus:ring-blue"
        >
          <option value="">Same as the rest</option>
          {!known && <option value={word.font!}>{word.font}</option>}
          {fonts.map((f) => (
            <option key={f.family} value={f.family} style={{ fontFamily: `"${f.family}"` }}>
              {f.family}
            </option>
          ))}
        </select>
      </label>
    </div>
  )
}
