import { useEffect, useState } from 'react'

import { getHearingInfo, type Hearing, type HearingInfo } from '../../services/api'

/** Whisper knows many more; these are the ones worth a menu. */
const LANGUAGES: [string, string][] = [
  ['en', 'English'], ['es', 'Spanish'], ['fr', 'French'], ['pt', 'Portuguese'], ['de', 'German'], ['it', 'Italian'],
  ['nl', 'Dutch'], ['pl', 'Polish'], ['tr', 'Turkish'], ['ru', 'Russian'], ['uk', 'Ukrainian'], ['ar', 'Arabic'],
  ['hi', 'Hindi'], ['ja', 'Japanese'], ['ko', 'Korean'], ['zh', 'Chinese'], ['id', 'Indonesian'], ['tl', 'Tagalog'],
  ['vi', 'Vietnamese'], ['sw', 'Swahili'], ['af', 'Afrikaans'], ['sn', 'Shona'], ['yo', 'Yoruba'],
]

const select = 'rounded-lg bg-ink px-3 py-2 text-sm text-white ring-1 ring-white/10 outline-none focus:ring-blue'

export interface HearingSettingsProps {
  language: string | null
  hearing: Hearing
  onChange: (language: string | null, hearing: Hearing) => void
}

export function HearingSettings({ language, hearing, onChange }: HearingSettingsProps) {
  const [info, setInfo] = useState<HearingInfo | null>(null)
  useEffect(() => {
    let here = true
    getHearingInfo()
      .then((found) => here && setInfo(found))
      .catch(() => undefined)
    return () => {
      here = false
    }
  }, [])

  return (
    <section aria-label="How Onbeat listens" className="grid gap-4 rounded-xl bg-white/[0.03] p-4 ring-1 ring-white/10 sm:grid-cols-2">
      <label className="flex flex-col gap-1.5">
        <span className="label">Sung in</span>
        <select className={select} value={language ?? ''} onChange={(e) => onChange(e.target.value || null, hearing)}>
          <option value="">Work it out</option>
          {LANGUAGES.map(([code, name]) => (
            <option key={code} value={code}>
              {name}
            </option>
          ))}
        </select>
      </label>
      <label className="flex flex-col gap-1.5">
        <span className="label">Listening</span>
        <select className={select} value={hearing} onChange={(e) => onChange(language, e.target.value as Hearing)}>
          <option value="standard">Standard</option>
          <option value="best">Best{info?.recommended === 'best' ? ' (your graphics card can handle it)' : ' (slower on this computer)'}</option>
        </select>
      </label>
      {hearing === 'best' && (
        <p className="text-xs text-zinc-500 sm:col-span-2">A larger listening model. Worth a try when Standard gets a lot wrong; it isn’t better on every song. The first time downloads about 1.6 GB.</p>
      )}
    </section>
  )
}
