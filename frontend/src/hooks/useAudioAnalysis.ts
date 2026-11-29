/**
 * Audio upload + analysis orchestration hook.
 *
 * Handles the Step 1 flow: upload a song, start the local analysis job
 * (vocal separation + transcription + beat tracking), and poll until done.
 */

import { useCallback, useEffect, useRef, useState } from 'react'

import { analyzeAudio, getAnalysis, uploadAudio } from '../services/api'
import type { AnalysisResult, AssetRef } from '../types/timeline'

export type AudioStage =
  | { stage: 'idle' }
  | { stage: 'uploading' }
  | { stage: 'analyzing'; asset: AssetRef }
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
        setState({ stage: 'analyzing', asset })
        const job = await analyzeAudio(asset.id, separateVocals)

        timer.current = window.setInterval(async () => {
          try {
            const result = await getAnalysis(job.id)
            if (result.status === 'done' || result.status === 'error') {
              stopPolling()
              if (result.status === 'error') {
                setState({ stage: 'error', message: result.error ?? 'Analysis failed' })
              } else {
                setState({ stage: 'done', asset, result })
              }
            }
          } catch {
            // transient poll failure — keep trying
          }
        }, POLL_MS)
      } catch (error) {
        setState({
          stage: 'error',
          message: error instanceof Error ? error.message : 'Upload failed',
        })
      }
    },
    [stopPolling],
  )

  const reset = useCallback(() => {
    stopPolling()
    setState({ stage: 'idle' })
  }, [stopPolling])

  return { state, start, reset }
}
