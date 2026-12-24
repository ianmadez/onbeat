/**
 * Writes out the lyrics of the chosen part in the background, while the artist
 * gets on with footage and style.
 */

import { useCallback, useEffect, useRef, useState } from 'react'

import { cancelAnalysis, errorText, getAnalysis, listenToPart, type Hearing } from '../services/api'
import type { AnalysisResult } from '../types/timeline'

const POLL_MS = 1000

export interface Listening {
  busy: boolean
  stage: 'setup' | 'vocals' | 'model' | 'lyrics'
  progress: number
  /** Why the last try didn't work. */
  warning: string | null
}

const IDLE: Listening = { busy: false, stage: 'vocals', progress: 0, warning: null }

export function useListening() {
  const [state, setState] = useState<Listening>(IDLE)
  const run = useRef(0)
  const job = useRef<string | null>(null)

  const stop = useCallback(() => {
    run.current += 1
    if (job.current) void cancelAnalysis(job.current).catch(() => undefined)
    job.current = null
    setState(IDLE)
  }, [])

  useEffect(
    () => () => {
      run.current += 1
    },
    [],
  )

  const listen = useCallback(
    async (assetId: string, part: { start: number; end: number; language: string | null; hearing: Hearing }, onDone: (result: AnalysisResult) => void) => {
      stop()
      const mine = run.current
      setState({ ...IDLE, busy: true })
      try {
        let result = await listenToPart(assetId, part)
        if (run.current !== mine) {
          void cancelAnalysis(result.id).catch(() => undefined)
          return
        }
        job.current = result.id
        let misses = 0
        while (result.status !== 'done' && result.status !== 'error') {
          await new Promise((resolve) => window.setTimeout(resolve, POLL_MS))
          if (run.current !== mine) return
          try {
            result = await getAnalysis(result.id)
            misses = 0
          } catch (err) {
            if (++misses >= 5) throw err // a hiccup is fine, a closed app isn't
            continue
          }
          if (run.current !== mine) return
          setState({ busy: true, stage: result.stage === 'beats' ? 'vocals' : result.stage, progress: result.progress, warning: null })
        }
        job.current = null
        if (result.status === 'error') throw new Error(result.error ?? 'Couldn’t write out the lyrics.')
        setState({ ...IDLE, warning: result.warning })
        if (!result.warning) onDone(result)
      } catch (err) {
        if (run.current === mine) setState({ ...IDLE, warning: errorText(err) })
      }
    },
    [stop],
  )

  return { state, listen, stop }
}
