import { useCallback, useEffect, useRef, useState } from 'react'

import { PageActive } from '../../hooks/pageActive'
import { useFonts } from '../../hooks/useFonts'
import { useAudioAnalysis } from '../../hooks/useAudioAnalysis'
import { useListening } from '../../hooks/useListening'
import { useRenderJob } from '../../hooks/useRenderJob'
import { useTimeline } from '../../hooks/useTimeline'
import { ArrowRight, Check } from 'lucide-react'

import { addHeard, covers, firstPart, joinSpans, mergePart, type Span } from '../../lib/lyrics'
import { audioFileUrl, deleteFootage, errorText, fetchYouTube, footageFileUrl, footageThumbUrl, listFootage, listTemplates, uploadFootage } from '../../services/api'
import type { AssetRef, LyricPreset, TemplateInfo, WordOut } from '../../types/timeline'
import { AudioTrimmer, type Snippet } from '../AudioTrimmer/AudioTrimmer'
import { FootageInput } from '../FootageInput/FootageInput'
import { FinishedVideos } from '../FinishedVideos/FinishedVideos'
import { ListeningCard } from '../LyricEditor/ListeningCard'
import { LyricEditor } from '../LyricEditor/LyricEditor'
import { PresetPicker } from '../PresetPicker/PresetPicker'
import { RenderExport } from '../RenderExport/RenderExport'
import { ShaderBackdrop } from '../Common/ShaderBackdrop'
import { LyricPreview } from '../Lyric/LyricPreview'
import { PRESETS } from '../Lyric/presets'
import { ReelsFrame } from '../Lyric/ReelsFrame'
import { NavButton, StepShell } from './StepShell'

const STEPS = [
    { id: 1, label: 'Song', desc: 'Drop your track, pick the part' },
    { id: 2, label: 'Footage', desc: 'Your clips or a YouTube link' },
    { id: 3, label: 'Style', desc: 'Lyric look and font' },
    { id: 4, label: 'Lyrics', desc: 'Fix any word or beat' },
    { id: 5, label: 'Export', desc: 'Make the video' },
]

const KOFI = 'https://ko-fi.com/ianmadezoss'

const round2 = (value: number): number => Math.round(value * 100) / 100

function defaultsFor(template: TemplateInfo): Record<string, unknown> {
    const out: Record<string, unknown> = {}
    for (const param of template.params) out[param.name] = param.default
    return out
}

export function OnbeatWizard() {
    const audio = useAudioAnalysis()
    const listening = useListening()
    const timeline = useTimeline()
    const renderJob = useRenderJob()
    const previewJob = useRenderJob()
    useFonts() // registers every font up front, so all previews draw in the right one

    // ?step=N opens a later step directly (screenshots, docs); steps still need their data
    const [step, setStep] = useState(() => Math.min(5, Math.max(1, Number(new URLSearchParams(window.location.search).get("step")) || 1)))
    const [view, setView] = useState<'make' | 'videos'>('make')
    const [templates, setTemplates] = useState<TemplateInfo[]>([])
    const [footage, setFootage] = useState<AssetRef[]>([])
    const [footageLoading, setFootageLoading] = useState(true)
    const [templatesError, setTemplatesError] = useState<string | null>(null)
    const [selected, setSelected] = useState<string[]>([])
    const [snippet, setSnippet] = useState<Snippet>({ start: 0, duration: 15 })
    const [templateName, setTemplateName] = useState('')
    const [templateParams, setTemplateParams] = useState<Record<string, unknown>>({})
    const [wordsAbs, setWordsAbs] = useState<WordOut[]>([])
    const [beatsAbs, setBeatsAbs] = useState<number[]>([])
    // Stretches of the song whose lyrics are settled: listened to, or typed by the artist.
    const [settled, setSettled] = useState<Span[]>([])
    const [voiced, setVoiced] = useState<Span[]>([])
    const initializedFor = useRef<string | null>(null)

    const refreshFootage = useCallback(async () => {
        setFootageLoading(true)
        try {
            setFootage(await listFootage())
        } finally {
            setFootageLoading(false)
        }
    }, [])

    useEffect(() => {
        listTemplates()
            .then((loaded) => {
                setTemplates(loaded)
                if (loaded.length > 0) {
                    setTemplateName(loaded[0]!.name)
                    setTemplateParams(defaultsFor(loaded[0]!))
                }
            })
            .catch((err: unknown) => setTemplatesError(`Couldn’t load styles: ${errorText(err)}. Is Onbeat still running?`))
        listFootage()
            .then(setFootage)
            .catch(() => setFootage([]))
            .finally(() => setFootageLoading(false))
    }, [])

    useEffect(() => {
        if (audio.state.stage === 'done' && initializedFor.current !== audio.state.asset.id) {
            initializedFor.current = audio.state.asset.id
            setWordsAbs(audio.state.result.words)
            setBeatsAbs(audio.state.result.beats.map((b) => b.time))
            // a song Onbeat has heard before comes with its lyrics
            setSettled(audio.state.result.heard)
            setVoiced(audio.state.result.voiced)
            setSnippet(firstPart(audio.state.result.voiced, audio.state.result.words, audio.state.result.duration ?? 15, audio.state.result.highlight ?? 0))
        }
    }, [audio.state])

    const analysis = audio.state.stage === 'done' ? audio.state.result : null
    const songDuration = audio.state.stage === 'done' ? audio.state.result.duration : null

    const wordsDisp = wordsAbs
        .filter((w) => w.end > snippet.start && w.start < snippet.start + snippet.duration)
        .map((w) => ({
            ...w,
            start: round2(w.start - snippet.start),
            end: round2(w.end - snippet.start),
        }))
    const beatsDisp = beatsAbs
        .filter((b) => b > snippet.start && b < snippet.start + snippet.duration)
        .map((b) => round2(b - snippet.start))

    // Edits only touch the chosen part; the rest of the song stays as it was.
    const partEnd = snippet.start + snippet.duration

    /** Write out the chosen part, unless its lyrics are already there. */
    const listenToPart = () => {
        if (audio.state.stage !== 'done') return
        if (covers(settled, snippet.start, partEnd)) {
            listening.stop()
            return
        }
        const done = settled
        void listening.listen(audio.state.asset.id, snippet.start, partEnd, (result) => {
            setWordsAbs((mine) => addHeard(mine, done, result.words))
            setVoiced(result.voiced)
            setSettled(joinSpans([...done, ...result.heard]))
        })
    }
    const typeInstead = () => {
        listening.stop()
        setSettled((spans) => joinSpans([...spans, [snippet.start, partEnd]]))
    }
    const goNext = () => {
        if (step === 1) listenToPart()
        setStep((s) => Math.min(5, s + 1))
    }

    const onWordsEdited = (disp: WordOut[]) =>
        setWordsAbs((all) =>
            mergePart(
                all,
                disp.map((w) => ({ ...w, start: round2(w.start + snippet.start), end: round2(w.end + snippet.start) })),
                snippet.start,
                partEnd,
            ),
        )
    const onBeatsEdited = (disp: number[]) =>
        setBeatsAbs((all) => [
            ...all.filter((b) => b <= snippet.start),
            ...disp.map((b) => round2(b + snippet.start)),
            ...all.filter((b) => b >= partEnd),
        ])

    const buildParams = (): Record<string, unknown> => ({
        ...templateParams,
        audio_id: audio.state.stage === 'done' ? audio.state.asset.id : undefined,
        target_duration: snippet.duration,
        audio_start: snippet.start,
        footage_ids: selected,
        words: wordsAbs.filter((w) => w.text.trim()),
        beats: beatsAbs,
        bpm: analysis?.bpm ?? 0,
    })

    const handleUploadFootage = async (file: File) => {
        const asset = await uploadFootage(file)
        await refreshFootage()
        setSelected((prev) => (prev.includes(asset.id) ? prev : [...prev, asset.id])) // use what you just added
        return asset
    }

    const handleFetchYouTube = async (url: string) => {
        const asset = await fetchYouTube(url)
        await refreshFootage()
        setSelected((prev) => (prev.includes(asset.id) ? prev : [...prev, asset.id]))
        return asset
    }

    const handleDeleteFootage = async (id: string) => {
        await deleteFootage(id)
        setSelected((prev) => prev.filter((x) => x !== id))
        await refreshFootage()
    }

    const handleClearAudio = () => {
        audio.reset()
        listening.stop()
        setWordsAbs([])
        setSettled([])
        setVoiced([])
        setBeatsAbs([])
        initializedFor.current = null
        renderJob.reset()
        previewJob.reset()
    }

    const canNext =
        (step === 1 && audio.state.stage === 'done') ||
        (step === 2 && selected.length > 0) ||
        (step === 3 && templateName !== '') ||
        (step === 4 && !listening.state.busy)

    // Why Next is greyed out, in plain words.
    const blockedReason =
        step === 1
            ? audio.state.stage === 'uploading' || audio.state.stage === 'analyzing'
                ? 'Hang on, finding the beat…'
                : 'Choose a song first'
            : step === 2
              ? 'Pick at least one clip'
              : step === 3
                ? 'Pick a cut style'
                : 'Still writing out your lyrics…'

    // Export: build the edit and a quick preview on arrival, and again whenever
    // the inputs changed since, so the only button is "Make the MP4".
    const builtFor = useRef<string | null>(null)
    const paramsKey = JSON.stringify([templateName, buildParams()])
    const { generate, render } = timeline
    const { poll: pollPreview, reset: resetPreview } = previewJob
    const { reset: resetFinal } = renderJob
    const build = useCallback(
        async (key: string) => {
            builtFor.current = key
            resetPreview()
            resetFinal()
            const [template, params] = JSON.parse(key) as [string, Record<string, unknown>]
            const built = await generate({ template, params }, params['beats'] as number[])
            if (!built || builtFor.current !== key) return
            const job = await render(built, 'preview')
            if (job && builtFor.current === key) pollPreview(job.id)
        },
        [generate, render, pollPreview, resetPreview, resetFinal],
    )
    useEffect(() => {
        if (step !== 5 || !templateName || timeline.busy || builtFor.current === paramsKey) return
        if (audio.state.stage !== 'done' || selected.length === 0) return
        void build(paramsKey)
    }, [step, paramsKey, templateName, timeline.busy, build, audio.state.stage, selected.length])

    const isBusy =
        audio.state.stage === 'uploading' ||
        audio.state.stage === 'analyzing' ||
        listening.state.busy ||
        timeline.busy ||
        renderJob.job?.status === 'running'

    const footer = (
        <>
            <NavButton variant="ghost" onClick={() => setStep((s) => Math.max(1, s - 1))} disabled={step === 1}>
                Back
            </NavButton>
            {step < 5 ? (
                <span className="flex items-center gap-3">
                    {!canNext && blockedReason && <span className="hidden text-sm text-zinc-500 sm:inline">{blockedReason}</span>}
                    <NavButton onClick={goNext} disabled={!canNext}>
                        Next <ArrowRight size={16} aria-hidden />
                    </NavButton>
                </span>
            ) : null}
        </>
    )

    const previewFont = String(templateParams['font_family'] || 'Arial')
    const previewPreset = (templateParams['lyric_preset'] as LyricPreset | undefined) ?? 'accent-build'
    const previewWords = wordsDisp.map((w) => w.text)
    const previewFootage = selected[0] ? { poster: footageThumbUrl(selected[0]), video: footageFileUrl(selected[0]) } : null
    const presetName = PRESETS.find((p) => p.id === previewPreset)?.name ?? ''

    return (
        <ShaderBackdrop activeStep={step} isBusy={isBusy}>
            <header className="mb-8 flex flex-wrap items-center justify-between gap-4">
                <a href="/" className="flex items-center gap-3" aria-label="Onbeat home">
                    <span aria-hidden className="flex h-9 w-9 items-center justify-center rounded-lg bg-white">
                        <span className="h-2.5 w-2.5 rounded-full bg-ink" style={{ animation: isBusy ? 'beat 0.5s ease-out infinite' : undefined }} />
                    </span>
                    <span className="font-display text-2xl font-semibold tracking-tight text-white">onbeat</span>
                </a>

                <div className="flex flex-wrap items-center gap-3">
                    <nav aria-label="Pages" className="flex rounded-xl bg-white/[0.04] p-1 text-sm ring-1 ring-white/10">
                        {([['make', 'Make a video'], ['videos', 'Finished videos']] as const).map(([id, label]) => (
                            <button
                                key={id}
                                type="button"
                                aria-current={view === id ? 'page' : undefined}
                                onClick={() => setView(id)}
                                className={`rounded-lg px-3 py-1.5 transition ${view === id ? 'bg-white text-ink' : 'text-zinc-300 hover:text-white'}`}
                            >
                                {label}
                            </button>
                        ))}
                    </nav>
                    {analysis && view === 'make' && (
                        <dl className="hidden items-center gap-5 rounded-xl bg-white/[0.04] px-4 py-2 text-sm ring-1 ring-white/10 sm:flex">
                            <div className="flex items-baseline gap-1.5">
                                <dt className="text-zinc-500">Tempo</dt>
                                <dd className="font-mono tabular-nums text-white">
                                    {analysis.bpm ? Math.round(analysis.bpm) : '–'}
                                    <span className="text-zinc-500"> bpm</span>
                                </dd>
                            </div>
                            <div className="flex items-baseline gap-1.5">
                                <dt className="text-zinc-500">Beats</dt>
                                <dd className="font-mono tabular-nums text-white">{beatsDisp.length}</dd>
                            </div>
                            <div className="flex items-baseline gap-1.5">
                                <dt className="text-zinc-500">Length</dt>
                                <dd className="font-mono tabular-nums text-white">{snippet.duration}s</dd>
                            </div>
                        </dl>
                    )}
                    <a
                        href={KOFI}
                        target="_blank"
                        rel="noreferrer"
                        className="rounded-xl px-3 py-2 text-sm text-zinc-300 ring-1 ring-white/15 transition hover:text-white hover:ring-white/35"
                    >
                        Support on Ko-fi
                    </a>
                </div>
            </header>

            {view === 'videos' && <FinishedVideos onMake={() => setView('make')} />}

            {/* Hidden, not removed: half-typed lyrics and a running export stay as they are. */}
            <PageActive.Provider value={view === 'make'}>
            <div className={view === 'make' ? 'grid flex-1 gap-6 lg:grid-cols-[200px_minmax(0,1fr)] xl:grid-cols-[200px_minmax(0,1fr)_300px]' : 'hidden'}>
                {/* Tracklist */}
                <nav aria-label="Steps" className="lg:sticky lg:top-8 lg:self-start">
                    <ol className="flex gap-2 overflow-x-auto pb-1 lg:flex-col lg:gap-0 lg:overflow-visible">
                        {STEPS.map((s) => {
                            const active = s.id === step
                            const complete = s.id < step
                            const reachable = complete || active
                            return (
                                <li key={s.id} className="shrink-0">
                                    <button
                                        type="button"
                                        onClick={() => reachable && setStep(s.id)}
                                        disabled={!reachable}
                                        aria-current={active ? 'step' : undefined}
                                        className={`flex w-full items-baseline gap-3 rounded-lg px-3 py-2.5 text-left transition lg:rounded-none lg:border-l-2 lg:px-4 ${
                                            active
                                                ? 'bg-white/[0.06] lg:border-blue lg:bg-transparent'
                                                : complete
                                                  ? 'hover:bg-white/[0.04] lg:border-white/15'
                                                  : 'opacity-40 lg:border-white/5'
                                        }`}
                                    >
                                        <span className={`font-mono text-xs tabular-nums ${active ? 'text-blue-2' : 'text-zinc-500'}`}>
                                            {complete ? <Check size={13} strokeWidth={3} aria-label="done" className="inline" /> : String(s.id).padStart(2, '0')}
                                        </span>
                                        <span>
                                            <span className={`block font-display text-lg leading-tight ${active ? 'text-white' : 'text-zinc-300'}`}>
                                                {s.label}
                                            </span>
                                            <span className="hidden text-xs text-zinc-500 lg:block">{s.id === 4 && listening.state.busy ? 'Writing them out…' : s.desc}</span>
                                        </span>
                                    </button>
                                </li>
                            )
                        })}
                    </ol>
                </nav>

                <main className="min-w-0">
            {/* Steps */}
            {step === 1 && (
                <StepShell
                    step={1}
                    title="Your song"
                    subtitle="Drop in your track and pick the part you want. Onbeat finds the beat, then writes out the lyrics of that part."
                    badge={audio.state.stage !== 'idle' && audio.state.stage !== 'done' ? 'Processing' : undefined}
                    footer={footer}
                >
                    <AudioTrimmer
                        stage={audio.state}
                        onUpload={(file) => {
                            handleClearAudio()
                            void audio.start(file)
                        }}
                        onClear={handleClearAudio}
                        snippet={snippet}
                        onSnippet={setSnippet}
                        songDuration={songDuration}
                        voiced={voiced}
                    />
                </StepShell>
            )}

            {step === 2 && (
                <StepShell
                    step={2}
                    title="Footage"
                    subtitle="Paste a YouTube link or upload clips. They get cut on the beat of your song."
                    badge={selected.length > 0 ? `${selected.length} ${selected.length === 1 ? 'clip' : 'clips'} selected` : undefined}
                    footer={footer}
                >
                    <FootageInput
                            footage={footage}
                            loading={footageLoading}
                            selected={selected}
                            onToggle={(id) =>
                                setSelected((prev) =>
                                    prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
                                )
                            }
                            onUpload={handleUploadFootage}
                            onFetchYouTube={handleFetchYouTube}
                            onDelete={handleDeleteFootage}
                        />
                </StepShell>
            )}

            {step === 3 && (
                <StepShell
                    step={3}
                    title="Style"
                    subtitle="Pick how your lyrics look and move, the font, and how the clips are cut."
                    badge={presetName ? `${presetName} · ${previewFont}` : undefined}
                    footer={footer}
                >
                    {templatesError && (
                        <p role="alert" className="mb-6 rounded-xl bg-red-500/10 px-4 py-3 text-sm text-red-300 ring-1 ring-red-400/30">
                            {templatesError}
                        </p>
                    )}
                    <PresetPicker
                        words={previewWords}
                        bpm={analysis?.bpm}
                        footage={previewFootage}
                        templates={templates}
                        loading={templates.length === 0 && !templatesError}
                        value={templateName}
                        onSelect={setTemplateName}
                        params={templateParams}
                        onParams={setTemplateParams}
                    />
                </StepShell>
            )}

            {step === 4 && (
                <StepShell
                    step={4}
                    title="Lyrics"
                    subtitle="Fix a word, fill in anything that was missed, or paste your own lyrics. Onbeat works out the timing."
                    badge={wordsDisp.length > 0 ? `${wordsDisp.length} words` : undefined}
                    footer={footer}
                >
                    {listening.state.busy ? (
                    <ListeningCard listening={listening.state} onSkip={typeInstead} />
                    ) : (
                    <LyricEditor
                        words={wordsDisp}
                        onWords={onWordsEdited}
                        beats={beatsDisp}
                        onBeats={onBeatsEdited}
                        snippet={snippet}
                        audioSrc={audio.state.stage === 'done' ? audioFileUrl(audio.state.asset.id) : null}
                        assetId={audio.state.stage === 'done' ? audio.state.asset.id : null}
                        allWords={wordsAbs}
                        onAllWords={(words, span) => {
                            listening.stop() // clears an old warning
                            setWordsAbs(words)
                            setSettled((spans) => joinSpans([...spans, span]))
                        }}
                        voiced={voiced}
                        songDuration={songDuration ?? partEnd}
                        warning={listening.state.warning}
                        onRetry={listenToPart}
                    />
                    )}
                </StepShell>
            )}

            {step === 5 && (
                <StepShell
                    step={5}
                    title="Export"
                    subtitle="Watch a quick preview. Happy with it? Make the MP4."
                    badge={renderJob.job?.status === 'done' ? 'Finished' : undefined}
                    footer={footer}
                >
                    <RenderExport
                        timeline={timeline.timeline}
                        validation={timeline.validation}
                        generating={timeline.busy || (timeline.submitting && !previewJob.job)}
                        submitting={timeline.submitting && !!previewJob.job}
                        error={timeline.error}
                        onRebuild={() => void build(paramsKey)}
                        onRender={() => {
                            if (timeline.timeline) {
                                void render(timeline.timeline).then((job) => {
                                    if (job) renderJob.poll(job.id)
                                })
                            }
                        }}
                        preview={previewJob.job}
                        job={renderJob.job}
                    />
                </StepShell>
            )}
                </main>

                {/* Monitor: always shows the chosen look, with real lyrics once transcribed */}
                <aside aria-label="Live preview" className="hidden xl:block">
                    <div className="sticky top-8 space-y-3">
                        <div className="rounded-[22px] bg-black p-2 shadow-[0_30px_60px_-30px_rgba(0,0,0,0.9)] ring-1 ring-white/15">
                            <ReelsFrame className="rounded-2xl">
                                <LyricPreview preset={previewPreset} fontFamily={previewFont} words={previewWords} bpm={analysis?.bpm} footage={previewFootage} />
                            </ReelsFrame>
                        </div>
                        <div className="flex items-center justify-between px-1 text-xs text-zinc-500">
                            <span>
                                <span className="text-zinc-300">{presetName}</span> ·{' '}
                                <span style={{ fontFamily: `"${previewFont}"` }}>{previewFont}</span>
                            </span>
                            <span>9:16</span>
                        </div>
                        <p className="px-1 text-xs leading-relaxed text-zinc-500">
                            {previewWords.length
                                ? 'A sketch of your look. The real cuts and transitions show in the Export preview. The Reels overlay only marks the safe areas.'
                                : listening.state.busy
                                  ? 'Sample lyrics while Onbeat writes out yours.'
                                  : 'Sample lyrics until yours are written out.'}
                        </p>
                    </div>
                </aside>
            </div>
            </PageActive.Provider>
        </ShaderBackdrop>
    )
}