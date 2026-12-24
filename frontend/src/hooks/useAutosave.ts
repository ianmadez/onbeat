import { useEffect, useRef, useState } from 'react'

import { saveProject, saveProjectOnClose } from '../services/api'

const WAIT_MS = 700

/** Saves `body` shortly after it changes, and once more when the window closes. */
export function useAutosave(id: string | null, body: string | null): 'saved' | 'saving' | 'failed' | null {
  const [state, setState] = useState<{ key: string; status: 'saved' | 'failed' } | null>(null)
  const pending = useRef<{ id: string; body: string } | null>(null)
  const saved = useRef('')
  const key = id && body ? `${id}|${body}` : null

  useEffect(() => {
    // Another project (or none) now: what was still waiting for the last one goes out first.
    const left = pending.current
    if (left && left.id !== id) {
      pending.current = null
      void saveProject(left.id, left.body).catch(() => undefined)
    }
    if (!id || !body || !key) return
    if (saved.current === key) {
      pending.current = null // back to what's on disk
      return
    }
    pending.current = { id, body }
    let tries = 0
    let timer = 0
    const save = () => {
      saveProject(id, body)
        .then(() => {
          saved.current = key
          if (pending.current?.id === id && pending.current.body === body) pending.current = null
          setState({ key, status: 'saved' })
        })
        .catch(() => {
          setState({ key, status: 'failed' })
          if (++tries < 5) timer = window.setTimeout(save, 4000)
        })
    }
    timer = window.setTimeout(save, WAIT_MS)
    return () => {
      window.clearTimeout(timer)
    }
  }, [id, body, key])

  useEffect(() => {
    const flush = () => {
      if (pending.current) saveProjectOnClose(pending.current.id, pending.current.body)
    }
    window.addEventListener('pagehide', flush)
    return () => window.removeEventListener('pagehide', flush)
  }, [])

  if (!key) return null
  return state?.key === key ? state.status : 'saving'
}
