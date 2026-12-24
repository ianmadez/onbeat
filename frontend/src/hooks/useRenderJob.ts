/**
 * Render job polling hook.
 */

import { useCallback, useEffect, useRef, useState } from 'react'

import { getRenderJob } from '../services/api'
import type { RenderJob } from '../types/timeline'

const POLL_MS = 800

export function useRenderJob() {
  const [job, setJob] = useState<RenderJob | null>(null)
  const timer = useRef<number | null>(null)

  const stop = useCallback(() => {
    if (timer.current !== null) {
      window.clearInterval(timer.current)
      timer.current = null
    }
  }, [])

  useEffect(() => stop, [stop])

  const poll = useCallback(
    (jobId: string) => {
      stop()
      setJob({ id: jobId, projectId: '', status: 'queued', progress: 0, error: null, outputPath: null, createdAt: '', updatedAt: '' })
      const id = window.setInterval(async () => {
        try {
          const next = await getRenderJob(jobId)
          if (timer.current !== id) return // a newer job took over while we waited
          setJob(next)
          if (next.status === 'done' || next.status === 'error') stop()
        } catch {
          // transient poll failure — keep trying
        }
      }, POLL_MS)
      timer.current = id
    },
    [stop],
  )

  const reset = useCallback(() => {
    stop()
    setJob(null)
  }, [stop])

  return { job, poll, stop, reset }
}
