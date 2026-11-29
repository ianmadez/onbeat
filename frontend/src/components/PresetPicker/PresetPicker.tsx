import type { LyricPreset, TemplateInfo, TemplateParam } from '../../types/timeline'
import { FontBrowser } from '../Fonts/FontBrowser'
import { LyricPreview } from '../Lyric/LyricPreview'
import { LyricStylePicker } from '../Lyric/LyricStylePicker'
import { ReelsFrame } from '../Lyric/ReelsFrame'
import { NumField } from '../Wizard/fields'

export interface PresetPickerProps {
  templates: TemplateInfo[]
  loading: boolean
  value: string
  onSelect: (name: string) => void
  params: Record<string, unknown>
  onParams: (params: Record<string, unknown>) => void
  /** Real lyric words for the previews, when transcribed. */
  words?: string[]
  bpm?: number | null
}

/** Params with a dedicated control; everything else goes in "Fine-tune". */
const DEDICATED = new Set(['lyric_preset', 'font_family', 'accent_font', 'audio_start'])

function defaultParams(template: TemplateInfo): Record<string, unknown> {
  const out: Record<string, unknown> = {}
  for (const param of template.params) out[param.name] = param.default
  return out
}

function selectOptions(help: string): string[] {
  const match = /one of:\s*(.+)/.exec(help)
  if (!match) return []
  return match[1]!
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean)
}

const prettyName = (name: string) =>
  name.replace(/[_-]+/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())

export function PresetPicker(props: PresetPickerProps) {
  const template = props.templates.find((t) => t.name === props.value)
  const set = (name: string, v: unknown) => props.onParams({ ...props.params, [name]: v })
  const font = String(props.params['font_family'] || 'Arial')
  const preset = (props.params['lyric_preset'] as LyricPreset | undefined) ?? 'accent-build'
  const hasAccentFont = template?.params.some((p) => p.name === 'accent_font')
  const fineTune = template?.params.filter((p) => !DEDICATED.has(p.name)) ?? []

  return (
    <div className="space-y-10">
      {/* 1. Lyric style: the headline choice */}
      <section aria-labelledby="style-h" className="space-y-4">
        <header className="flex items-end justify-between gap-4">
          <div>
            <h3 id="style-h" className="text-xl text-white">Lyric style</h3>
            <p className="text-sm text-zinc-400">How the words move over your footage. Every style uses the font you pick below.</p>
          </div>
        </header>
        <LyricStylePicker value={preset} onChange={(p) => set('lyric_preset', p)} fontFamily={font} words={props.words} />
        {/* Big preview for screens without the side monitor */}
        <div className="mx-auto w-56 lg:hidden">
          <ReelsFrame className="rounded-xl ring-1 ring-white/10">
            <LyricPreview preset={preset} fontFamily={font} words={props.words} bpm={props.bpm} />
          </ReelsFrame>
        </div>
      </section>

      {/* 2. Font */}
      <section aria-labelledby="font-h" className="space-y-4">
        <h3 id="font-h" className="text-xl text-white">Font</h3>
        <FontBrowser label="Lyric font" value={font} onChange={(f) => set('font_family', f)} />
        {hasAccentFont && (
          <FontBrowser label="Accent font" value={String(props.params['accent_font'] || '')} onChange={(f) => set('accent_font', f)} />
        )}
      </section>

      {/* 3. Cut style (template) */}
      <section aria-labelledby="cut-h" className="space-y-4">
        <div>
          <h3 id="cut-h" className="text-xl text-white">Cut style</h3>
          <p className="text-sm text-zinc-400">How your clips are cut to the beat.</p>
        </div>
        {props.loading ? (
          <p className="text-sm text-zinc-500">Loading cut styles…</p>
        ) : (
          <div role="radiogroup" aria-label="Cut style" className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {props.templates.map((t, i) => {
              const active = t.name === props.value
              return (
                <button
                  key={t.name}
                  type="button"
                  role="radio"
                  aria-checked={active}
                  onClick={() => {
                    props.onSelect(t.name)
                    // keep the artist's style + font choices across templates
                    props.onParams({
                      ...defaultParams(t),
                      lyric_preset: preset,
                      font_family: props.params['font_family'] ?? defaultParams(t)['font_family'],
                    })
                  }}
                  className={`flex items-start gap-3 rounded-xl p-3 text-left transition-colors ${
                    active ? 'bg-white/[0.06] ring-2 ring-blue' : 'ring-1 ring-white/10 hover:ring-white/25'
                  }`}
                >
                  <span className="font-mono text-xs text-zinc-500 tabular-nums">{String(i + 1).padStart(2, '0')}</span>
                  <span>
                    <span className="block font-semibold text-white">{prettyName(t.name)}</span>
                    <span className="mt-0.5 block text-xs leading-snug text-zinc-400">{t.description}</span>
                  </span>
                </button>
              )
            })}
          </div>
        )}
      </section>

      {/* 4. Fine-tune */}
      {fineTune.length > 0 && (
        <details className="group rounded-xl ring-1 ring-white/10 open:bg-white/[0.02]">
          <summary className="cursor-pointer list-none px-4 py-3 text-sm text-zinc-300 hover:text-white">
            <span className="mr-2 inline-block transition-transform group-open:rotate-90">›</span>
            Fine-tune {prettyName(props.value)}
          </summary>
          <div className="grid gap-4 px-4 pb-4 sm:grid-cols-2">
            {fineTune.map((p) => (
              <ParamField key={p.name} param={p} value={props.params[p.name] ?? p.default} onChange={(v) => set(p.name, v)} />
            ))}
          </div>
        </details>
      )}
    </div>
  )
}

function ParamField({ param, value, onChange }: { param: TemplateParam; value: unknown; onChange: (v: unknown) => void }) {
  if (param.type === 'select') {
    return (
      <label className="flex flex-col gap-1.5">
        <span className="label">{param.label}</span>
        <select
          className="rounded-lg bg-ink px-3 py-2 text-sm text-white ring-1 ring-white/10 outline-none focus:ring-blue"
          value={String(value)}
          onChange={(e) => onChange(e.target.value)}
        >
          {selectOptions(param.help).map((opt) => (
            <option key={opt} value={opt}>
              {prettyName(opt)}
            </option>
          ))}
        </select>
      </label>
    )
  }
  if (param.name === 'font_size' || param.name === 'base_font_size') {
    return (
      <label className="flex flex-col gap-1.5 sm:col-span-2">
        <span className="flex justify-between">
          <span className="label">Text size</span>
          <span className="font-mono text-xs text-zinc-300">{Number(value)}</span>
        </span>
        <input
          type="range"
          min={60}
          max={200}
          step={2}
          value={Number(value)}
          onChange={(e) => onChange(Number(e.target.value))}
          className="w-full accent-[var(--color-blue)]"
        />
        <span className="text-xs text-zinc-500">Lyric styles size text to the frame; this nudges it smaller or bigger.</span>
      </label>
    )
  }
  return (
    <NumField
      label={param.label}
      value={typeof value === 'number' ? value : Number(value ?? 0)}
      step={param.type === 'integer' ? 1 : 0.1}
      onChange={onChange}
    />
  )
}
