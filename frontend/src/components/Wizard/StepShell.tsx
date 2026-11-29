import React from 'react'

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
    <div className="relative flex flex-col rounded-2xl border border-white/10 bg-zinc-950/70 p-6 shadow-2xl backdrop-blur-2xl sm:p-8">
      {/* Header */}
      <div className="mb-6 flex flex-col gap-2 border-b border-white/5 pb-5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-3">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-white/10 font-mono text-xs font-bold text-fuchsia-400">
              0{step}
            </span>
            <h2 className="font-display text-2xl font-bold tracking-tight text-white sm:text-3xl">
              {title}
            </h2>
          </div>
          <p className="mt-1.5 text-xs text-zinc-400 sm:text-sm">{subtitle}</p>
        </div>
        {badge && (
          <span className="inline-flex w-fit items-center gap-1.5 rounded-full border border-fuchsia-500/30 bg-fuchsia-500/10 px-3 py-1 font-mono text-[11px] font-semibold text-fuchsia-300">
            <span className="h-1.5 w-1.5 rounded-full bg-fuchsia-400 animate-pulse" />
            {badge}
          </span>
        )}
      </div>

      {/* Body */}
      <div className="flex-1">{children}</div>

      {/* Footer */}
      {footer && (
        <div className="mt-8 flex items-center justify-between border-t border-white/5 pt-6">
          {footer}
        </div>
      )}
    </div>
  )
}

interface NavButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'ghost' | 'danger'
}

export function NavButton({ variant = 'primary', children, disabled, ...props }: NavButtonProps) {
  if (variant === 'ghost') {
    return (
      <button
        disabled={disabled}
        className="cursor-pointer rounded-xl border border-transparent px-5 py-2.5 font-mono text-xs font-semibold text-zinc-400 transition-all hover:border-white/10 hover:bg-white/5 hover:text-white disabled:cursor-not-allowed disabled:opacity-30"
        {...props}
      >
        {children}
      </button>
    )
  }

  return (
    <button
      disabled={disabled}
      className="group relative inline-flex cursor-pointer items-center justify-center overflow-hidden rounded-xl bg-gradient-to-r from-fuchsia-600 via-purple-600 to-indigo-600 px-6 py-2.5 font-mono text-xs font-bold uppercase tracking-wider text-white shadow-lg shadow-purple-950/50 transition-all duration-300 hover:scale-[1.02] hover:shadow-fuchsia-500/25 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:scale-100"
      {...props}
    >
      <span className="relative z-10 flex items-center gap-2">{children}</span>
      <div className="absolute inset-0 z-0 bg-white/20 opacity-0 transition-opacity duration-300 group-hover:opacity-100" />
    </button>
  )
}