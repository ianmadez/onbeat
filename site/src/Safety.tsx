import { useRef } from 'react'

import data from './release.json'

/** A new release starts without `scan`, so an old result is never shown for it. */
const release: { version: string; sha256: string; scan?: { flagged: number; engines: number; date: string } } = data

/** The screenshot in `scan/`; without one there's no scan button. */
const SCAN = release.scan && Object.values(import.meta.glob<string>('./scan/virustotal.{png,jpg,jpeg,webp}', { eager: true, query: '?url', import: 'default' }))[0]
const REPORT = `https://www.virustotal.com/gui/file/${release.sha256}`

const NEVER = [
  { title: 'Upload your music', body: 'Your songs, clips, lyrics and finished videos stay in a folder on your computer.' },
  { title: 'Track you', body: 'No analytics and no usage reports. We switch off the reporting built into the libraries we use, too.' },
  { title: 'Ask who you are', body: 'No account, email, card or sign-in.' },
  { title: 'Sell or share anything', body: 'We don’t have your data, so there’s nothing to sell.' },
  { title: 'Show ads or add a watermark', body: 'Not in the app, not on your video.' },
  { title: 'Ask for admin rights', body: 'It installs in your own user folder.' },
]

const ONLINE = [
  'Setup: Python and its packages, the video engine and PyTorch, from GitHub, gyan.dev, PyPI and pytorch.org.',
  'The AI models that hear your lyrics, from Hugging Face and PyTorch. They then run on your computer.',
  'Fonts, when you search for or add one.',
  'YouTube, when you paste a link.',
  'GitHub, to see if there’s a newer version when you open it.',
]

export function Safety({ repo }: { repo: string }) {
  const scan = useRef<HTMLDialogElement>(null)
  return (
    <section id="safety" aria-labelledby="safety-h" className="scroll-mt-8 border-t border-white/10 py-20">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <h2 id="safety-h" className="text-3xl text-white sm:text-4xl">What Onbeat never does.</h2>
        <p className="max-w-md text-zinc-400">You’re putting unreleased music into this. Here’s exactly what happens to it.</p>
      </div>
      <ul className="mt-10 grid gap-x-10 gap-y-8 sm:grid-cols-2 lg:grid-cols-3">
        {NEVER.map((n) => (
          <li key={n.title} className="flex gap-3">
            <svg aria-hidden viewBox="0 0 16 16" className="mt-1.5 h-4 w-4 shrink-0 text-blue-2">
              <path d="M3 3l10 10M13 3L3 13" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
            </svg>
            <div>
              <h3 className="text-lg text-white">
                <span className="sr-only">Never: </span>
                {n.title}
              </h3>
              <p className="mt-1 leading-relaxed text-zinc-400">{n.body}</p>
            </div>
          </li>
        ))}
      </ul>

      <div className="mt-12 grid gap-5 lg:grid-cols-2">
        <div className="rounded-2xl bg-ink-2/80 p-6 ring-1 ring-white/10">
          <h3 className="text-xl text-white">When it goes online</h3>
          <ul className="mt-4 list-disc space-y-2 pl-5 leading-relaxed text-zinc-400 marker:text-zinc-600">
            {ONLINE.map((o) => (
              <li key={o}>{o}</li>
            ))}
          </ul>
        </div>
        <div className="flex flex-col rounded-2xl bg-ink-2/80 p-6 ring-1 ring-white/10">
          <h3 className="text-xl text-white">Check it yourself</h3>
          <p className="mt-4 leading-relaxed text-zinc-400">
            Every line of code is public. Windows may say it doesn’t recognise Onbeat, because we haven’t paid for a signing certificate yet. If you’re happy to go on,
            choose “More info”, then “Run anyway”.
          </p>
          <p className="mt-4 text-sm text-zinc-500">
            Onbeat.exe {release.version}, SHA-256
            <code className="mt-1 block font-mono text-xs break-all text-zinc-300 select-all">{release.sha256}</code>
          </p>
          <div className="mt-6 flex flex-wrap gap-3 lg:mt-auto lg:pt-6">
            {SCAN && (
              <button type="button" onClick={() => scan.current?.showModal()} className="btn-primary cursor-pointer rounded-xl px-5 py-2.5 text-sm font-semibold">
                See the virus scan: {release.scan?.flagged} of {release.scan?.engines} flagged it
              </button>
            )}
            <a href={repo} className="rounded-xl px-5 py-2.5 text-sm text-zinc-300 ring-1 ring-white/15 hover:text-white hover:ring-white/35">
              Read the code
            </a>
          </div>
        </div>
      </div>

      {SCAN && (
        <dialog
          ref={scan}
          aria-labelledby="scan-h"
          onClick={(e) => e.target === e.currentTarget && e.currentTarget.close()}
          className="m-auto max-h-[90dvh] w-[min(60rem,92vw)] overflow-auto rounded-2xl bg-ink-2 p-0 text-paper ring-1 ring-white/15 backdrop:bg-black/80"
        >
          <div className="p-5">
            <div className="flex items-center justify-between gap-4">
              <h3 id="scan-h" className="text-xl text-white">VirusTotal scan of Onbeat.exe {release.version}</h3>
              <button type="button" onClick={() => scan.current?.close()} className="cursor-pointer rounded-lg px-3 py-1.5 text-sm text-zinc-300 ring-1 ring-white/15 hover:text-white">
                Close
              </button>
            </div>
            <p className="mt-1 text-sm text-zinc-400">
              {release.scan?.flagged} of {release.scan?.engines} security vendors flagged it on {release.scan?.date}.
            </p>
            <img src={SCAN} loading="lazy" alt={`Screenshot of the VirusTotal report for Onbeat.exe ${release.version}`} className="mt-4 block h-auto w-full rounded-lg" />
            <a href={REPORT} target="_blank" rel="noreferrer" className="mt-4 inline-block text-sm text-blue-2 hover:underline">
              Open the live report on VirusTotal
            </a>
          </div>
        </dialog>
      )}
    </section>
  )
}
