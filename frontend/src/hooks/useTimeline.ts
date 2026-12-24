/**
 * Timeline generation + validation + render hook (Step 5 orchestration).
 */

import { useCallback, useState } from 'react'

import {
  errorText,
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
  const [submitting, setSubmitting] = useState(false)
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
      setError(errorText(err))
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

  const render = useCallback(async (tl: Timeline, quality: 'preview' | 'final' = 'final'): Promise<RenderJob | null> => {
    setError(null)
    setSubmitting(true)
    try {
      return await renderTimeline(tl, quality)
    } catch (err) {
      setError(errorText(err))
      return null
    } finally {
      setSubmitting(false)
    }
  }, [])

  return { timeline, validation, busy, submitting, error, generate, revalidate, render }
}
