import React from 'react'

import { Spinner } from './fields'

interface StepShellProps {
  step: number
  title: string
  subtitle: string
  badge?: string
  footer?: React.ReactNode
  children: React.ReactNode
}

export function StepShell({ step, title, subtitle, badge, footer, children }: StepShellProps) {
  return (
    <section
      aria-labelledby={`step-${step}-title`}
      className="relative animate-rise overflow-hidden rounded-2xl bg-ink-2/90 ring-1 ring-white/10"
    >
      {/* Oversized outline numeral: the step's "track number" */}
      <span
        aria-hidden
        className="numeral-outline pointer-events-none absolute -right-2 -top-8 select-none font-display text-[9rem] leading-none font-bold sm:text-[12rem]"
      >
        {String(step).padStart(2, '0')}
      </span>

      <header className="relative px-6 pt-7 pb-6 pr-28 sm:px-9 sm:pt-9 sm:pr-48">
        <p className="label">Step {step} of 5</p>
        <h2 id={`step-${step}-title`} className="mt-2 text-3xl text-white sm:text-4xl">
          {title}
        </h2>
        <p className="mt-2 max-w-xl text-[15px] leading-relaxed text-zinc-400">{subtitle}</p>
        {badge && (
          <span className="mt-4 inline-flex items-center gap-2 rounded-full bg-white/[0.06] px-3 py-1 text-xs text-zinc-200 ring-1 ring-white/10">
            <span className="h-1.5 w-1.5 rounded-full bg-acid" />
            {badge}
          </span>
        )}
      </header>

      <div className="relative px-6 pb-8 sm:px-9">{children}</div>

      {footer && (
        <footer className="relative flex items-center justify-between gap-3 border-t border-white/10 bg-ink/40 px-6 py-4 sm:px-9">
          {footer}
        </footer>
      )}
    </section>
  )
}

interface NavButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger'
  /** Shows a spinner, disables the button and marks it busy for screen readers. */
  loading?: boolean
}

/** The app's one button. Every async action uses `loading`. */
export function NavButton({ variant = 'primary', loading = false, disabled, children, className = '', ...props }: NavButtonProps) {
  const base =
    'inline-flex cursor-pointer items-center justify-center gap-2 rounded-xl px-5 py-2.5 text-sm font-semibold transition disabled:cursor-not-allowed disabled:opacity-40'
  const styles = {
    primary: 'btn-primary',
    secondary: 'bg-white/[0.06] text-zinc-100 ring-1 ring-white/15 hover:bg-white/[0.1]',
    ghost: 'text-zinc-400 hover:bg-white/[0.06] hover:text-white',
    danger: 'text-red-300 ring-1 ring-red-400/30 hover:bg-red-500/10',
  }
  return (
    <button
      type="button"
      className={`${base} ${styles[variant]} ${className}`}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...props}
    >
      {loading && <Spinner />}
      {children}
    </button>
  )
}
