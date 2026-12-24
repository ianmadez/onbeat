import { useEffect, useState } from 'react'
import { Film, X } from 'lucide-react'

import { deleteProject, errorText, footageThumbUrl, listProjects, type ProjectSummary } from '../../services/api'
import { Spinner } from '../Wizard/fields'

const STEP_NAMES = ['Song', 'Footage', 'Style', 'Lyrics', 'Export']
const when = (iso: string) => new Date(iso).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })

/** Videos you were working on. Everything saves by itself. */
export function RecentProjects({ onOpen }: { onOpen: (id: string) => Promise<void> }) {
  const [projects, setProjects] = useState<ProjectSummary[]>([])
  const [opening, setOpening] = useState<string | null>(null)
  const [all, setAll] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let here = true
    listProjects()
      .then((found) => here && setProjects(found))
      .catch(() => undefined) // starting a new video still works
    return () => {
      here = false
    }
  }, [])

  if (projects.length === 0) return null
  return (
    <section aria-labelledby="recent-h" className="space-y-3">
      <h3 id="recent-h" className="text-base text-white">
        Carry on where you left off
      </h3>
      {error && (
        <p role="alert" className="text-sm text-red-300">
          {error}
        </p>
      )}
      <ul className="grid gap-3 sm:grid-cols-2">
        {(all ? projects : projects.slice(0, 6)).map((p) => (
          <li key={p.id} className="flex items-center rounded-xl bg-white/[0.04] ring-1 ring-white/10 hover:ring-white/30">
            <button
              type="button"
              disabled={opening !== null}
              onClick={async () => {
                setOpening(p.id)
                setError(null)
                try {
                  await onOpen(p.id)
                } catch (err) {
                  setError(errorText(err))
                  setOpening(null)
                }
              }}
              className="flex min-w-0 flex-1 items-center gap-3 p-2 text-left"
            >
              <span className="flex h-12 w-12 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-ink-3 text-zinc-500">
                {opening === p.id ? (
                  <Spinner />
                ) : p.footageId ? (
                  <img src={footageThumbUrl(p.footageId)} alt="" className="h-full w-full object-cover" onError={(e) => (e.currentTarget.style.visibility = 'hidden')} />
                ) : (
                  <Film size={18} aria-hidden />
                )}
              </span>
              <span className="min-w-0">
                <span className="block truncate text-sm text-white">{p.name}</span>
                <span className="block text-xs text-zinc-500">
                  {when(p.updatedAt)} · {STEP_NAMES[p.step - 1] ?? 'Song'}
                </span>
              </span>
            </button>
            <button
              type="button"
              aria-label={`Remove ${p.name} from this list`}
              onClick={async () => {
                if (!window.confirm(`Remove “${p.name}” from this list? Your song, clips and finished videos stay.`)) return
                try {
                  await deleteProject(p.id)
                  setProjects((list) => list.filter((x) => x.id !== p.id))
                } catch (err) {
                  setError(errorText(err))
                }
              }}
              className="p-3 text-zinc-500 hover:text-red-300"
            >
              <X size={14} aria-hidden />
            </button>
          </li>
        ))}
      </ul>
      {!all && projects.length > 6 && (
        <button type="button" onClick={() => setAll(true)} className="text-sm text-zinc-400 hover:text-white">
          Show all {projects.length}
        </button>
      )}
    </section>
  )
}
