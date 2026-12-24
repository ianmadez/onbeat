/**
 * Step 1: upload a song and find its beat. The lyrics are written out later,
 * for the chosen part only (`useListening`).
 */

import { useCallback, useEffect, useRef, useState } from 'react'

import { analyzeAudio, errorText, getAnalysis, uploadAudio } from '../services/api'
import type { AnalysisResult, AssetRef } from '../types/timeline'

export type AudioStage =
  | { stage: 'idle' }
  | { stage: 'uploading' }
  | { stage: 'analyzing'; asset: AssetRef }
  | { stage: 'done'; asset: AssetRef; result: AnalysisResult }
  | { stage: 'error'; message: string }

const POLL_MS = 700

export function useAudioAnalysis() {
  const [state, setState] = useState<AudioStage>({ stage: 'idle' })
  // Goes up with every new song or reset, so a slow answer about the last one is ignored.
  const run = useRef(0)
  useEffect(
    () => () => {
      run.current += 1
    },
    [],
  )

  const start = useCallback(async (file: File) => {
    const mine = ++run.current
    const set = (next: AudioStage) => {
      if (run.current === mine) setState(next)
    }
    set({ stage: 'uploading' })
    try {
      const asset = await uploadAudio(file)
      set({ stage: 'analyzing', asset })
      let result = await analyzeAudio(asset.id)
      while (run.current === mine && result.status !== 'done') {
        if (result.status === 'error') throw new Error(`Couldn’t read that song (${result.error ?? 'unknown problem'}).`)
        await new Promise((resolve) => window.setTimeout(resolve, POLL_MS))
        result = await getAnalysis(result.id)
      }
      set({ stage: 'done', asset, result })
    } catch (error) {
      set({ stage: 'error', message: errorText(error) })
    }
  }, [])

  const reset = useCallback(() => {
    run.current += 1
    setState({ stage: 'idle' })
  }, [])

  /** Carry on with a song from a saved project. */
  const restore = useCallback((asset: AssetRef, result: AnalysisResult) => {
    run.current += 1
    setState({ stage: 'done', asset, result })
  }, [])

  return { state, start, reset, restore }
}
