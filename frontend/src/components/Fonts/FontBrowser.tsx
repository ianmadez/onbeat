import { useEffect, useRef, useState } from 'react'

import { register, useFonts } from '../../hooks/useFonts'
import { errorText, listSystemFonts, searchFonts, type CatalogFont, type InstalledFont } from '../../services/api'
import { Monitor, Search, Upload } from 'lucide-react'

import { Spinner } from '../Wizard/fields'

const CATEGORIES = [
  { id: '', label: 'All' },
  { id: 'display', label: 'Display' },
  { id: 'sans-serif', label: 'Sans' },
  { id: 'serif', label: 'Serif' },
  { id: 'handwriting', label: 'Handwritten' },
  { id: 'monospace', label: 'Mono' },
]

interface FontBrowserProps {
  label: string
  value: string
  onChange: (family: string) => void
}

/**
 * Pick a lyric font: your fonts (drawn in their own face), Google Fonts search
 * with one-click add, or upload a .ttf/.otf. Added fonts are cached on disk by
 * the backend and used by the export, so preview and video match.
 */
export function FontBrowser({ label, value, onChange }: FontBrowserProps) {
  const { fonts, loading, error, install, upload } = useFonts()
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState('')
  const [results, setResults] = useState<CatalogFont[]>([])
  const [searching, setSearching] = useState(false)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [uploading, setUploading] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const fileRef = useRef<HTMLInputElement>(null)
  const [panel, setPanel] = useState<'pc' | 'google' | null>(null)
  const showMore = panel === 'google'
  const [pcFonts, setPcFonts] = useState<InstalledFont[] | null>(null)
  const [pcError, setPcError] = useState<string | null>(null)
  const [pcQuery, setPcQuery] = useState('')

  useEffect(() => {
    if (panel !== 'pc' || pcFonts) return
    let live = true
    listSystemFonts()
      .then((list) => live && setPcFonts(list))
      .catch((err: unknown) => live && setPcError(errorText(err)))
    return () => {
      live = false
    }
  }, [panel, pcFonts])

  const pickPcFont = (font: InstalledFont) => {
    void register(font) // draw with the same file the export uses
    onChange(font.family)
    setMessage(`${font.family} selected.`)
  }

  useEffect(() => {
    if (!showMore) return // only search once the panel is open
    let live = true
    const id = window.setTimeout(() => {
      setSearching(true)
      searchFonts(query, category)
        .then((r) => live && setResults(r))
        .catch(() => live && setResults([]))
        .finally(() => live && setSearching(false))
    }, 250)
    return () => {
      live = false
      window.clearTimeout(id)
    }
  }, [query, category, showMore])

  const pcMatches = (pcFonts ?? []).filter((f) => f.family.toLowerCase().includes(pcQuery.trim().toLowerCase()))
  const fromPc = value && !loading && !fonts.some((f) => f.family === value)
  const installed = new Set(fonts.map((f) => f.family.toLowerCase()))

  const add = async (font: CatalogFont) => {
    setBusyId(font.id)
    setMessage(null)
    try {
      const added = await install(font.id)
      onChange(added.family)
      setMessage(`${added.family} added and selected.`)
    } catch (err) {
      setMessage(`Couldn't add ${font.family}: ${errorText(err)}`)
    } finally {
      setBusyId(null)
    }
  }

  const onFile = async (file: File | undefined) => {
    if (!file) return
    setMessage(null)
    setUploading(true)
    try {
      const added = await upload(file)
      onChange(added.family)
      setMessage(`${added.family} uploaded and selected.`)
    } catch (err) {
      setMessage(`Upload failed: ${errorText(err)}`)
    } finally {
      setUploading(false)
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  return (
    <fieldset className="space-y-4">
      <legend className="sr-only">{label}</legend>

      {/* Your fonts */}
      <div role="radiogroup" aria-label={`${label}: your fonts`} className="flex flex-wrap gap-2">
        {loading && <span className="text-sm text-zinc-500">Loading your fonts…</span>}
        {fonts.map((f) => {
          const active = f.family === value
          return (
            <button
              key={`${f.source}-${f.file}`}
              type="button"
              role="radio"
              aria-checked={active}
              onClick={() => onChange(f.family)}
              title={`${f.family} (${f.source === 'bundled' ? 'comes with Onbeat' : f.source === 'online' ? 'Google Fonts' : 'your upload'})`}
              className={`flex items-baseline gap-2 rounded-lg px-3 py-2 transition-colors ${
                active ? 'bg-blue text-white' : 'bg-white/[0.04] text-zinc-200 ring-1 ring-white/10 hover:ring-white/30'
              }`}
            >
              <span className="text-lg leading-none" style={{ fontFamily: `"${f.family}", sans-serif` }}>
                Aa
              </span>
              <span className="text-sm">{f.family}</span>
            </button>
          )
        })}
        {fromPc && (
          <span role="radio" aria-checked className="flex items-baseline gap-2 rounded-lg bg-blue px-3 py-2 text-white" title={`${value} (on this PC)`}>
            <span className="text-lg leading-none" style={{ fontFamily: `"${value}", sans-serif` }}>
              Aa
            </span>
            <span className="text-sm">{value}</span>
          </span>
        )}
        <button
          type="button"
          disabled={uploading}
          aria-busy={uploading || undefined}
          onClick={() => fileRef.current?.click()}
          className="rounded-lg px-3 py-2 text-sm text-zinc-300 border border-dashed border-white/25 hover:text-white hover:border-white/50"
        >
          {uploading ? (
            <span className="inline-flex items-center gap-2">
              <Spinner /> Uploading…
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5">
              <Upload size={14} aria-hidden /> Upload .ttf / .otf
            </span>
          )}
        </button>
        <button
          type="button"
          aria-expanded={panel === 'pc'}
          onClick={() => setPanel((v) => (v === 'pc' ? null : 'pc'))}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm transition ${panel === 'pc' ? 'bg-white text-ink' : 'text-zinc-300 ring-1 ring-white/15 hover:text-white'}`}
        >
          <Monitor size={14} aria-hidden /> On this PC
        </button>
        <button
          type="button"
          aria-expanded={showMore}
          onClick={() => setPanel((v) => (v === 'google' ? null : 'google'))}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm transition ${showMore ? 'bg-white text-ink' : 'text-zinc-300 ring-1 ring-white/15 hover:text-white'}`}
        >
          <Search size={14} aria-hidden /> Google Fonts
        </button>
        <input
          ref={fileRef}
          type="file"
          accept=".ttf,.otf,font/ttf,font/otf"
          className="sr-only"
          aria-label="Upload a font file"
          onChange={(e) => void onFile(e.target.files?.[0])}
        />
      </div>
      {error && <p className="text-sm text-amber-300">Couldn't load your fonts ({error}). Is the backend running?</p>}

      {panel === 'pc' && (
        <div className="rounded-xl bg-ink-2 ring-1 ring-white/10">
          <div className="border-b border-white/10 p-3">
            <input
              type="search"
              value={pcQuery}
              onChange={(e) => setPcQuery(e.target.value)}
              aria-label="Search the fonts on this PC"
              placeholder="Search the fonts on this PC…"
              className="w-full rounded-lg bg-ink px-3 py-2 text-sm text-white placeholder:text-zinc-500 ring-1 ring-white/10 outline-none focus:ring-blue"
            />
          </div>
          {pcError ? (
            <p className="p-4 text-sm text-amber-300">Couldn’t read this PC’s fonts: {pcError}</p>
          ) : pcFonts === null ? (
            <p className="flex items-center gap-2 p-4 text-sm text-zinc-400">
              <Spinner /> Looking through your fonts…
            </p>
          ) : pcMatches.length === 0 ? (
            <p className="p-4 text-sm text-zinc-500">No match. If the font is a file you downloaded, use Upload.</p>
          ) : (
            <ul className="grid max-h-64 overflow-y-auto p-2 sm:grid-cols-2">
              {pcMatches.map((f) => (
                <li key={f.family}>
                  <button
                    type="button"
                    aria-pressed={f.family === value}
                    onClick={() => pickPcFont(f)}
                    className={`flex w-full items-baseline gap-3 rounded-lg px-3 py-2 text-left ${f.family === value ? 'bg-blue text-white' : 'text-zinc-200 hover:bg-white/[0.06]'}`}
                  >
                    <span className="text-lg leading-none" style={{ fontFamily: `"${f.family}", sans-serif` }}>
                      Aa
                    </span>
                    <span className="truncate text-sm">{f.family}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {/* Google Fonts, opened on demand */}
      {showMore && (
      <div id="more-fonts" className="rounded-xl bg-ink-2 ring-1 ring-white/10">
        <div className="flex flex-col gap-2 border-b border-white/10 p-3 sm:flex-row sm:items-center">
          <label className="relative flex-1">
            <span className="sr-only">Search Google Fonts</span>
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search Google Fonts…"
              className="w-full rounded-lg bg-ink px-3 py-2 text-sm text-white placeholder:text-zinc-500 ring-1 ring-white/10 outline-none focus:ring-blue"
            />
          </label>
          <div className="flex flex-wrap gap-1" role="group" aria-label="Font category">
            {CATEGORIES.map((c) => (
              <button
                key={c.id || 'all'}
                type="button"
                aria-pressed={category === c.id}
                onClick={() => setCategory(c.id)}
                className={`rounded-md px-2.5 py-1 text-xs transition-colors ${
                  category === c.id ? 'bg-white text-ink' : 'text-zinc-400 hover:text-white'
                }`}
              >
                {c.label}
              </button>
            ))}
          </div>
        </div>
        <ul className="max-h-64 divide-y divide-white/5 overflow-y-auto" aria-busy={searching}>
          {searching && results.length === 0 && (
            <li className="flex items-center gap-2 p-4 text-sm text-zinc-400">
              <Spinner /> Searching fonts…
            </li>
          )}
          {results.length === 0 && !searching && (
            <li className="p-4 text-sm text-zinc-500">
              {query ? `No fonts match “${query}”.` : 'Font list unavailable offline. Your fonts above still work.'}
            </li>
          )}
          {results.map((f) => {
            const have = installed.has(f.family.toLowerCase())
            return (
              <li key={f.id} className="flex items-center justify-between gap-3 px-3 py-2.5">
                <span className="min-w-0">
                  <span className="block truncate text-sm text-white">{f.family}</span>
                  <span className="text-xs text-zinc-500">{f.category}</span>
                </span>
                {have ? (
                  <button type="button" onClick={() => onChange(f.family)} className="shrink-0 rounded-md px-3 py-1.5 text-xs text-zinc-300 ring-1 ring-white/15 hover:text-white">
                    {value === f.family ? 'Selected' : 'Use'}
                  </button>
                ) : (
                  <button
                    type="button"
                    disabled={busyId !== null}
                    onClick={() => void add(f)}
                    className="btn-primary inline-flex shrink-0 items-center gap-2 rounded-md px-3 py-1.5 text-xs font-medium disabled:opacity-50"
                  >
                    {busyId === f.id ? <Spinner /> : null}
                    {busyId === f.id ? 'Adding…' : 'Add'}
                  </button>
                )}
              </li>
            )
          })}
        </ul>
      </div>
      )}
      <p aria-live="polite" className="text-sm text-zinc-400 empty:hidden">
        {message}
      </p>
    </fieldset>
  )
}
