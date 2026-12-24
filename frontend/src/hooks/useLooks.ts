import { useEffect, useRef, useState } from 'react'

import { PRESETS } from '../components/Lyric/presets'
import { renderLook, type GenerateRequest } from '../services/api'
import type { LyricPreset } from '../types/timeline'

export type Looks = Partial<Record<LyricPreset, string>>

const NONE: Looks = {}

/**
 * Real 3 second renders of every look on the artist's own words, the chosen
 * look first. `request` is `null` while there's nothing to show yet.
 */
export function useLooks(request: GenerateRequest | null, chosen: LyricPreset, active: boolean): { looks: Looks; working: boolean } {
  const [state, setState] = useState<{ key: string; looks: Looks; finished: boolean }>({ key: '', looks: NONE, finished: true })
  const chosenRef = useRef(chosen)
  useEffect(() => {
    chosenRef.current = chosen
  })
  const key = request ? JSON.stringify(request) : ''

  useEffect(() => {
    if (!key || !active) return
    let live = true
    const timer = window.setTimeout(async () => {
      const { template, params } = JSON.parse(key) as GenerateRequest
      const left = new Set(PRESETS.map((p) => p.id))
      // looks already made for the same choices stay up
      const show = (made: Looks, finished: boolean) => setState((s) => ({ key, looks: s.key === key ? { ...s.looks, ...made } : made, finished }))
      show({}, false)
      while (live && left.size > 0) {
        const next = left.has(chosenRef.current) ? chosenRef.current : [...left][0]!
        left.delete(next)
        try {
          const url = await renderLook({ template, params: { ...params, lyric_preset: next } })
          if (live) show({ [next]: url }, false)
        } catch {
          continue // the sketch stays for this one
        }
      }
      if (live) show({}, true)
    }, 700)
    return () => {
      live = false
      window.clearTimeout(timer)
    }
  }, [key, active])

  const current = key !== '' && state.key === key
  return { looks: current ? state.looks : NONE, working: active && key !== '' && !(current && state.finished) }
}
