import { useEffect, useRef, useState } from 'react'
import { CircleAlert, Download, Play, Trash2, X } from 'lucide-react'

import { deleteFinishedVideo, errorText, finishedThumbUrl, listFinishedVideos, renderDownloadUrl, renderVideoUrl } from '../../services/api'
import type { FinishedVideo } from '../../types/timeline'
import { VideoPlayer } from '../VideoPlayer/VideoPlayer'
import { Spinner } from '../Wizard/fields'
import { NavButton } from '../Wizard/StepShell'

const when = (iso: string) => {
  const date = new Date(iso)
  return Number.isNaN(date.getTime()) ? '' : date.toLocaleString(undefined, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}

const about = (v: FinishedVideo) => [when(v.createdAt), v.duration ? `${Math.round(v.duration)}s` : '', `${(v.size / 1024 / 1024).toFixed(1)} MB`].filter(Boolean).join(' · ')

/** Every video exported so far: watch, download or delete it. */
export function FinishedVideos({ onMake }: { onMake: () => void }) {
  const [videos, setVideos] = useState<FinishedVideo[] | null>(null)
  const [playing, setPlaying] = useState<FinishedVideo | null>(null)
  const [deleting, setDeleting] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const playerRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    let here = true
    listFinishedVideos()
      .then((list) => here && setVideos(list))
      .catch((err: unknown) => here && setError(errorText(err)))
    return () => {
      here = false
    }
  }, [])

  useEffect(() => {
    if (playing) playerRef.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }, [playing])

  const remove = async (video: FinishedVideo) => {
    if (!window.confirm(`Delete this video of “${video.title}” (${when(video.createdAt)})? The MP4 is deleted from Onbeat for good.`)) return
    setPlaying((now) => (now?.id === video.id ? null : now)) // an open player keeps the file locked
    setDeleting(video.id)
    setError(null)
    try {
      await deleteFinishedVideo(video.id)
      setVideos((list) => list?.filter((v) => v.id !== video.id) ?? null)
    } catch (err) {
      setError(errorText(err))
    } finally {
      setDeleting(null)
    }
  }

  return (
    <section aria-labelledby="videos-h" className="animate-rise rounded-2xl bg-ink-2/90 px-6 py-7 ring-1 ring-white/10 sm:px-9 sm:py-9">
      <h2 id="videos-h" className="text-3xl text-white sm:text-4xl">
        Finished videos
      </h2>
      <p className="mt-2 mb-6 text-[15px] text-zinc-400">Every MP4 you’ve made, newest first.</p>

      {error && (
        <p role="alert" className="mb-5 flex items-start gap-2 rounded-xl bg-red-500/10 px-4 py-3 text-sm text-red-200 ring-1 ring-red-400/30">
          <CircleAlert size={16} className="mt-0.5 shrink-0" aria-hidden /> {error}
        </p>
      )}

      {playing && (
        <div ref={playerRef} className="mb-6 flex flex-col items-center gap-4 rounded-2xl bg-white/[0.03] p-6 ring-1 ring-white/10">
          <VideoPlayer key={playing.id} src={renderVideoUrl(playing.id)} poster={finishedThumbUrl(playing.id)} autoPlay />
          <p className="text-center text-sm text-zinc-300">
            {playing.title} <span className="block text-xs text-zinc-500">{about(playing)}</span>
          </p>
          <div className="flex flex-wrap justify-center gap-2">
            <a href={renderDownloadUrl(playing.id)} download className="btn-primary inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm font-semibold">
              <Download size={16} aria-hidden /> Download MP4
            </a>
            <NavButton variant="ghost" onClick={() => setPlaying(null)}>
              <X size={16} aria-hidden /> Close
            </NavButton>
          </div>
        </div>
      )}

      {videos === null && !error ? (
        <p className="flex items-center gap-3 py-10 text-sm text-zinc-400">
          <Spinner /> Loading your videos…
        </p>
      ) : videos?.length === 0 ? (
        <div className="flex flex-col items-center gap-4 rounded-xl bg-white/[0.03] px-4 py-12 text-center text-sm text-zinc-400 ring-1 ring-white/10">
          Nothing here yet. Videos show up as soon as you make the MP4.
          <NavButton onClick={onMake}>Make a video</NavButton>
        </div>
      ) : (
        <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
          {videos?.map((video) => (
            <li key={video.id} className={`overflow-hidden rounded-xl bg-white/[0.03] ${playing?.id === video.id ? 'ring-2 ring-blue' : 'ring-1 ring-white/10'}`}>
              <button type="button" onClick={() => setPlaying(video)} aria-label={`Play ${video.title}, ${when(video.createdAt)}`} className="group relative block aspect-[9/16] w-full bg-ink-3">
                <img src={finishedThumbUrl(video.id)} alt="" loading="lazy" className="h-full w-full object-cover" onError={(e) => (e.currentTarget.style.visibility = 'hidden')} />
                <span className="absolute inset-0 flex items-center justify-center">
                  <span className="rounded-full bg-ink/70 p-3 text-white ring-1 ring-white/20 transition group-hover:bg-blue">
                    <Play size={18} aria-hidden />
                  </span>
                </span>
              </button>
              <div className="space-y-2 p-3">
                <div>
                  <p className="truncate text-sm text-white" title={video.title}>
                    {video.title}
                  </p>
                  {video.lyrics && <p className="truncate text-xs text-zinc-400">“{video.lyrics}”</p>}
                  <p className="text-xs text-zinc-500">{about(video)}</p>
                </div>
                <div className="flex items-center justify-between">
                  <a href={renderDownloadUrl(video.id)} download className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs text-zinc-200 ring-1 ring-white/15 hover:text-white">
                    <Download size={13} aria-hidden /> Download
                  </a>
                  <button
                    type="button"
                    aria-label={`Delete ${video.title}, ${when(video.createdAt)}`}
                    disabled={deleting !== null}
                    onClick={() => void remove(video)}
                    className="rounded-lg p-1.5 text-zinc-500 hover:text-red-300 disabled:opacity-50"
                  >
                    {deleting === video.id ? <Spinner /> : <Trash2 size={14} aria-hidden />}
                  </button>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
