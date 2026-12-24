import { Check } from 'lucide-react'

import type { Listening } from '../../hooks/useListening'
import { Spinner } from '../Wizard/fields'
import { NavButton } from '../Wizard/StepShell'

const STAGES = [
  { id: 'vocals', label: 'Separating the voice' },
  { id: 'lyrics', label: 'Writing out the lyrics' },
] as const

/** Shown in the Lyrics step while the chosen part is still being listened to. */
export function ListeningCard({ listening, onSkip }: { listening: Listening; onSkip: () => void }) {
  const downloading = listening.stage === 'model'
  const installing = listening.stage === 'setup'
  const at = STAGES.findIndex((s) => s.id === (downloading ? 'lyrics' : installing ? 'vocals' : listening.stage))
  return (
    <div className="space-y-4 rounded-xl bg-white/[0.03] p-5 ring-1 ring-white/10" aria-live="polite">
      <ol className="space-y-2">
        {STAGES.map((s, i) => (
          <li key={s.id} className={`flex items-center gap-3 text-sm ${i === at ? 'text-white' : 'text-zinc-500'}`}>
            <span className="flex w-4 justify-center">{i < at ? <Check size={14} aria-label="done" /> : i === at ? <Spinner /> : null}</span>
            {i === at && downloading ? 'Downloading the listening model (one time only)' : i === at && installing ? 'Waiting for the audio AI to install (one time only)' : s.label}
            {i === at && (s.id === 'lyrics' || installing) && <span className="font-mono text-xs tabular-nums text-zinc-400">{Math.round(listening.progress * 100)}%</span>}
          </li>
        ))}
      </ol>
      <p className="text-xs text-zinc-500">Only the part you picked. The first song also downloads the listening models, so it takes longer.</p>
      <NavButton variant="secondary" onClick={onSkip}>
        Skip, I’ll type the lyrics myself
      </NavButton>
    </div>
  )
}
