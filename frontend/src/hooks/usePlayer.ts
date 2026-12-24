import { useCallback, useContext, useEffect, useRef, useState } from 'react'

import { PageActive } from './pageActive'

/**
 * One <audio> element with the controls the wizard needs: play/pause, seek,
 * speed, optional looping inside a window, and Space to toggle (ignored while
 * typing in a field). Time updates use requestAnimationFrame while playing so
 * word highlighting stays tight.
 */
export function usePlayer(src: string | null, loop?: { start: number; end: number } | null) {
  const ref = useRef<HTMLAudioElement | null>(null)
  const [playing, setPlaying] = useState(false)
  const [time, setTime] = useState(0)
  const [rate, setRateState] = useState(1)
  const [ready, setReady] = useState(false)
  const loopRef = useRef(loop)
  useEffect(() => {
    loopRef.current = loop // latest loop window for the rAF clock
  })

  // (re)create the element when the source changes
  useEffect(() => {
    if (!src) return
    const el = new Audio(src)
    el.preload = 'auto'
    ref.current = el
    const onReady = () => setReady(true)
    const onEnd = () => setPlaying(false)
    el.addEventListener('pause', onEnd)
    el.addEventListener('canplay', onReady)
    el.addEventListener('ended', onEnd)
    return () => {
      el.pause()
      el.removeEventListener('canplay', onReady)
      el.removeEventListener('ended', onEnd)
      el.removeEventListener('pause', onEnd)
      ref.current = null
      setReady(false)
      setPlaying(false)
    }
  }, [src])

  // clock: rAF while playing (smooth highlight), loop window enforcement
  useEffect(() => {
    if (!playing) return
    let raf = 0
    const tick = () => {
      const el = ref.current
      if (el) {
        const lp = loopRef.current
        if (lp && (el.currentTime >= lp.end || el.currentTime < lp.start - 0.05)) el.currentTime = lp.start
        setTime(el.currentTime)
      }
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [playing])

  const seek = useCallback((t: number) => {
    const el = ref.current
    if (!el) return
    el.currentTime = Math.max(0, t)
    setTime(el.currentTime)
  }, [])

  const play = useCallback((from?: number) => {
    const el = ref.current
    if (!el) return
    const lp = loopRef.current
    if (from !== undefined) el.currentTime = Math.max(0, from)
    else if (lp && (el.currentTime < lp.start || el.currentTime >= lp.end)) el.currentTime = lp.start
    void el.play().then(() => setPlaying(true)).catch(() => setPlaying(false))
  }, [])

  const pause = useCallback(() => {
    ref.current?.pause()
    setPlaying(false)
  }, [])

  const toggle = useCallback(() => (ref.current?.paused ?? true ? play() : pause()), [play, pause])

  const setRate = useCallback((r: number) => {
    if (ref.current) ref.current.playbackRate = r
    setRateState(r)
  }, [])

  const active = useContext(PageActive)
  useEffect(() => {
    if (!active) ref.current?.pause()
  }, [active])

  // Space toggles unless the user is typing
  useEffect(() => {
    if (!src || !active) return
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement
      const typing = !!el.closest('[data-own-space]') || el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT' || el.isContentEditable
      if (e.code === 'Space' && !typing && !e.repeat) {
        e.preventDefault()
        toggle()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [src, toggle, active])

  /** Exact playhead, for tapping (state lags a frame). */
  const now = useCallback(() => ref.current?.currentTime ?? 0, [])

  return { playing, time, rate, ready, now, play, pause, toggle, seek, setRate }
}

export const fmtTime = (s: number) => {
  const m = Math.floor(s / 60)
  return `${m}:${(s - m * 60).toFixed(1).padStart(4, '0')}`
}
