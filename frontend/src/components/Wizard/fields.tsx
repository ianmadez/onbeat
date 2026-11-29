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
      <span className="label">{props.label}</span>
      <input
        type="number"
        className="w-full rounded-lg bg-ink px-3 py-2 font-mono text-sm text-white tabular-nums ring-1 ring-white/10 outline-none transition hover:ring-white/20 focus:ring-2 focus:ring-blue"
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
    <span
      role="status"
      aria-label="Working"
      className="inline-block h-3.5 w-3.5 animate-spin rounded-full border-2 border-white/25 border-t-white"
    />
  )
}

export function Badge(props: { children: ReactNode; tone?: 'neutral' | 'error' | 'warn' | 'ok' }) {
  const tones = {
    neutral: 'bg-white/[0.06] text-zinc-300 ring-white/10',
    error: 'bg-red-500/10 text-red-300 ring-red-400/30',
    warn: 'bg-amber-500/10 text-amber-200 ring-amber-400/30',
    ok: 'bg-emerald-500/10 text-emerald-300 ring-emerald-400/30',
  }
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-xs font-medium ring-1 ${tones[props.tone ?? 'neutral']}`}>
      {props.children}
    </span>
  )
}
