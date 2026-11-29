import { useCallback, useEffect, useRef, useState } from 'react'

import type { AudioStage } from '../../hooks/useAudioAnalysis'
import { BeatsStrip } from '../Wizard/BeatsStrip'
import { NumField, Spinner } from '../Wizard/fields'

export interface Snippet {
  start: number
  duration: number
}

export interface AudioTrimmerProps {
  stage: AudioStage
  onUpload: (file: File) => void
  onClear: () => void
  snippet: Snippet
  onSnippet: (snippet: Snippet) => void
  songDuration: number | null
}

export function AudioTrimmer(props: AudioTrimmerProps) {
  const inputRef = useRef<HTMLInputElement | null>(null)
  const audioRef = useRef<HTMLAudioElement | null>(null)

  const [audioUrl, setAudioUrl] = useState<string | null>(null)
  const [isPlaying, setIsPlaying] = useState(false)
  const [currentTime, setCurrentTime] = useState(0)
  const [snippetOnlyMode, setSnippetOnlyMode] = useState(false)

  const stage = props.stage
  const busy = stage.stage === 'uploading' || stage.stage === 'analyzing'
  const done = stage.stage === 'done'
  const result = stage.stage === 'done' ? stage.result : null
  const songDuration = props.songDuration ?? (result?.duration ?? 0)

  // Initialize or update audio stream URL
  const handleFileChange = (file: File) => {
    if (audioUrl) URL.revokeObjectURL(audioUrl)
    const url = URL.createObjectURL(file)
    setAudioUrl(url)
    props.onUpload(file)
  }

  // Clamping helper allowing full song duration
  const clampSnippet = (next: Snippet): Snippet => {
    const maxDur = Math.max(1, songDuration > 0 ? songDuration : next.duration)
    const start = Math.max(0, Math.min(next.start, Math.max(0, maxDur - 1)))
    const duration = Math.min(Math.max(1, next.duration), maxDur - start)
    return { start: Number(start.toFixed(2)), duration: Number(duration.toFixed(2)) }
  }

  // Playback loop and timeupdate handler
  const handleTimeUpdate = useCallback(() => {
    if (!audioRef.current) return
    const cur = audioRef.current.currentTime
    setCurrentTime(cur)

    if (snippetOnlyMode) {
      const windowEnd = props.snippet.start + props.snippet.duration
      if (cur >= windowEnd || cur < props.snippet.start) {
        audioRef.current.currentTime = props.snippet.start
      }
    }
  }, [props.snippet, snippetOnlyMode])

  const togglePlay = () => {
    if (!audioRef.current) return
    if (isPlaying) {
      audioRef.current.pause()
      setIsPlaying(false)
    } else {
      if (snippetOnlyMode && (currentTime < props.snippet.start || currentTime >= props.snippet.start + props.snippet.duration)) {
        audioRef.current.currentTime = props.snippet.start
      }
      void audioRef.current.play()
      setIsPlaying(true)
    }
  }

  const seekTo = (time: number) => {
    if (audioRef.current) {
      audioRef.current.currentTime = time
      setCurrentTime(time)
    }
  }

  // Spacebar toggle listener
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.code === 'Space' && (e.target as HTMLElement).tagName !== 'INPUT') {
        e.preventDefault()
        togglePlay()
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [isPlaying, togglePlay])

  const setStartAtPlayhead = () => {
    props.onSnippet(clampSnippet({ ...props.snippet, start: Number(currentTime.toFixed(1)) }))
  }

  const setFullSong = () => {
    if (songDuration > 0) {
      props.onSnippet({ start: 0, duration: Number(songDuration.toFixed(1)) })
    }
  }

  return (
    <div className="space-y-6">
      {/* Hidden native audio tag */}
      {audioUrl && (
        <audio
          ref={audioRef}
          src={audioUrl}
          onTimeUpdate={handleTimeUpdate}
          onEnded={() => setIsPlaying(false)}
        />
      )}

      {/* Upload Zone & Actions */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <input
          ref={inputRef}
          type="file"
          accept="audio/*,.mp3,.wav,.m4a,.flac,.ogg,.aac,.opus"
          className="hidden"
          onChange={(event) => {
            const file = event.target.files?.[0]
            if (file) handleFileChange(file)
            event.target.value = ''
          }}
        />

        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            disabled={busy}
            className="group relative inline-flex cursor-pointer items-center justify-center overflow-hidden rounded-xl bg-gradient-to-r from-fuchsia-600 to-indigo-600 px-5 py-3 font-mono text-xs font-bold uppercase tracking-wider text-white shadow-lg shadow-fuchsia-950/40 transition-all hover:scale-[1.02] active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-40"
          >
            <span className="flex items-center gap-2">
              {busy ? <Spinner /> : null}
              {busy ? 'Analyzing Audio…' : done ? 'Replace Audio File' : 'Select Audio File'}
            </span>
          </button>

          {done && (
            <button
              type="button"
              onClick={() => {
                if (audioRef.current) audioRef.current.pause()
                setIsPlaying(false)
                props.onClear()
              }}
              className="cursor-pointer rounded-xl border border-white/10 bg-white/5 px-4 py-3 font-mono text-xs font-semibold text-zinc-400 transition-all hover:border-red-500/30 hover:bg-red-500/10 hover:text-red-300"
            >
              Clear Track
            </button>
          )}
        </div>

        {props.stage.stage === 'analyzing' && (
          <div className="flex items-center gap-2 rounded-xl border border-fuchsia-500/20 bg-fuchsia-500/10 px-4 py-2 text-xs font-mono text-fuchsia-300">
            <span className="h-2 w-2 rounded-full bg-fuchsia-400 animate-ping" />
            Separating vocal stems and tracking beat grid…
          </div>
        )}
      </div>

      {props.stage.stage === 'error' && (
        <div className="rounded-xl border border-red-500/30 bg-red-950/40 p-4 font-mono text-xs text-red-300 backdrop-blur-md">
          <span className="font-bold text-red-400">Error:</span> {props.stage.message}
        </div>
      )}

      {/* Analysis Metrics & Audio Workbench */}
      {done && result && (
        <div className="space-y-6 pt-2">
          {/* Telemetry Metrics */}
          <div className="grid grid-cols-3 gap-3">
            <div className="rounded-xl border border-white/5 bg-black/40 p-4 backdrop-blur-md">
              <div className="font-mono text-[10px] font-bold uppercase tracking-wider text-zinc-500">
                Tempo
              </div>
              <div className="mt-1 font-display text-2xl font-black text-fuchsia-400">
                {result.bpm ? result.bpm.toFixed(1) : '—'}{' '}
                <span className="font-mono text-xs font-normal text-zinc-500">BPM</span>
              </div>
            </div>

            <div className="rounded-xl border border-white/5 bg-black/40 p-4 backdrop-blur-md">
              <div className="font-mono text-[10px] font-bold uppercase tracking-wider text-zinc-500">
                Total Duration
              </div>
              <div className="mt-1 font-display text-2xl font-black text-cyan-400">
                {songDuration ? `${songDuration.toFixed(1)}s` : '—'}
              </div>
            </div>

            <div className="rounded-xl border border-white/5 bg-black/40 p-4 backdrop-blur-md">
              <div className="font-mono text-[10px] font-bold uppercase tracking-wider text-zinc-500">
                Transcribed Words
              </div>
              <div className="mt-1 font-display text-2xl font-black text-emerald-400">
                {result.words.length}{' '}
                <span className="font-mono text-xs font-normal text-zinc-500">words</span>
              </div>
            </div>
          </div>

          {/* Interactive Beat Strip with Scrubbing Playhead */}
          <div className="rounded-xl border border-white/10 bg-black/60 p-4 backdrop-blur-md">
            <div className="mb-3 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs font-bold uppercase tracking-wider text-zinc-400">
                  Audio Workbench & Snippet Region
                </span>
                <span className="rounded bg-fuchsia-500/20 px-2 py-0.5 font-mono text-[10px] text-fuchsia-300">
                  {props.snippet.start.toFixed(1)}s → {(props.snippet.start + props.snippet.duration).toFixed(1)}s ({props.snippet.duration.toFixed(1)}s)
                </span>
              </div>

              {/* Playback timecode */}
              <div className="font-mono text-xs text-cyan-400">
                {currentTime.toFixed(1)}s / {songDuration.toFixed(1)}s
              </div>
            </div>

            <BeatsStrip
              beats={result.beats.map((b) => b.time)}
              duration={songDuration}
              windowStart={props.snippet.start}
              windowEnd={props.snippet.start + props.snippet.duration}
              currentTime={currentTime}
              onSeek={seekTo}
            />

            {/* Transport Toolbar */}
            <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-white/5 pt-3">
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={togglePlay}
                  className="inline-flex cursor-pointer items-center justify-center gap-2 rounded-xl bg-cyan-500/20 px-4 py-2 font-mono text-xs font-bold uppercase tracking-wider text-cyan-300 border border-cyan-500/40 hover:bg-cyan-500/30 transition-all active:scale-95"
                >
                  {isPlaying ? '⏸ Pause [Space]' : '▶ Play [Space]'}
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setSnippetOnlyMode(!snippetOnlyMode)
                    if (!snippetOnlyMode && audioRef.current) {
                      audioRef.current.currentTime = props.snippet.start
                    }
                  }}
                  className={`cursor-pointer rounded-xl px-3 py-2 font-mono text-xs font-semibold transition-all border ${snippetOnlyMode
                      ? 'border-fuchsia-500 bg-fuchsia-500/20 text-fuchsia-300'
                      : 'border-white/10 bg-white/5 text-zinc-400 hover:text-zinc-200'
                    }`}
                >
                  Loop Snippet Only
                </button>

                <button
                  type="button"
                  onClick={setStartAtPlayhead}
                  className="cursor-pointer rounded-xl border border-white/10 bg-white/5 px-3 py-2 font-mono text-xs font-semibold text-zinc-300 hover:bg-white/10"
                >
                  📍 Set Snippet Start Here
                </button>
              </div>

              {/* Quick Range Presets */}
              <div className="flex items-center gap-1.5">
                <span className="font-mono text-[10px] text-zinc-500 uppercase">Duration:</span>
                <button
                  type="button"
                  onClick={() => props.onSnippet(clampSnippet({ ...props.snippet, duration: 15 }))}
                  className={`rounded-lg px-2.5 py-1 font-mono text-xs ${props.snippet.duration === 15 ? 'bg-fuchsia-500/30 text-fuchsia-300' : 'bg-white/5 text-zinc-400'
                    }`}
                >
                  15s
                </button>
                <button
                  type="button"
                  onClick={() => props.onSnippet(clampSnippet({ ...props.snippet, duration: 30 }))}
                  className={`rounded-lg px-2.5 py-1 font-mono text-xs ${props.snippet.duration === 30 ? 'bg-fuchsia-500/30 text-fuchsia-300' : 'bg-white/5 text-zinc-400'
                    }`}
                >
                  30s
                </button>
                <button
                  type="button"
                  onClick={setFullSong}
                  className={`rounded-lg px-2.5 py-1 font-mono text-xs ${props.snippet.duration >= songDuration - 0.5
                      ? 'bg-cyan-500/30 text-cyan-300 border border-cyan-500/40'
                      : 'bg-white/5 text-zinc-400'
                    }`}
                >
                  Full Song
                </button>
              </div>
            </div>
          </div>

          {/* Granular Offset Numeric Inputs */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 rounded-xl border border-white/5 bg-white/5 p-4">
            <NumField
              label="Snippet Start (seconds)"
              value={props.snippet.start}
              step={0.1}
              min={0}
              max={Math.max(0, songDuration - 1)}
              onChange={(start) => props.onSnippet(clampSnippet({ ...props.snippet, start }))}
            />
            <NumField
              label="Target Clip Duration (seconds)"
              value={props.snippet.duration}
              step={0.5}
              min={1}
              max={songDuration}
              onChange={(duration) => props.onSnippet(clampSnippet({ ...props.snippet, duration }))}
            />
          </div>
        </div>
      )}
    </div>
  )
}