import { useCallback, useEffect, useRef, useState } from 'react'

import { useAudioAnalysis } from '../../hooks/useAudioAnalysis'
import { useRenderJob } from '../../hooks/useRenderJob'
import { useTimeline } from '../../hooks/useTimeline'
import { listFootage, listTemplates, uploadFootage } from '../../services/api'
import type { AssetRef, TemplateInfo, WordOut } from '../../types/timeline'
import { AudioTrimmer, type Snippet } from '../AudioTrimmer/AudioTrimmer'
import { FootageInput } from '../FootageInput/FootageInput'
import { LyricEditor } from '../LyricEditor/LyricEditor'
import { PresetPicker } from '../PresetPicker/PresetPicker'
import { RenderExport } from '../RenderExport/RenderExport'
import { ShaderBackdrop } from '../Common/ShaderBackdrop'
import { NavButton, StepShell } from './StepShell'

const STEPS = [
    { id: 1, label: 'Audio Snippet', desc: 'Analyze the song' },
    { id: 2, label: 'Footage Input', desc: 'Pick clips' },
    { id: 3, label: 'Template Select', desc: 'Choose a template' },
    { id: 4, label: 'Lyric & Beat Edit', desc: 'Fine-tune timings' },
    { id: 5, label: 'Render & Export', desc: 'Compile the video' },
]

const round2 = (value: number): number => Math.round(value * 100) / 100

function defaultsFor(template: TemplateInfo): Record<string, unknown> {
    const out: Record<string, unknown> = {}
    for (const param of template.params) out[param.name] = param.default
    return out
}

export function OnbeatWizard() {
    const audio = useAudioAnalysis()
    const timeline = useTimeline()
    const renderJob = useRenderJob()

    const [step, setStep] = useState(1)
    const [templates, setTemplates] = useState<TemplateInfo[]>([])
    const [footage, setFootage] = useState<AssetRef[]>([])
    const [footageLoading, setFootageLoading] = useState(false)
    const [selected, setSelected] = useState<string[]>([])
    const [snippet, setSnippet] = useState<Snippet>({ start: 0, duration: 15 })
    const [templateName, setTemplateName] = useState('')
    const [templateParams, setTemplateParams] = useState<Record<string, unknown>>({})
    const [wordsAbs, setWordsAbs] = useState<WordOut[]>([])
    const [beatsAbs, setBeatsAbs] = useState<number[]>([])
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
        void listTemplates().then((loaded) => {
            setTemplates(loaded)
            if (loaded.length > 0) {
                setTemplateName(loaded[0]!.name)
                setTemplateParams(defaultsFor(loaded[0]!))
            }
        })
        void listFootage().then(setFootage)
    }, [])

    useEffect(() => {
        if (audio.state.stage === 'done' && initializedFor.current !== audio.state.asset.id) {
            initializedFor.current = audio.state.asset.id
            setWordsAbs(audio.state.result.words)
            setBeatsAbs(audio.state.result.beats.map((b) => b.time))
            const duration = audio.state.result.duration ?? 15
            setSnippet({ start: 0, duration: Math.min(15, Math.max(1, duration)) })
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

    const onWordsEdited = (disp: WordOut[]) =>
        setWordsAbs(
            disp.map((w) => ({
                ...w,
                start: round2(w.start + snippet.start),
                end: round2(w.end + snippet.start),
            })),
        )
    const onBeatsEdited = (disp: number[]) =>
        setBeatsAbs(disp.map((b) => round2(b + snippet.start)))

    const buildParams = (): Record<string, unknown> => ({
        ...templateParams,
        audio_id: audio.state.stage === 'done' ? audio.state.asset.id : undefined,
        target_duration: snippet.duration,
        audio_start: snippet.start,
        footage_ids: selected,
        words: wordsAbs,
        beats: beatsAbs,
        bpm: analysis?.bpm ?? 0,
    })

    const handleUploadFootage = async (file: File) => {
        await uploadFootage(file)
        await refreshFootage()
    }

    const handleFetchYouTube = async (url: string) => {
        const res = await fetch('http://127.0.0.1:8000/api/footage/youtube', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url }),
        })
        if (!res.ok) {
            const errData = await res.json().catch(() => ({}))
            throw new Error(errData.detail || `Download failed with HTTP ${res.status}`)
        }
        const asset = (await res.json()) as AssetRef
        await refreshFootage()
        setSelected((prev) => (prev.includes(asset.id) ? prev : [...prev, asset.id]))
    }

    const handleClearAudio = () => {
        audio.reset()
        setWordsAbs([])
        setBeatsAbs([])
        initializedFor.current = null
    }

    const canNext =
        (step === 1 && audio.state.stage === 'done') ||
        (step === 2 && selected.length > 0) ||
        (step === 3 && templateName !== '') ||
        step === 4

    const isBusy =
        audio.state.stage === 'uploading' ||
        audio.state.stage === 'analyzing' ||
        timeline.busy ||
        renderJob.job?.status === 'running'

    const footer = (
        <>
            <NavButton variant="ghost" onClick={() => setStep((s) => Math.max(1, s - 1))} disabled={step === 1}>
                Back
            </NavButton>
            {step < 5 ? (
                <NavButton onClick={() => setStep((s) => Math.min(5, s + 1))} disabled={!canNext}>
                    Next
                </NavButton>
            ) : null}
        </>
    )

    return (
        <ShaderBackdrop activeStep={step} isBusy={isBusy}>
            {/* Header */}
            <header className="mb-8 flex flex-col gap-4 border-b border-white/10 pb-6 sm:flex-row sm:items-center sm:justify-between">
                <div>
                    <div className="flex items-center gap-2.5">
                        <span className="h-3 w-3 rounded-full bg-fuchsia-500" />
                        <h1 className="font-display text-2xl font-black tracking-tight text-white sm:text-3xl">
                            Onbeat
                        </h1>
                    </div>
                    <p className="mt-1 text-xs text-zinc-400 font-mono">
                        Beat-synced lyric video editor
                    </p>
                </div>

                {/* Quick stats */}
                {analysis && (
                    <div className="flex items-center gap-4 rounded-xl border border-white/10 bg-white/5 px-4 py-2 font-mono text-xs text-zinc-300 backdrop-blur-md">
                        <div>
                            <span className="text-zinc-500">Tempo:</span>{' '}
                            <span className="font-bold text-fuchsia-400">
                                {analysis.bpm ? `${Math.round(analysis.bpm)} BPM` : '—'}
                            </span>
                            <div className="h-3 w-px bg-white/10" />
                            <div>
                                <span className="text-zinc-500">Beats:</span>{' '}
                                <span className="font-bold text-cyan-400">{beatsAbs.length}</span>
                            </div>
                            <div className="h-3 w-px bg-white/10" />
                            <div>
                                <span className="text-zinc-500">Snippet:</span>{' '}
                                <span className="font-bold text-emerald-400">{snippet.duration}s</span>
                            </div>
                        </div>
                    </div>
                )}
            </header>

            {/* Step navigation */}
            <nav aria-label="Progress" className="mb-8 grid grid-cols-2 gap-2 sm:grid-cols-5">
                {STEPS.map((s) => {
                    const active = s.id === step
                    const complete = s.id < step
                    return (
                        <button
                            key={s.id}
                            onClick={() => (complete ? setStep(s.id) : null)}
                            disabled={!complete && !active}
                            className={`flex flex-col gap-1.5 rounded-xl border p-3 text-left transition-all duration-300 ${active
                                ? 'border-fuchsia-500/60 bg-fuchsia-500/10 shadow-[0_0_20px_rgba(217,70,239,0.15)]'
                                : complete
                                    ? 'cursor-pointer border-white/10 bg-white/5 hover:border-white/20'
                                    : 'cursor-not-allowed border-white/5 bg-transparent opacity-40'
                                }`}
                        >
                            <div className="flex items-center justify-between">
                                <span className="font-mono text-[10px] font-bold uppercase tracking-wider text-zinc-500">
                                    Step {s.id}
                                </span>
                                {complete && <span className="font-mono text-[10px] text-fuchsia-400">✓</span>}
                            </div>
                            <span
                                className={`font-display text-sm font-bold tracking-tight ${active ? 'text-white' : complete ? 'text-zinc-300' : 'text-zinc-500'
                                    }`}
                            >
                                {s.label}
                            </span>
                            <span className="text-[10px] text-zinc-500 font-mono hidden sm:inline-block">
                                {s.desc}
                            </span>
                        </button>
                    )
                })}
            </nav>

            {/* Steps */}
            {step === 1 && (
                <StepShell
                    step={1}
                    title="Audio Snippet"
                    subtitle="Upload a song, separate the vocals, transcribe the words, and track the beat grid."
                    badge={audio.state.stage !== 'idle' && audio.state.stage !== 'done' ? 'Processing' : undefined}
                    footer={footer}
                >
                    <AudioTrimmer
                        stage={audio.state}
                        onUpload={(file) => void audio.start(file)}
                        onClear={handleClearAudio}
                        snippet={snippet}
                        onSnippet={setSnippet}
                        songDuration={songDuration}
                    />
                </StepShell>
            )}

            {step === 2 && (
                <StepShell
                    step={2}
                    title="Footage Input"
                    subtitle="Pick the clips that will be cut on the beat grid."
                    badge={selected.length > 0 ? `${selected.length} clips selected` : undefined}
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
                            onUpload={(file) => void handleUploadFootage(file)}
                            onFetchYouTube={handleFetchYouTube}
                        />
                </StepShell>
            )}

            {step === 3 && (
                <StepShell
                    step={3}
                    title="Template Select"
                    subtitle="Choose how the beat grid, footage and lyrics are composed into a timeline."
                    badge={templateName}
                    footer={footer}
                >
                    <PresetPicker
                        templates={templates}
                        loading={templates.length === 0}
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
                    title="Lyric & Beat Editing"
                    subtitle="Adjust word timings and beat positions. Corrections are fed straight into the render."
                    badge={wordsDisp.length > 0 ? `${wordsDisp.length} words` : undefined}
                    footer={footer}
                >
                    <LyricEditor
                        words={wordsDisp}
                        onWords={onWordsEdited}
                        beats={beatsDisp}
                        onBeats={onBeatsEdited}
                        snippet={snippet}
                    />
                </StepShell>
            )}

            {step === 5 && (
                <StepShell
                    step={5}
                    title="Render & Export"
                    subtitle="Generate the timeline, review validation, then compile the video with FFmpeg."
                    badge={renderJob.job?.status ? renderJob.job.status : 'Ready'}
                    footer={footer}
                >
                    <RenderExport
                        timeline={timeline.timeline}
                        validation={timeline.validation}
                        generating={timeline.busy}
                        error={timeline.error}
                        onGenerate={() =>
                            void timeline.generate({ template: templateName, params: buildParams() }, beatsAbs)
                        }
                        onRender={() => {
                            if (timeline.timeline) {
                                void timeline.render(timeline.timeline).then((job) => {
                                    if (job) renderJob.poll(job.id)
                                })
                            }
                        }}
                        job={renderJob.job}
                    />
                </StepShell>
            )}
        </ShaderBackdrop>
    )
}