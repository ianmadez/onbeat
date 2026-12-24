import { useState } from 'react'
import { Download, Image } from 'lucide-react'

import { coverUrl, finishedThumbUrl, renderDownloadUrl, renderVideoUrl } from '../../services/api'
import { VideoPlayer } from './VideoPlayer'

/** A finished MP4: watch it, download it, or save the frame it's stopped on as a cover. */
export function ExportedVideo({ id, width, height, autoPlay }: { id: string; width: number; height: number; autoPlay?: boolean }) {
  const [at, setAt] = useState(0)
  return (
    <div className="flex w-full flex-col items-center gap-4">
      <VideoPlayer src={renderVideoUrl(id)} poster={finishedThumbUrl(id)} width={width} height={height} autoPlay={autoPlay} onTime={setAt} />
      <div className="flex flex-wrap justify-center gap-2">
        <a href={renderDownloadUrl(id)} download className="btn-primary inline-flex items-center gap-2 rounded-xl px-6 py-3 text-sm font-semibold">
          <Download size={16} aria-hidden /> Download MP4
        </a>
        <a
          href={coverUrl(id, at)}
          download
          className="inline-flex items-center gap-2 rounded-xl bg-white/[0.06] px-5 py-3 text-sm font-semibold text-zinc-100 ring-1 ring-white/15 hover:bg-white/[0.1]"
        >
          <Image size={16} aria-hidden /> Save this frame as the cover
        </a>
      </div>
      <p className="text-xs text-zinc-500">Pause the video on the frame you want for the cover.</p>
    </div>
  )
}
