import type { LyricPreset, TemplateInfo, TemplateParam } from '../../types/timeline'
import { FontBrowser } from '../Fonts/FontBrowser'
import type { Looks } from '../../hooks/useLooks'
import type { Extras, Format } from '../../lib/project'
import { LookView } from '../Lyric/LookView'
import { LyricStylePicker } from '../Lyric/LyricStylePicker'
import { ReelsFrame } from '../Lyric/ReelsFrame'
import { ChevronRight } from 'lucide-react'

import { PRESETS } from '../Lyric/presets'
import { ColourPicker } from './ColourPicker'
import { NumField, Spinner } from '../Wizard/fields'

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
  footage?: { poster: string; video: string } | null
  /** Real renders of the looks, as they come in. */
  looks: Looks
  looksWorking: boolean
  extras: Extras
  onExtras: (patch: Partial<Extras>) => void
}

const SHAPES: { id: Format; label: string; hint: string }[] = [
  { id: '9:16', label: 'Tall', hint: 'Reels, TikTok, Shorts' },
  { id: '1:1', label: 'Square', hint: 'Feed posts' },
  { id: '16:9', label: 'Wide', hint: 'YouTube' },
]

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

/** Main choices, always visible. The rest sits under "More settings". */
const MAIN = ['transition', 'beat_effect', 'cuts', 'position']

const LABELS: Record<string, string> = {
  'cuts:auto': 'Automatic (on the hardest hits)',
  'cuts:every_beat': 'Every beat',
  'cuts:every_2_beats': 'Every 2 beats',
  'cuts:every_4_beats': 'Every 4 beats',
  'cuts:every_8_beats': 'Every 8 beats',
  'transition:mix': 'Mix it up',
  'transition:none': 'None, hard cuts',
  'transition:whip': 'Whip pans',
  'transition:turn': 'Turns',
  'transition:zoom': 'Zoom through',
  'transition:slide': 'Slides',
  'beat_effect:punch': 'Punch in',
  'beat_effect:tilt': 'Tilt',
  'beat_effect:shake': 'Shake',
  'beat_effect:none': 'Keep it still',
  'position:auto': 'Where the look puts them',
  'position:top_header': 'Top',
  'position:center': 'Middle',
  'position:lower_third': 'Lower',
}

const prettyName = (name: string) =>
  name.replace(/[_-]+/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())

export function PresetPicker(props: PresetPickerProps) {
  const template = props.templates.find((t) => t.name === props.value)
  const set = (name: string, v: unknown) => props.onParams({ ...props.params, [name]: v })
  const font = String(props.params['font_family'] || 'Arial')
  const preset = (props.params['lyric_preset'] as LyricPreset | undefined) ?? 'accent-build'
  const hasAccentFont = template?.params.some((p) => p.name === 'accent_font')
  const main = MAIN.flatMap((name) => template?.params.find((p) => p.name === name) ?? [])
  const fineTune = template?.params.filter((p) => !DEDICATED.has(p.name) && !MAIN.includes(p.name)) ?? []

  const presetInfo = PRESETS.find((p) => p.id === preset)
  const cutInfo = template?.description

  return (
    <div className="space-y-9">
      {/* Look */}
      <section aria-labelledby="style-h" className="space-y-3">
        <h3 id="style-h" className="text-xl text-white">
          Look
        </h3>
        <LyricStylePicker value={preset} onChange={(p) => set('lyric_preset', p)} fontFamily={font} words={props.words} looks={props.looks} palette={props.extras.palette} format={props.extras.format} />
        {props.looksWorking && (
          <p className="flex items-center gap-2 text-xs text-zinc-500" aria-live="polite">
            <Spinner /> Trying each look on your lyrics and footage…
          </p>
        )}
        {presetInfo && (
          <p className="text-sm text-zinc-400">
            <span className="text-white">{presetInfo.name}:</span> {presetInfo.blurb}
          </p>
        )}
        {/* Big preview for screens without the side phone */}
        <div className="mx-auto w-56 xl:hidden">
          <ReelsFrame className="rounded-xl ring-1 ring-white/10" plain={props.extras.format !== '9:16'}>
            <LookView preset={preset} video={props.looks[preset]} fontFamily={font} words={props.words} bpm={props.bpm} footage={props.footage} palette={props.extras.palette} format={props.extras.format} />
          </ReelsFrame>
        </div>
      </section>

      {/* Shape */}
      <section aria-labelledby="shape-h" className="space-y-3">
        <h3 id="shape-h" className="text-xl text-white">
          Shape
        </h3>
        <div role="radiogroup" aria-labelledby="shape-h" className="flex flex-wrap gap-2">
          {SHAPES.map((s) => {
            const active = props.extras.format === s.id
            return (
              <button
                key={s.id}
                type="button"
                role="radio"
                aria-checked={active}
                onClick={() => props.onExtras({ format: s.id })}
                className={`flex items-center gap-3 rounded-lg px-3.5 py-2 text-left text-sm transition ${active ? 'bg-white text-ink' : 'text-zinc-300 ring-1 ring-white/15 hover:text-white hover:ring-white/30'}`}
              >
                <span aria-hidden className="rounded-sm border-2 border-current" style={{ height: s.id === '16:9' ? 14 : 22, aspectRatio: s.id.replace(':', ' / ') }} />
                <span>
                  {s.label} <span className={active ? 'text-ink/60' : 'text-zinc-500'}>{s.id}</span>
                  <span className={`block text-xs ${active ? 'text-ink/60' : 'text-zinc-500'}`}>{s.hint}</span>
                </span>
              </button>
            )
          })}
        </div>
      </section>

      {/* Colours */}
      <section aria-labelledby="colour-h" className="space-y-3">
        <h3 id="colour-h" className="text-xl text-white">
          Colours
        </h3>
        <ColourPicker preset={preset} value={props.extras.palette} onChange={(palette) => props.onExtras({ palette })} />
      </section>

      {/* Font */}
      <section aria-labelledby="font-h" className="space-y-3">
        <h3 id="font-h" className="text-xl text-white">
          Font
        </h3>
        <FontBrowser label="Lyric font" value={font} onChange={(f) => set('font_family', f)} />
        {hasAccentFont && (
          <div className="space-y-2 pt-2">
            <h4 className="text-sm text-zinc-300">Second font (for highlighted words)</h4>
            <FontBrowser label="Accent font" value={String(props.params['accent_font'] || '')} onChange={(f) => set('accent_font', f)} />
          </div>
        )}
      </section>

      {/* Cuts */}
      <section aria-labelledby="cut-h" className="space-y-3">
        <h3 id="cut-h" className="text-xl text-white">
          Cuts
        </h3>
        {props.loading ? (
          <p className="flex items-center gap-2 text-sm text-zinc-400">
            <Spinner /> Loading…
          </p>
        ) : (
          <div role="radiogroup" aria-label="Cut style" className="flex flex-wrap gap-2">
            {props.templates.map((t) => {
              const active = t.name === props.value
              return (
                <button
                  key={t.name}
                  type="button"
                  role="radio"
                  aria-checked={active}
                  title={t.description}
                  onClick={() => {
                    props.onSelect(t.name)
                    // Everything the artist changed carries over to the new cut style.
                    const next = defaultParams(t)
                    const old = template ? defaultParams(template) : {}
                    for (const name of Object.keys(next)) {
                      if (name in old && props.params[name] !== undefined && props.params[name] !== old[name]) next[name] = props.params[name]
                    }
                    props.onParams(next)
                  }}
                  className={`rounded-lg px-3.5 py-2 text-sm transition ${active ? 'bg-white text-ink' : 'text-zinc-300 ring-1 ring-white/15 hover:text-white hover:ring-white/30'}`}
                >
                  {prettyName(t.name)}
                </button>
              )
            })}
          </div>
        )}
        {cutInfo && <p className="text-sm text-zinc-400">{cutInfo}</p>}
        {main.length > 0 && (
          <div className="grid gap-4 pt-2 sm:grid-cols-2">
            {main.map((p) => (
              <ParamField key={p.name} param={p} value={props.params[p.name] ?? p.default} onChange={(v) => set(p.name, v)} />
            ))}
          </div>
        )}
      </section>

      {/* More settings */}
      {fineTune.length > 0 && (
        <details className="group rounded-xl ring-1 ring-white/10 open:bg-white/[0.02]">
          <summary className="flex cursor-pointer list-none items-center gap-2 px-4 py-3 text-sm text-zinc-300 hover:text-white">
            <ChevronRight size={16} className="transition-transform group-open:rotate-90" aria-hidden />
            More settings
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
              {LABELS[`${param.name}:${opt}`] ?? prettyName(opt)}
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
