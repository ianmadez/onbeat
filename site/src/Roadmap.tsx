/**
 * Landing-page roadmap (flowchart) and the call for developers.
 * The chart is an ordered list so it reads correctly without the visuals;
 * connectors are decorative.
 */

type Stage = {
  id: string
  when: string
  title: string
  tone: 'done' | 'next' | 'then' | 'dream'
  items: { title: string; body: string }[]
}

const SHIPPED: Stage = {
  id: 'shipped',
  when: 'Shipped',
  title: 'Working today',
  tone: 'done',
  items: [
    { title: '5 lyric styles', body: 'Accent build, hero word, echo stack, confetti, grain stamp.' },
    { title: 'Cuts on the hardest hits', body: 'With favourite moments and a shuffle for a different edit.' },
    { title: 'Your colours', body: 'Palettes for every style, and big words where you want them.' },
    { title: 'Tall, square and wide', body: '9:16, 1:1 and 16:9, plus a cover image.' },
    { title: 'Split-word pops', body: '“mother” then “fuckers”, landing like you rap it.' },
    { title: '1,900 fonts, one Onbeat.exe', body: 'No account, no watermark.' },
  ],
}

const NEXT: Stage = {
  id: 'next',
  when: 'Next',
  title: 'More looks, more control',
  tone: 'next',
  items: [
    { title: 'A bigger style library', body: 'New lyric styles every release, including ones made by the community.' },
    { title: 'Deeper customization', body: 'Placement and timing you can drag around, for every style.' },
    { title: 'Save your look', body: 'Keep your own style presets and reuse them on every song.' },
  ],
}

const BRANCHES: Stage[] = [
  {
    id: 'batch',
    when: 'Then',
    title: 'Multi-week drops',
    tone: 'then',
    items: [
      { title: 'A month of reels at once', body: 'Pick a release date and get weeks of posts from one song: different hooks, styles and clips, all generated together instead of one by one.' },
      { title: 'Rollout calendar', body: 'See what goes out when, swap any reel before it ships.' },
    ],
  },
  {
    id: 'match',
    when: 'Then',
    title: 'Matched to your video',
    tone: 'then',
    items: [
      { title: 'Style that fits the footage', body: 'Colours pulled from your clips, text placed where it won’t cover faces.' },
      { title: 'Cuts on the action', body: 'Edits that land on motion in the video as well as the beat.' },
    ],
  },
]

const DREAMING: Stage = {
  id: 'dream',
  when: 'Dreaming',
  title: 'Where it could go',
  tone: 'dream',
  items: [
    { title: 'Hook finder', body: 'Onbeat picks the strongest 15 seconds of your song.' },
    { title: 'Stem-reactive effects', body: 'Drums flash, 808s shake, vocals glow.' },
    { title: 'Caption files', body: '.srt for YouTube.' },
    { title: 'Mac app', body: 'Same one-click setup on macOS.' },
    { title: 'Translated lyric captions', body: 'Reach fans who don’t speak your language.' },
    { title: 'Community style gallery', body: 'Browse and install styles other artists made.' },
  ],
}

const TONE = {
  done: { dot: 'bg-acid', ring: 'ring-white/15', when: 'text-acid' },
  next: { dot: 'bg-blue-2', ring: 'ring-blue/50', when: 'text-blue-2' },
  then: { dot: 'bg-volt', ring: 'ring-volt/40', when: 'text-volt' },
  dream: { dot: 'bg-zinc-500', ring: 'ring-white/10', when: 'text-zinc-400' },
}

function StageCard({ stage, className = '' }: { stage: Stage; className?: string }) {
  const tone = TONE[stage.tone]
  return (
    <section aria-labelledby={`rm-${stage.id}`} className={`rounded-2xl bg-ink-2/80 p-5 ring-1 ${tone.ring} ${className}`}>
      <p className={`label !text-[10.5px] ${tone.when}`}>
        <span aria-hidden className={`mr-2 inline-block h-1.5 w-1.5 rounded-full align-middle ${tone.dot}`} />
        {stage.when}
      </p>
      <h3 id={`rm-${stage.id}`} className="mt-2 text-xl text-white">
        {stage.title}
      </h3>
      <ul className="mt-4 space-y-3">
        {stage.items.map((it) => (
          <li key={it.title}>
            <span className="block text-sm font-semibold text-zinc-100">{it.title}</span>
            <span className="block text-sm leading-snug text-zinc-400">{it.body}</span>
          </li>
        ))}
      </ul>
    </section>
  )
}

/** Decorative arrow between stages: down on mobile, right on desktop. */
function Arrow({ split = false }: { split?: boolean }) {
  return (
    <div aria-hidden className="flex items-center justify-center py-2 lg:py-0">
      <svg viewBox="0 0 40 40" className="h-8 w-8 rotate-90 text-white/30 lg:rotate-0">
        {split ? (
          <g fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
            <path d="M4 20h12c6 0 8-10 14-10h6M16 20c6 0 8 10 14 10h6" />
            <path d="M32 6l4 4-4 4M32 26l4 4-4 4" />
          </g>
        ) : (
          <g fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
            <path d="M4 20h30M28 14l6 6-6 6" />
          </g>
        )}
      </svg>
    </div>
  )
}

export function Roadmap() {
  return (
    <section id="roadmap" aria-labelledby="roadmap-h" className="scroll-mt-8 border-t border-white/10 py-20">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <h2 id="roadmap-h" className="text-3xl text-white sm:text-4xl">Where Onbeat is going.</h2>
        <p className="max-w-md text-zinc-400">Free forever, built in the open. Tips on Ko-fi and code from contributors decide how fast.</p>
      </div>

      <ol className="mt-10 grid items-stretch lg:grid-cols-[1fr_40px_1fr_40px_1.15fr_40px_1fr]">
        <li className="contents">
          <StageCard stage={SHIPPED} />
          <Arrow />
        </li>
        <li className="contents">
          <StageCard stage={NEXT} />
          <Arrow split />
        </li>
        <li className="flex flex-col gap-3">
          {BRANCHES.map((b) => (
            <StageCard key={b.id} stage={b} className="flex-1" />
          ))}
        </li>
        <li className="contents">
          <Arrow />
          <StageCard stage={DREAMING} />
        </li>
      </ol>
    </section>
  )
}

const ASKS = [
  { title: 'Lyric styles', body: 'If you can hear how a flow should look on screen, design a style. Each one is a Python function (libass) plus a matching browser preview. There’s a guide.' },
  { title: 'Beat and flow detection', body: 'Downbeats, onset strength, syllable timing. Better rhythm data makes every cut and word land harder.' },
  { title: 'Footage matching', body: 'Colour extraction, face and motion detection so text and cuts react to the video.' },
  { title: 'Mac and Linux packaging', body: 'Port the one-click installer so more artists can use it.' },
  { title: 'Testing on real machines', body: 'Old laptops, different GPUs, weird audio files. Bug reports with a song that breaks it are gold.' },
  { title: 'Design, docs and translations', body: 'Style thumbnails, clearer guides and the app in more languages.' },
]

export function Developers({ repo }: { repo: string }) {
  return (
    <section id="developers" aria-labelledby="dev-h" className="scroll-mt-8 border-t border-white/10 py-20">
      <div className="grid gap-10 lg:grid-cols-[0.9fr_1.1fr]">
        <div>
          <p className="label">For developers</p>
          <h2 id="dev-h" className="mt-3 text-3xl text-white sm:text-4xl">Know music and code? Help build it.</h2>
          <p className="mt-4 max-w-md leading-relaxed text-zinc-400">
            Onbeat is MIT licensed: Python (FastAPI, whisperx, demucs, librosa, ffmpeg) on the back, React and Tailwind on the front.
            The best contributions come from people who make music, because you know when a word lands wrong.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <a href={`${repo}/blob/main/CONTRIBUTING.md`} className="btn-primary inline-flex items-center rounded-xl px-5 py-2.5 text-sm font-semibold">
              Read the contributor guide
            </a>
            <a href={`${repo}/issues`} className="rounded-xl px-5 py-2.5 text-sm text-zinc-300 ring-1 ring-white/15 hover:text-white hover:ring-white/35">
              Open issues
            </a>
          </div>
        </div>
        <ul className="grid gap-3 sm:grid-cols-2">
          {ASKS.map((a) => (
            <li key={a.title} className="rounded-xl bg-ink-2/80 p-4 ring-1 ring-white/10">
              <h3 className="text-base text-white">{a.title}</h3>
              <p className="mt-1 text-sm leading-snug text-zinc-400">{a.body}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}
