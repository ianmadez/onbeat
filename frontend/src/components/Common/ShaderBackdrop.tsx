import type { ReactNode } from 'react'

interface ShaderBackdropProps {
  activeStep: number
  isBusy?: boolean
  children: ReactNode
}

/**
 * Ambient page backdrop.
 *
 * Replaces the WebGL paper-shader backdrop, which imported the missing
 * `@paper-design/shaders-react` package and broke the build (black screen).
 * This version is dependency-free CSS — a slowly drifting gradient — so the
 * page always renders and stays lightweight.
 */
export function ShaderBackdrop({ activeStep, isBusy = false, children }: ShaderBackdropProps) {
  // Per-step accent used for the animated glow.
  const accents = ['#a855f7', '#06b6d4', '#f43f5e', '#10b981', '#d946ef']
  const accent = accents[activeStep - 1] ?? accents[0]!

  return (
    <div className="relative min-h-screen w-full overflow-x-hidden bg-zinc-950 text-zinc-100">
      <div
        className="pointer-events-none fixed inset-0 opacity-50 mix-blend-screen"
        style={{
          background: `radial-gradient(55% 70% at 50% -10%, ${accent}59, transparent 70%)`,
        }}
      />
      <div
        className={`ambient-glow pointer-events-none fixed inset-0 opacity-40 mix-blend-screen ${
          isBusy ? 'ambient-fast' : ''
        }`}
      />
      <div className="relative z-10 mx-auto flex min-h-screen max-w-6xl flex-col px-4 py-6 sm:px-8 sm:py-10">
        {children}
      </div>
    </div>
  )
}