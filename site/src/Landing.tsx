import { LyricPreview } from '@app/components/Lyric/LyricPreview'
import { PRESETS } from '@app/components/Lyric/presets'

import { Developers, Roadmap } from './Roadmap'
import { ReelsDemo } from './ReelsDemo'
import { Safety } from './Safety'
import release from './release.json'

const REPO = 'https://github.com/ianmadez/onbeat'
const KOFI = 'https://ko-fi.com/ianmadezoss'
const DOWNLOAD = `${REPO}/releases/latest/download/Onbeat.exe`
const ZIP = `${REPO}/releases/latest/download/Onbeat.zip`

const STEPS = [
  { n: '01', title: 'Skip the subscription.', body: 'Download one small file. No account, no free trial, no “Pro” tier waiting to ambush you at export.' },
  { n: '02', title: 'Double-click. Walk away.', body: 'It sets itself up while you pick your song and footage. After that it opens in seconds, on your own machine.' },
  { n: '03', title: 'Feed it your song.', body: 'Your track, any clip, and it cuts on your beat. No watermark, no upload, nobody taking a cut of your views.' },
]

const FEATURES = [
  { title: 'Cuts that hit', body: 'Your song’s beats drive the edit. Shots change on the hardest hits, and you can star the moments you want in.' },
  { title: 'Words land when you sing them', body: 'Lyrics are transcribed word by word and appear the moment they’re sung. Fix any word, make it big or give it its own font.' },
  { title: '1,900 fonts, or your own', body: 'Search Google Fonts inside the app or drop in a .ttf. The preview uses the same file as the export.' },
  { title: 'Every shape', body: 'Tall for Reels, square for the feed, wide for YouTube. Save any frame as the cover.' },
]

const FAQ = [
  { q: 'Is it really free?', a: 'Yes. No account, no watermark, no subscription. It’s open source. If it helps you, a Ko-fi tip keeps it growing.' },
  { q: 'What footage can I use?', a: 'Your own clips, or a YouTube link to a video you have the rights to use.' },
  { q: 'What do I need?', a: 'Windows 10 or 11 and 8 GB of RAM. Setup uses about 2.5 GB of disk without an NVIDIA GPU or about 5 GB with one, plus about 1 GB of AI models on your first song. A GPU makes analysis faster but isn’t required. Mac is on the roadmap.' },
  { q: 'How do I remove it?', a: 'Delete the folder %LOCALAPPDATA%\\Onbeat and the Onbeat entry in the Start menu. Your songs and videos are in that folder, so save what you want to keep first. The AI models are in the .cache folder of your user folder.' },
  { q: 'Which apps is it for?', a: 'It exports 1080p MP4s: tall (9:16) for Reels, TikTok and Shorts, square (1:1) for the feed and wide (16:9) for YouTube.' },
]

function PrimaryCta({ className = '' }: { className?: string }) {
  return (
    <a href={DOWNLOAD} className={`btn-primary inline-flex items-center justify-center rounded-xl px-6 py-3 text-base font-semibold ${className}`}>
      Download Onbeat.exe
    </a>
  )
}

export function Landing() {
  return (
    <div className="grain relative min-h-screen overflow-x-hidden bg-ink text-paper">
      {/* faint beat-grid, same as the app */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 opacity-[0.35]"
        style={{
          backgroundImage: 'repeating-linear-gradient(90deg, rgba(255,255,255,0.035) 0 1px, transparent 1px 96px)',
          maskImage: 'linear-gradient(to bottom, black, transparent 60%)',
        }}
      />

      <div className="relative mx-auto max-w-6xl px-4 sm:px-8">
        <header className="flex items-center justify-between py-6">
          <a href="/" className="flex items-center gap-3" aria-label="Onbeat home">
            <span aria-hidden className="flex h-9 w-9 items-center justify-center rounded-lg bg-white">
              <span className="h-2.5 w-2.5 rounded-full bg-ink" style={{ animation: 'beat 0.414s ease-out infinite' }} />
            </span>
            <span className="font-display text-2xl font-semibold tracking-tight text-white">onbeat</span>
          </a>
          <nav className="flex items-center gap-2 text-sm">
            <a href="#safety" className="hidden rounded-lg px-3 py-2 text-zinc-300 hover:text-white sm:inline">Safety</a>
            <a href="#roadmap" className="hidden rounded-lg px-3 py-2 text-zinc-300 hover:text-white sm:inline">Roadmap</a>
            <a href="#developers" className="hidden rounded-lg px-3 py-2 text-zinc-300 hover:text-white sm:inline">Developers</a>
            <a href={REPO} className="rounded-lg px-3 py-2 text-zinc-300 hover:text-white">GitHub</a>
            <a href={KOFI} className="rounded-lg px-3 py-2 text-zinc-300 ring-1 ring-white/15 hover:text-white hover:ring-white/35">Support on Ko-fi</a>
          </nav>
        </header>

        {/* Hero */}
        <section className="grid items-start gap-12 pt-4 pb-24 lg:grid-cols-[1.1fr_0.9fr] lg:pt-6">
          <div className="animate-rise lg:pt-8">
            <p className="label">Free · open source · runs on your computer</p>
            <h1 className="mt-4 text-5xl leading-[1.02] text-white sm:text-6xl lg:text-7xl">
              Your lyrics,
              <br />
              <span className="bg-gradient-to-r from-blue to-blue-2 bg-clip-text text-transparent">on the beat.</span>
            </h1>
            <p className="mt-6 max-w-lg border-l-2 border-blue pl-4 text-[15px] leading-relaxed text-zinc-300">
              I made Onbeat because every lyric-reel maker I found charged around $25 before you could export a thing. That’s a lot when you’re a
              struggling artist just trying to get heard. So this one’s free, runs on your own computer, and I want it to actually be useful.
              <span className="mt-1 block text-sm text-zinc-500">Ian, the guy who made it</span>
            </p>
            <p className="mt-6 max-w-lg text-lg leading-relaxed text-zinc-300">
              Drop in your song and any footage. Onbeat finds the beat, writes out your lyrics and cuts a 9:16 lyric video that hits on every bar. Ready for Reels, TikTok and Shorts.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <PrimaryCta />
              <a href="#how" className="rounded-xl px-5 py-3 text-base text-zinc-300 ring-1 ring-white/15 hover:text-white hover:ring-white/35">
                How it works
              </a>
            </div>
            <p className="mt-4 text-sm text-zinc-500">
              Version {release.version} for Windows 10 and 11, about 2 MB. Prefer a folder you can move? <a href={ZIP} className="text-zinc-300 underline underline-offset-2 hover:text-white">Get the zip</a>.
            </p>
          </div>
          <ReelsDemo />
        </section>

        {/* How it works */}
        <section id="how" aria-labelledby="how-h" className="border-t border-white/10 py-20">
          <h2 id="how-h" className="text-3xl text-white sm:text-4xl">Labels pay editors. You get three clicks.</h2>
          <ol className="mt-10 grid gap-8 md:grid-cols-3">
            {STEPS.map((s) => (
              <li key={s.n} className="relative">
                <span aria-hidden className="numeral-outline font-display text-7xl leading-none font-bold">{s.n}</span>
                <h3 className="mt-3 text-xl text-white">{s.title}</h3>
                <p className="mt-2 leading-relaxed text-zinc-400">{s.body}</p>
              </li>
            ))}
          </ol>
        </section>

        {/* Inside the app */}
        <section aria-labelledby="app-h" className="border-t border-white/10 py-20">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <h2 id="app-h" className="text-3xl text-white sm:text-4xl">What you’re actually clicking.</h2>
            <p className="max-w-md text-zinc-400">Five steps down the left, your video live on the right. That’s the whole app.</p>
          </div>
          <div className="mt-10 grid gap-5 lg:grid-cols-[1.6fr_1fr]">
            <figure className="overflow-hidden rounded-2xl ring-1 ring-white/10">
              <img src="/screens/step-3-style.webp" width={1600} height={1100} loading="lazy" alt="Onbeat's Style step: five lyric styles, a font picker with Google Fonts search, and a live Reels-style preview" className="block h-auto w-full" />
            </figure>
            <figure className="overflow-hidden rounded-2xl ring-1 ring-white/10">
              <img src="/screens/step-1-song.webp" width={1600} height={1100} loading="lazy" alt="Onbeat's first step: choose your song, with the lyric preview playing on the right" className="block h-full w-full object-cover object-left-top" />
            </figure>
          </div>
        </section>

        {/* Styles */}
        <section aria-labelledby="styles-h" className="border-t border-white/10 py-20">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <h2 id="styles-h" className="text-3xl text-white sm:text-4xl">Five looks. Any font.</h2>
            <p className="max-w-md text-zinc-400">Every style moves with your vocal and works with whatever font you choose.</p>
          </div>
          <ul className="mt-10 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
            {PRESETS.map((p) => (
              <li key={p.id}>
                <LyricPreview preset={p.id} fontFamily="Outfit" compact className="rounded-xl ring-1 ring-white/10" />
                <h3 className="mt-3 font-sans text-base font-semibold tracking-normal text-white">{p.name}</h3>
                <p className="mt-1 text-sm leading-snug text-zinc-500">{p.blurb}</p>
              </li>
            ))}
          </ul>
        </section>

        {/* Features */}
        <section aria-label="Features" className="grid gap-x-10 gap-y-10 border-t border-white/10 py-20 md:grid-cols-2">
          {FEATURES.map((f) => (
            <div key={f.title} className="flex gap-4">
              <span aria-hidden className="mt-2 h-2 w-2 shrink-0 rounded-full bg-acid" />
              <div>
                <h3 className="text-xl text-white">{f.title}</h3>
                <p className="mt-2 leading-relaxed text-zinc-400">{f.body}</p>
              </div>
            </div>
          ))}
        </section>

        <Safety repo={REPO} />
        <Roadmap />
        <Developers repo={REPO} />

        {/* FAQ */}
        <section aria-labelledby="faq-h" className="border-t border-white/10 py-20">
          <h2 id="faq-h" className="text-3xl text-white sm:text-4xl">Questions</h2>
          <div className="mt-8 divide-y divide-white/10 rounded-2xl bg-ink-2/80 ring-1 ring-white/10">
            {FAQ.map((f) => (
              <details key={f.q} className="group px-5 py-4">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-4 text-lg text-white">
                  {f.q}
                  <span aria-hidden className="text-zinc-500 transition-transform group-open:rotate-45">+</span>
                </summary>
                <p className="mt-2 max-w-2xl leading-relaxed text-zinc-400">{f.a}</p>
              </details>
            ))}
          </div>
        </section>

        {/* Closing CTA */}
        <section className="border-t border-white/10 py-24 text-center">
          <h2 className="text-4xl text-white sm:text-5xl">Make the video your song deserves.</h2>
          <div className="mt-8 flex flex-wrap justify-center gap-3">
            <PrimaryCta />
            <a href={KOFI} className="rounded-xl px-5 py-3 text-base text-zinc-300 ring-1 ring-white/15 hover:text-white hover:ring-white/35">
              Buy me a coffee on Ko-fi
            </a>
          </div>
        </section>

        <footer className="flex flex-wrap items-center justify-between gap-4 border-t border-white/10 py-8 text-sm text-zinc-500">
          <span>Onbeat · free and open source</span>
          <span className="flex gap-4">
            <a href={REPO} className="hover:text-white">Source</a>
            <a href="#safety" className="hover:text-white">Safety and privacy</a>
            <a href={`${REPO}/issues`} className="hover:text-white">Report a problem</a>
            <a href={KOFI} className="hover:text-white">Ko-fi</a>
          </span>
        </footer>
      </div>
    </div>
  )
}
