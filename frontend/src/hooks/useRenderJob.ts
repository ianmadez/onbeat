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
      setJob({ id: jobId } as RenderJob)
      timer.current = window.setInterval(async () => {
        try {
          const next = await getRenderJob(jobId)
          setJob(next)
          if (next.status === 'done' || next.status === 'error') stop()
        } catch {
          // transient poll failure — keep trying
        }
      }, POLL_MS)
    },
    [stop],
  )

  return { job, poll, stop }
}
