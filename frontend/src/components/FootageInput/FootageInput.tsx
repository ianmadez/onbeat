import { useRef, useState } from 'react'
import { errorText } from '../../services/api'
import type { AssetRef } from '../../types/timeline'
import { Spinner } from '../Wizard/fields'
import { NavButton } from '../Wizard/StepShell'

export interface FootageInputProps {
  footage: AssetRef[]
  loading: boolean
  selected: string[]
  onToggle: (id: string) => void
  onUpload: (file: File) => Promise<void> | void
  onFetchYouTube?: (url: string) => Promise<void> | void
}

export function FootageInput(props: FootageInputProps) {
  const inputRef = useRef<HTMLInputElement | null>(null)
  const [ytUrl, setYtUrl] = useState('')
  const [activeTab, setActiveTab] = useState<'youtube' | 'upload'>('youtube')
  const [isFetching, setIsFetching] = useState(false)
  const [isUploading, setIsUploading] = useState(false)
  const [uploadError, setUploadError] = useState<string | null>(null)
  const [fetchError, setFetchError] = useState<string | null>(null)

  const handleUpload = async (file: File) => {
    setIsUploading(true)
    setUploadError(null)
    try {
      await props.onUpload(file)
    } catch (err: unknown) {
      setUploadError(errorText(err))
    } finally {
      setIsUploading(false)
    }
  }

  const handleFetch = async () => {
    if (!ytUrl.trim() || !props.onFetchYouTube || isFetching) return
    setIsFetching(true)
    setFetchError(null)
    try {
      await props.onFetchYouTube(ytUrl.trim())
      setYtUrl('')
    } catch (err: unknown) {
      setFetchError(errorText(err))
    } finally {
      setIsFetching(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Source selector */}
      <div className="flex items-center gap-2 border-b border-white/10 pb-4">
        <button
          type="button"
          onClick={() => setActiveTab('upload')}
          className={`cursor-pointer rounded-lg px-4 py-2 text-xs font-semibold transition-all ${
            activeTab === 'upload'
              ? 'bg-fuchsia-500/20 text-fuchsia-300 border border-fuchsia-500/40'
              : 'text-zinc-500 hover:text-zinc-300'
          }`}
        >
          Upload
        </button>
        <button
          type="button"
          onClick={() => setActiveTab('youtube')}
          className={`cursor-pointer rounded-lg px-4 py-2 text-xs font-semibold transition-all ${
            activeTab === 'youtube'
              ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40'
              : 'text-zinc-500 hover:text-zinc-300'
          }`}
        >
          YouTube
        </button>
      </div>

      {activeTab === 'upload' ? (
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <input
            ref={inputRef}
            type="file"
            accept="video/*,.mp4,.mov,.mkv,.webm,.avi,.m4v"
            className="hidden"
            onChange={(event) => {
              const file = event.target.files?.[0]
              if (file) void handleUpload(file)
              event.target.value = ''
            }}
          />
          <NavButton onClick={() => inputRef.current?.click()} loading={isUploading} className="py-3">
            {isUploading ? 'Uploading…' : 'Upload a clip'}
          </NavButton>
          {props.loading && !isUploading && (
            <span className="inline-flex items-center gap-2 text-sm text-zinc-400">
              <Spinner /> Loading your clips…
            </span>
          )}
          {uploadError && <p role="alert" className="text-sm text-red-300">{uploadError}</p>}
        </div>
      ) : (
        <div className="space-y-3">
          <div className="flex flex-col gap-3 sm:flex-row">
            <input
              type="url"
              placeholder="Paste a YouTube URL (e.g. https://youtu.be/...)"
              value={ytUrl}
              disabled={isFetching}
              onChange={(event) => setYtUrl(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter') void handleFetch()
              }}
              className="flex-1 rounded-xl border border-white/10 bg-black/50 px-4 py-3 text-xs text-white outline-none focus:border-cyan-500 focus:ring-1 focus:ring-cyan-500 disabled:opacity-50"
            />
            <NavButton onClick={() => void handleFetch()} disabled={!ytUrl.trim()} loading={isFetching} className="py-3">
              {isFetching ? 'Downloading…' : 'Get clip'}
            </NavButton>
          </div>

          {isFetching && (
            <p className="text-sm text-zinc-400" aria-live="polite">
              Downloading from YouTube. Long videos can take a minute or two.
            </p>
          )}
          {fetchError && (
            <div className="rounded-xl border border-red-500/30 bg-red-950/40 p-3 font-mono text-xs text-red-300">
              {fetchError}
            </div>
          )}
        </div>
      )}

      {/* Library grid */}
      {props.footage.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-white/10 bg-white/[0.01] px-6 py-12 text-center">
          <p className="text-xs uppercase tracking-wider text-zinc-400">No footage yet</p>
          <p className="mt-1 text-xs text-zinc-600">
            Upload clips or fetch from YouTube to cut across the beat grid.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 md:grid-cols-3">
          {props.footage.map((asset) => {
            const selectedIndex = props.selected.indexOf(asset.id)
            const isSelected = selectedIndex !== -1

            return (
              <div
                key={asset.id}
                onClick={() => props.onToggle(asset.id)}
                className={`group relative cursor-pointer overflow-hidden rounded-xl border p-4 transition-all duration-300 ${
                  isSelected
                    ? 'border-cyan-500/60 bg-cyan-500/10 shadow-[0_0_20px_rgba(6,182,212,0.15)]'
                    : 'border-white/10 bg-black/40 hover:border-white/20 hover:bg-white/[0.02]'
                }`}
              >
                <div className="flex items-start justify-between">
                  <div className="flex h-7 w-7 items-center justify-center rounded-lg border border-white/10 bg-white/5 font-mono text-xs font-bold text-zinc-400">
                    {isSelected ? <span className="text-cyan-400 font-bold">#{selectedIndex + 1}</span> : null}
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                      isSelected ? 'bg-cyan-400/20 text-cyan-300' : 'bg-white/5 text-zinc-500'
                    }`}
                  >
                    {isSelected ? 'Selected' : 'Select'}
                  </span>
                </div>

                <div className="mt-4 truncate font-display text-sm font-bold text-white">
                  {asset.filename}
                </div>

                <div className="mt-2 flex items-center gap-3 text-[11px] text-zinc-500">
                  <span>{(asset.size / (1024 * 1024)).toFixed(1)} MB</span>
                  <span className="text-zinc-400">{isSelected ? 'Click to remove' : 'Click to select'}</span>
                </div>
              </div>
            )
          })}
        </div>
      )}

      {props.selected.length > 1 && (
        <div className="rounded-xl border border-white/5 bg-white/5 px-4 py-3 text-xs text-zinc-400">
          Clips play in selection order across the beat grid.
        </div>
      )}
    </div>
  )
}