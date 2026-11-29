import type { ReactNode } from 'react'

export function NumField(props: {
  label: string
  value: number
  onChange: (value: number) => void
  step?: number
  min?: number
  max?: number
}) {
  return (
    <label className="flex flex-col gap-1.5">
      <span className="font-mono text-xs font-semibold text-zinc-400">{props.label}</span>
      <input
        type="number"
        className="w-full rounded-xl border border-white/10 bg-black/50 px-3.5 py-2.5 font-mono text-xs text-white outline-none transition-all hover:border-white/20 focus:border-fuchsia-500 focus:bg-black focus:ring-1 focus:ring-fuchsia-500"
        step={props.step}
        min={props.min}
        max={props.max}
        value={Number.isFinite(props.value) ? props.value : ''}
        onChange={(event) => {
          const raw = event.target.value
          props.onChange(raw === '' ? 0 : Number(raw))
        }}
      />
    </label>
  )
}

export function Spinner() {
  return (
    <span className="inline-block h-3.5 w-3.5 animate-spin rounded-full border-2 border-white/20 border-t-fuchsia-400" />
  )
}

export function Badge(props: { children: ReactNode; tone?: 'neutral' | 'error' | 'warn' | 'ok' }) {
  const tones = {
    neutral: 'border-white/10 bg-white/5 text-zinc-400',
    error: 'border-red-500/30 bg-red-500/10 text-red-400',
    warn: 'border-amber-500/30 bg-amber-500/10 text-amber-300',
    ok: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-400',
  }
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider ${
        tones[props.tone ?? 'neutral']
      }`}
    >
      {props.children}
    </span>
  )
}