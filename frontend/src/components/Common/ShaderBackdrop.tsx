import type { ReactNode } from 'react'

interface ShaderBackdropProps {
  activeStep: number
  isBusy?: boolean
  children: ReactNode
}

/**
 * Page stage: flat ink with fine film grain and a faint beat-grid of vertical
 * rules (the app is about cutting on the beat). No drifting gradients.
 * While work runs, a thin blue bar sweeps the top edge.
 */
export function ShaderBackdrop({ isBusy = false, children }: ShaderBackdropProps) {
  return (
    <div className="grain relative min-h-screen w-full overflow-x-hidden bg-ink text-paper">
      <div
        aria-hidden
        className="pointer-events-none fixed inset-0 opacity-[0.35]"
        style={{
          backgroundImage:
            'repeating-linear-gradient(90deg, rgba(255,255,255,0.035) 0 1px, transparent 1px 96px)',
          maskImage: 'linear-gradient(to bottom, black, transparent 70%)',
        }}
      />
      {isBusy && (
        <div aria-hidden className="fixed inset-x-0 top-0 z-40 h-0.5 overflow-hidden bg-white/5">
          <div className="h-full w-1/3 bg-gradient-to-r from-blue to-blue-2" style={{ animation: 'busy-sweep 1.1s ease-in-out infinite' }} />
        </div>
      )}
      <div className="relative z-10 mx-auto flex min-h-screen max-w-[1320px] flex-col px-4 py-6 sm:px-8 sm:py-8">
        {children}
      </div>
    </div>
  )
}
