import { useState, type ReactNode } from 'react'

const format = (n: number) => (Number.isFinite(n) ? String(Number(n.toFixed(3))) : '')

/**
 * Number input that lets you type naturally.
 *
 * While focused it keeps exactly what you typed (empty, "1.", "05" are fine)
 * and only reports values that parse; the parent's clamping shows when you
 * leave the field or press Enter. Arrow keys step by `step`.
 */
export function DecimalInput(props: {
  value: number
  onChange: (value: number) => void
  step?: number
  min?: number
  max?: number
  id?: string
  className?: string
  'aria-label'?: string
}) {
  const [draft, setDraft] = useState<string | null>(null)
  const clamp = (n: number) => Math.min(props.max ?? Infinity, Math.max(props.min ?? -Infinity, n))
  const commit = (n: number) => props.onChange(clamp(Number(n.toFixed(3))))

  return (
    <input
      id={props.id}
      type="text"
      inputMode="decimal"
      autoComplete="off"
      aria-label={props['aria-label']}
      value={draft ?? format(props.value)}
      onFocus={(e) => {
        setDraft(format(props.value))
        e.currentTarget.select()
      }}
      onChange={(e) => {
        const raw = e.target.value.replace(',', '.')
        if (!/^\d*\.?\d*$/.test(raw)) return // digits and one dot only
        setDraft(raw)
        const n = Number(raw)
        if (raw !== '' && raw !== '.' && Number.isFinite(n)) props.onChange(n) // live, unclamped
      }}
      onBlur={() => {
        const n = Number(draft)
        if (draft !== null && draft !== '' && Number.isFinite(n)) commit(n)
        setDraft(null)
      }}
      onKeyDown={(e) => {
        if (e.key === 'Enter') e.currentTarget.blur()
        if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
          e.preventDefault()
          const next = (Number(draft ?? props.value) || 0) + (e.key === 'ArrowUp' ? 1 : -1) * (props.step ?? 1)
          commit(next)
          setDraft(format(clamp(Number(next.toFixed(3)))))
        }
      }}
      className={
        props.className ??
        'w-full rounded-lg bg-ink px-3 py-2 font-mono text-sm text-white tabular-nums ring-1 ring-white/10 outline-none transition hover:ring-white/20 focus:ring-2 focus:ring-blue'
      }
    />
  )
}

export function NumField(props: {
  label: string
  value: number
  onChange: (value: number) => void
  step?: number
  min?: number
  max?: number
  hint?: string
}) {
  return (
    <label className="flex flex-col gap-1.5">
      <span className="label">{props.label}</span>
      <DecimalInput value={props.value} onChange={props.onChange} step={props.step} min={props.min} max={props.max} />
      {props.hint && <span className="text-xs text-zinc-500">{props.hint}</span>}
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
