import type { TemplateInfo } from '../../types/timeline'
import { NumField } from '../Wizard/fields'

export interface PresetPickerProps {
  templates: TemplateInfo[]
  loading: boolean
  value: string
  onSelect: (name: string) => void
  params: Record<string, unknown>
  onParams: (params: Record<string, unknown>) => void
}

function defaultParams(template: TemplateInfo): Record<string, unknown> {
  const out: Record<string, unknown> = {}
  for (const param of template.params) out[param.name] = param.default
  return out
}

function selectOptions(help: string): string[] {
  const match = /one of:\s*(.+)/.exec(help)
  if (!match) return []
  return match[1]
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean)
}

export function PresetPicker(props: PresetPickerProps) {
  const template = props.templates.find((t) => t.name === props.value)
  const currentFont = String(props.params['font_family'] || 'Arial')
  const currentAccentFont = String(props.params['accent_font'] || 'Arial')
  const currentFontSize = Number(props.params['font_size'] || props.params['base_font_size'] || 130)
  const currentPosition = String(props.params['position'] || 'center')

  // Proportional scale factor for 200px width preview against 1080px canvas
  const previewScale = 200 / 1080
  const scaledFontSize = Math.max(12, Math.round(currentFontSize * previewScale))

  return (
    <div className="space-y-6">
      {/* Template Cards Grid */}
      {props.loading ? (
        <div className="py-8 text-center font-mono text-xs text-zinc-500 animate-pulse">
          Loading templates…
        </div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-3">
          {props.templates.map((t) => {
            const active = t.name === props.value
            return (
              <div
                key={t.name}
                onClick={() => {
                  props.onSelect(t.name)
                  props.onParams(defaultParams(t))
                }}
                className={`group relative cursor-pointer overflow-hidden rounded-2xl border p-4 transition-all duration-300 ${
                  active
                    ? 'border-fuchsia-500/60 bg-gradient-to-br from-fuchsia-500/15 via-purple-500/5 to-transparent shadow-[0_0_20px_rgba(217,70,239,0.25)]'
                    : 'border-white/10 bg-black/40 hover:border-white/20 hover:bg-white/[0.02]'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-[10px] font-bold uppercase tracking-wider text-fuchsia-400">
                    Preset
                  </span>
                  {active && (
                    <span className="h-2 w-2 rounded-full bg-fuchsia-400 shadow-[0_0_8px_#d946ef]" />
                  )}
                </div>

                <div className="mt-2 font-display text-base font-bold text-white group-hover:text-fuchsia-300 transition-colors">
                  {t.name.replace('_', ' ').toUpperCase()}
                </div>

                <p className="mt-1 text-xs text-zinc-400 line-clamp-2 leading-relaxed">
                  {t.description}
                </p>
              </div>
            )
          })}
        </div>
      )}

      {/* Parameters & Live 9:16 Canvas Cue */}
      {template && (
        <div className="rounded-2xl border border-white/10 bg-black/60 p-6 backdrop-blur-md">
          <div className="mb-5 flex items-center justify-between border-b border-white/5 pb-3">
            <span className="font-mono text-xs font-bold uppercase tracking-wider text-zinc-300">
              {template.name.replace('_', ' ').toUpperCase()} PARAMETERS
            </span>
            <span className="font-mono text-[11px] text-zinc-500">Live 9:16 Typography Cue</span>
          </div>

          <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
            {/* Form Fields */}
            <div className="space-y-4 lg:col-span-7">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                {template.params.map((param) => {
                  const value = props.params[param.name] ?? param.default

                  if (param.name === 'font_size' || param.name === 'base_font_size') {
                    return (
                      <div key={param.name} className="flex flex-col gap-1.5 sm:col-span-2">
                        <div className="flex items-center justify-between">
                          <label className="font-mono text-xs font-semibold text-zinc-300">
                            {param.label}
                          </label>
                          <span className="font-mono text-xs font-bold text-fuchsia-400">
                            {Number(value)} px
                          </span>
                        </div>
                        <input
                          type="range"
                          min={70}
                          max={260}
                          step={2}
                          value={Number(value)}
                          onChange={(e) =>
                            props.onParams({ ...props.params, [param.name]: Number(e.target.value) })
                          }
                          className="h-2 w-full cursor-pointer appearance-none rounded-lg bg-zinc-800 accent-fuchsia-500"
                        />
                        <div className="flex justify-between font-mono text-[10px] text-zinc-500">
                          <span>70px (Compact)</span>
                          <span>130px (Standard)</span>
                          <span>260px (Titan)</span>
                        </div>
                      </div>
                    )
                  }

                  if (param.type === 'select') {
                    const options = selectOptions(param.help)
                    return (
                      <div key={param.name} className="flex flex-col gap-1.5">
                        <label className="font-mono text-xs font-semibold text-zinc-300">
                          {param.label}
                        </label>
                        <select
                          className="cursor-pointer rounded-xl border border-white/10 bg-zinc-950 px-3 py-2.5 font-mono text-xs text-white outline-none focus:border-fuchsia-500"
                          value={String(value)}
                          onChange={(event) =>
                            props.onParams({ ...props.params, [param.name]: event.target.value })
                          }
                        >
                          {options.map((opt) => (
                            <option key={opt} value={opt}>
                              {opt}
                            </option>
                          ))}
                        </select>
                      </div>
                    )
                  }

                  return (
                    <NumField
                      key={param.name}
                      label={param.label}
                      value={typeof value === 'number' ? value : Number(value ?? 0)}
                      step={param.type === 'integer' ? 1 : 0.5}
                      onChange={(v) => props.onParams({ ...props.params, [param.name]: v })}
                    />
                  )
                })}
              </div>
            </div>

            {/* Visual Cue: 9:16 Canvas Viewport */}
            <div className="flex flex-col items-center justify-center lg:col-span-5">
              <div
                className={`relative flex aspect-[9/16] w-[200px] flex-col items-center overflow-hidden rounded-2xl border border-white/20 bg-gradient-to-b from-zinc-900 to-black p-4 shadow-2xl transition-all ${
                  currentPosition === 'top_header'
                    ? 'justify-start pt-12'
                    : currentPosition === 'lower_third'
                    ? 'justify-end pb-12'
                    : 'justify-center'
                }`}
              >
                {/* Safe margin boundary */}
                <div className="pointer-events-none absolute inset-3 rounded-lg border border-dashed border-white/10" />

                {/* Simulated Kinetic Typography Layouts */}
                <div
                  className="relative z-10 w-full text-center font-bold tracking-tight text-white transition-all duration-200"
                  style={{
                    fontFamily: `"${currentFont}", sans-serif`,
                    fontSize: `${scaledFontSize}px`,
                    textShadow: '-2px -2px 0 #000, 2px -2px 0 #000, -2px 2px 0 #000, 2px 2px 0 #000',
                    lineHeight: 1.15,
                  }}
                >
                  {props.value === 'titan_kinetic' ? (
                    <span className="tracking-tighter text-white">LEAVE</span>
                  ) : props.value === 'stacked_cluster' ? (
                    <div className="space-y-0.5 text-xs font-normal opacity-95">
                      <div>body</div>
                      <div>anyway</div>
                      <div className="text-[#00E5FF]">(yeah) (oh)</div>
                    </div>
                  ) : props.value === 'rhythm_banner' ? (
                    <div className="whitespace-nowrap text-[13px] tracking-wide text-white">
                      <span className="text-[#00E5FF]">I FEAR</span> NO MAN
                    </div>
                  ) : props.value === 'type_roulette' ? (
                    <div className="text-sm">
                      <span style={{ fontFamily: `"${currentFont}", sans-serif` }}>FAST </span>
                      <span
                        className="text-[#00E5FF]"
                        style={{ fontFamily: `"${currentAccentFont}", sans-serif` }}
                      >
                        PACED
                      </span>
                    </div>
                  ) : (
                    <div>
                      <span className="text-[#00E5FF]">ONBEAT</span>
                      <br />
                      <span>LYRICS</span>
                    </div>
                  )}
                </div>

                {/* Viewport Meta Badges */}
                <div className="absolute bottom-2 inset-x-3 flex justify-between font-mono text-[9px] text-zinc-500">
                  <span className="uppercase">{currentPosition.replace('_', ' ')}</span>
                  <span>{currentFontSize}px</span>
                </div>
              </div>

              <span className="mt-2 font-mono text-[11px] text-zinc-400">
                Primary: <span className="text-fuchsia-400 font-bold">{currentFont}</span>
                {props.value === 'type_roulette' && (
                  <>
                    {' '}• Accent: <span className="text-cyan-400 font-bold">{currentAccentFont}</span>
                  </>
                )}
              </span>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}