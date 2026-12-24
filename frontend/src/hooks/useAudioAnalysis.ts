/**
 * Audio upload + analysis orchestration hook.
 *
 * Handles the Step 1 flow: upload a song, start the local analysis job
 * (vocal separation + transcription + beat tracking), and poll until done.
 */

import { useCallback, useEffect, useRef, useState } from 'react'

import { analyzeAudio, errorText, getAnalysis, uploadAudio } from '../services/api'
import type { AnalysisResult, AssetRef } from '../types/timeline'

export type AudioStage =
  | { stage: 'idle' }
  | { stage: 'uploading' }
  | { stage: 'analyzing'; asset: AssetRef; result: AnalysisResult | null }
  | { stage: 'done'; asset: AssetRef; result: AnalysisResult }
  | { stage: 'error'; message: string }

const POLL_MS = 1500

export function useAudioAnalysis() {
  const [state, setState] = useState<AudioStage>({ stage: 'idle' })
  const timer = useRef<number | null>(null)

  const stopPolling = useCallback(() => {
    if (timer.current !== null) {
      window.clearInterval(timer.current)
      timer.current = null
    }
  }, [])

  useEffect(() => stopPolling, [stopPolling])

  const start = useCallback(
    async (file: File, separateVocals = true) => {
      stopPolling()
      setState({ stage: 'uploading' })
      try {
        const asset = await uploadAudio(file)
        setState({ stage: 'analyzing', asset, result: null })
        const job = await analyzeAudio(asset.id, separateVocals)

        const id = window.setInterval(async () => {
          try {
            const result = await getAnalysis(job.id)
            if (timer.current !== id) return // cleared or skipped meanwhile
            if (result.status === 'done' || result.status === 'error') {
              stopPolling()
              if (result.status === 'error') {
                setState({ stage: 'error', message: result.error ?? 'Analysis failed' })
              } else {
                setState({ stage: 'done', asset, result })
              }
            } else {
              setState({ stage: 'analyzing', asset, result })
            }
          } catch {
            // transient poll failure — keep trying
          }
        }, POLL_MS)
        timer.current = id
      } catch (error) {
        setState({
          stage: 'error',
          message: errorText(error),
        })
      }
    },
    [stopPolling],
  )

  const reset = useCallback(() => {
    stopPolling()
    setState({ stage: 'idle' })
  }, [stopPolling])

  /** Go on with the beats and type the lyrics by hand. */
  const skipLyrics = useCallback(() => {
    if (state.stage !== 'analyzing' || !state.result?.duration) return
    stopPolling()
    setState({ stage: 'done', asset: state.asset, result: { ...state.result, words: [], warning: null } })
  }, [state, stopPolling])

  return { state, start, reset, skipLyrics }
}
