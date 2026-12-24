import { useEffect, useState } from 'react'

import { getSetup, type SetupInfo } from '../../services/api'

/** Set by the desktop app's window; missing in a normal browser. */
type Desktop = Window & { ipc?: { postMessage: (message: string) => void } }

/** In the header: what's still installing, or the button for a new version. */
export function SetupStatus() {
  const [info, setInfo] = useState<SetupInfo | null>(null)
  useEffect(() => {
    let timer = 0
    let here = true
    const look = () => {
      getSetup()
        .then((found) => {
          if (here) setInfo(found)
          return found.ready ? 60_000 : 2000
        })
        .catch(() => 10_000)
        .then((wait) => {
          if (here) timer = window.setTimeout(look, wait)
        })
    }
    look()
    return () => {
      here = false
      window.clearTimeout(timer)
    }
  }, [])

  const ipc = (window as Desktop).ipc
  if (info && !info.ready) {
    return (
      <span role="status" className="max-w-72 text-xs text-zinc-400" title="You can pick your song, footage and style meanwhile.">
        {info.text || 'Getting the audio AI ready'}
        {info.progress !== null && ` · ${Math.round(info.progress * 100)}%`}
      </span>
    )
  }
  if (!info?.update || !ipc) return null
  return (
    <button
      type="button"
      onClick={() => {
        if (info.busy && !window.confirm('Onbeat is still making your video. Updating stops it. Update anyway?')) return
        ipc.postMessage('update')
      }}
      className="rounded-lg px-3 py-1.5 text-xs text-white ring-1 ring-white/20 hover:ring-white/50"
    >
      Update to {info.update}
    </button>
  )
}
