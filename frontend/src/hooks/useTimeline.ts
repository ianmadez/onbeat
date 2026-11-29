/**
 * Timeline generation + validation + render hook (Step 5 orchestration).
 */

import { useCallback, useState } from 'react'

import {
  generateTimeline,
  renderTimeline,
  validateTimeline,
} from '../services/api'
import type { RenderJob, Timeline, ValidationResult } from '../types/timeline'

export interface TimelineInputs {
  template: string
  params: Record<string, unknown>
}

export function useTimeline() {
  const [timeline, setTimeline] = useState<Timeline | null>(null)
  const [validation, setValidation] = useState<ValidationResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const generate = useCallback(async (inputs: TimelineInputs, beats?: number[]) => {
    setBusy(true)
    setError(null)
    try {
      const tl = await generateTimeline(inputs)
      setTimeline(tl)
      setValidation(await validateTimeline(tl, beats))
      return tl
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Generation failed')
      return null
    } finally {
      setBusy(false)
    }
  }, [])

  const revalidate = useCallback(async (tl: Timeline, beats?: number[]) => {
    const result = await validateTimeline(tl, beats)
    setValidation(result)
    return result
  }, [])

  const render = useCallback(async (tl: Timeline): Promise<RenderJob | null> => {
    setError(null)
    try {
      return await renderTimeline(tl)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Render failed')
      return null
    }
  }, [])

  return { timeline, validation, busy, error, generate, revalidate, render }
}
