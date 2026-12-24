import { useEffect, useRef, useState } from 'react'
import { Check, CircleAlert, CircleCheck, Film, Link2, Trash2, Upload } from 'lucide-react'

import { errorText, footageThumbUrl } from '../../services/api'
import type { AssetRef } from '../../types/timeline'
import { Spinner } from '../Wizard/fields'
import type { Moments } from '../../lib/project'
import { NavButton } from '../Wizard/StepShell'
import { MomentPicker } from './MomentPicker'

export interface FootageInputProps {
  footage: AssetRef[]
  loading: boolean
  selected: string[]
  onToggle: (id: string) => void
  onUpload: (file: File) => Promise<AssetRef | void> | void
  onFetchYouTube?: (url: string) => Promise<AssetRef | void> | void
  onDelete?: (id: string) => Promise<void> | void
  moments: Moments
  onMoments: (moments: Moments) => void
}

const looksLikeYouTube = (url: string) => /(youtube\.com|youtu\.be)\//i.test(url)

export function FootageInput(props: FootageInputProps) {
  const inputRef = useRef<HTMLInputElement | null>(null)
  const [ytUrl, setYtUrl] = useState('')
  const [busy, setBusy] = useState<'youtube' | 'upload' | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [added, setAdded] = useState<AssetRef | null>(null)
  const [deleting, setDeleting] = useState<string | null>(null)
  const cardRefs = useRef(new Map<string, HTMLButtonElement>())

  // Bring a just-added clip into view so it's obvious it arrived.
  useEffect(() => {
    if (added) cardRefs.current.get(added.id)?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }, [added, props.footage])

  const run = async (kind: 'youtube' | 'upload', job: () => Promise<AssetRef | void> | void) => {
    setBusy(kind)
    setError(null)
    setAdded(null)
    try {
      const asset = await job()
      if (asset) setAdded(asset)
      if (kind === 'youtube') setYtUrl('')
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(null)
    }
  }

  const fetchYt = () => {
    const url = ytUrl.trim()
    if (!url || !props.onFetchYouTube || busy) return
    if (!looksLikeYouTube(url)) {
      setError('That doesn’t look like a YouTube link. It should start with youtube.com or youtu.be.')
      return
    }
    void run('youtube', () => props.onFetchYouTube!(url))
  }

  return (
    <div className="space-y-6">
      {/* Add footage: link first, upload second */}
      <div className="space-y-3">
        <label htmlFor="yt-url" className="label">
          Paste a YouTube link
        </label>
        <div className="flex flex-col gap-2 sm:flex-row">
          <div className="relative flex-1">
            <Link2 size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-zinc-500" aria-hidden />
            <input
              id="yt-url"
              type="url"
              inputMode="url"
              placeholder="https://youtu.be/…"
              value={ytUrl}
              disabled={busy === 'youtube'}
              onChange={(e) => {
                setYtUrl(e.target.value)
                setError(null)
              }}
              onKeyDown={(e) => e.key === 'Enter' && fetchYt()}
              className="w-full rounded-xl bg-ink py-3 pl-9 pr-3 text-sm text-white ring-1 ring-white/10 outline-none placeholder:text-zinc-600 focus:ring-2 focus:ring-blue disabled:opacity-50"
            />
          </div>
          <NavButton onClick={fetchYt} disabled={!ytUrl.trim()} loading={busy === 'youtube'} className="py-3">
            {busy === 'youtube' ? 'Getting clip…' : 'Get clip'}
          </NavButton>
          <span className="self-center text-sm text-zinc-500">or</span>
          <input
            ref={inputRef}
            type="file"
            accept="video/*,.mp4,.mov,.mkv,.webm,.avi,.m4v"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0]
              if (file) void run('upload', () => props.onUpload(file))
              e.target.value = ''
            }}
          />
          <NavButton variant="secondary" onClick={() => inputRef.current?.click()} loading={busy === 'upload'} className="py-3">
            {busy !== 'upload' && <Upload size={16} aria-hidden />}
            {busy === 'upload' ? 'Uploading…' : 'Upload a clip'}
          </NavButton>
        </div>

        <div aria-live="polite">
          {busy === 'youtube' && (
            <p className="flex items-center gap-2 text-sm text-zinc-400">
              <Spinner /> Downloading from YouTube. Long videos can take a minute or two.
            </p>
          )}
          {added && !busy && (
            <p className="flex items-center gap-2 rounded-xl bg-emerald-500/10 px-4 py-3 text-sm text-emerald-200 ring-1 ring-emerald-400/30">
              <CircleCheck size={16} className="shrink-0" aria-hidden />
              Got it: <span className="truncate font-medium text-white">{added.filename}</span> is in your clips and selected.
            </p>
          )}
          {error && (
            <p role="alert" className="flex items-start gap-2 rounded-xl bg-red-500/10 px-4 py-3 text-sm text-red-200 ring-1 ring-red-400/30">
              <CircleAlert size={16} className="mt-0.5 shrink-0" aria-hidden /> {error}
            </p>
          )}
        </div>
      </div>

      {/* Library */}
      <section aria-labelledby="clips-h" className="space-y-3">
        <div className="flex items-baseline justify-between">
          <h3 id="clips-h" className="text-base text-white">
            Your clips
          </h3>
          <span className="text-xs text-zinc-500">
            {props.selected.length === 1
              ? '1 selected. One long video is plenty: every cut jumps to another moment in it.'
              : props.selected.length
                ? `${props.selected.length} selected, used in this order`
                : 'Tap clips to use them'}
          </span>
        </div>

        {props.loading ? (
          <p className="flex items-center gap-2 text-sm text-zinc-400">
            <Spinner /> Loading your clips…
          </p>
        ) : props.footage.length === 0 ? (
          <div className="flex flex-col items-center gap-2 rounded-2xl border border-dashed border-white/15 px-6 py-12 text-center">
            <Film size={22} className="text-zinc-500" aria-hidden />
            <p className="text-sm text-zinc-300">No clips yet</p>
            <p className="text-xs text-zinc-500">Paste a YouTube link or upload a video. It gets cut on the beat of your song.</p>
          </div>
        ) : (
          <ul className="grid grid-cols-2 gap-3 md:grid-cols-3">
            {props.footage.map((asset) => {
              const order = props.selected.indexOf(asset.id)
              const isSelected = order !== -1
              const isNew = added?.id === asset.id
              return (
                <li key={asset.id} className="group relative">
                  <button
                    ref={(el) => {
                      if (el) cardRefs.current.set(asset.id, el)
                      else cardRefs.current.delete(asset.id)
                    }}
                    type="button"
                    role="checkbox"
                    aria-checked={isSelected}
                    onClick={() => props.onToggle(asset.id)}
                    className={`block w-full overflow-hidden rounded-xl text-left transition ${
                      isSelected ? 'ring-2 ring-blue' : 'ring-1 ring-white/10 hover:ring-white/30'
                    } ${isNew ? 'animate-rise' : ''}`}
                  >
                    <span className="relative block aspect-video bg-ink-3">
                      <img src={footageThumbUrl(asset.id)} alt="" loading="lazy" className="h-full w-full object-cover" onError={(e) => (e.currentTarget.style.visibility = 'hidden')} />
                      {isSelected && (
                        <span className="absolute left-2 top-2 flex h-6 min-w-6 items-center justify-center rounded-full bg-blue px-1.5 text-xs font-semibold text-white">
                          {order + 1}
                        </span>
                      )}
                      {isNew && <span className="absolute right-2 top-2 rounded-full bg-emerald-500 px-2 py-0.5 text-[11px] font-semibold text-ink">New</span>}
                    </span>
                    <span className="flex items-center gap-2 px-3 py-2">
                      <span className={`flex h-4 w-4 shrink-0 items-center justify-center rounded ${isSelected ? 'bg-blue' : 'ring-1 ring-white/30'}`}>
                        {isSelected && <Check size={12} strokeWidth={3} aria-hidden />}
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm text-white">{asset.filename}</span>
                        <span className="block text-xs text-zinc-500">{(asset.size / (1024 * 1024)).toFixed(1)} MB</span>
                      </span>
                    </span>
                  </button>
                  {props.onDelete && (
                    <button
                      type="button"
                      aria-label={`Delete ${asset.filename}`}
                      disabled={deleting === asset.id}
                      onClick={async () => {
                        if (!window.confirm(`Delete “${asset.filename}” from your clips?`)) return
                        setDeleting(asset.id)
                        try {
                          await props.onDelete!(asset.id)
                        } catch (err) {
                          setError(errorText(err))
                        } finally {
                          setDeleting(null)
                          setAdded(null)
                        }
                      }}
                      className="absolute bottom-2 right-2 rounded-lg bg-ink/80 p-1.5 text-zinc-400 opacity-0 ring-1 ring-white/10 transition group-focus-within:opacity-100 group-hover:opacity-100 hover:text-red-300 disabled:opacity-100"
                    >
                      {deleting === asset.id ? <Spinner /> : <Trash2 size={14} aria-hidden />}
                    </button>
                  )}
                </li>
              )
            })}
          </ul>
        )}
      </section>

      {props.selected.length > 0 && (
        <section aria-labelledby="moments-h" className="space-y-3">
          <div>
            <h3 id="moments-h" className="text-base text-white">
              Favourite moments <span className="text-sm text-zinc-500">(optional)</span>
            </h3>
            <p className="text-xs text-zinc-500">Open a clip to star the bits you want. Otherwise Onbeat picks, and skips black and blurry stretches.</p>
          </div>
          {props.selected.flatMap((id) => {
            const asset = props.footage.find((f) => f.id === id)
            return asset
              ? [<MomentPicker key={id} asset={asset} marks={props.moments[id] ?? []} onMarks={(marks) => props.onMoments({ ...props.moments, [id]: marks })} />]
              : []
          })}
        </section>
      )}
    </div>
  )
}
