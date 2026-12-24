/**
 * Typed client for the Onbeat backend API.
 *
 * Base URL is overridable with `VITE_API_BASE` (defaults to the local
 * FastAPI dev server). All endpoints are local — no cloud dependency.
 */

import axios from 'axios'

import type {
  AnalysisResult,
  AssetRef,
  FinishedVideo,
  RenderJob,
  TemplateInfo,
  Timeline,
  ValidationResult,
  WordOut,
} from '../types/timeline'

const API_BASE: string =
  (import.meta.env.VITE_API_BASE as string | undefined) ?? (import.meta.env.DEV ? 'http://localhost:8000' : '')

const http = axios.create({ baseURL: API_BASE, timeout: 120_000 })

export function apiBase(): string {
  return API_BASE
}

// ── audio ─────────────────────────────────────────────────────────────────

export async function uploadAudio(file: File): Promise<AssetRef> {
  const form = new FormData()
  form.append('file', file)
  const { data } = await http.post('/api/audio/upload', form, { timeout: 0 }) // big files: no timeout
  return data as AssetRef
}

/** Find the beat. Quick; the lyrics come from `listenToPart`. */
export async function analyzeAudio(assetId: string): Promise<AnalysisResult> {
  const { data } = await http.post(`/api/audio/${assetId}/analyze`)
  return data as AnalysisResult
}

/** Write out the lyrics between `start` and `end` (poll with `getAnalysis`). */
export async function listenToPart(
  assetId: string,
  req: { start: number; end: number; language: string | null; hearing: Hearing },
): Promise<AnalysisResult> {
  const { data } = await http.post(`/api/audio/${assetId}/listen`, req)
  return data as AnalysisResult
}

export type Hearing = 'standard' | 'best'

export interface HearingInfo {
  gpu: string | null
  memoryGb: number
  recommended: Hearing
}

export async function getHearingInfo(): Promise<HearingInfo> {
  const { data } = await http.get('/api/audio/hearing')
  return data as HearingInfo
}

export async function cancelAnalysis(jobId: string): Promise<void> {
  await http.post(`/api/audio/analyze/${jobId}/cancel`)
}

export async function getAnalysis(jobId: string): Promise<AnalysisResult> {
  const { data } = await http.get(`/api/audio/analyze/${jobId}`)
  return data as AnalysisResult
}

/** Find out when each typed word is sung between `start` and `end`. */
export async function alignLyrics(
  assetId: string,
  req: { text: string; start: number; end: number; heard: WordOut[]; language: string | null },
): Promise<WordOut[]> {
  const { data } = await http.post(`/api/audio/${encodeURIComponent(assetId)}/align`, req, { timeout: 60 * 60_000 })
  return data as WordOut[]
}

// ── footage ───────────────────────────────────────────────────────────────

export async function listFootage(): Promise<AssetRef[]> {
  const { data } = await http.get('/api/footage')
  return data as AssetRef[]
}

export async function uploadFootage(file: File): Promise<AssetRef> {
  const form = new FormData()
  form.append('file', file)
  const { data } = await http.post('/api/footage/upload', form, { timeout: 0 })
  return data as AssetRef
}

// ── templates / timeline ──────────────────────────────────────────────────

export async function listTemplates(): Promise<TemplateInfo[]> {
  const { data } = await http.get('/api/timeline/templates')
  return data as TemplateInfo[]
}

export interface GenerateRequest {
  template: string
  params: Record<string, unknown>
}

export async function generateTimeline(req: GenerateRequest): Promise<Timeline> {
  const { data } = await http.post('/api/timeline/generate', req, { timeout: 5 * 60_000 })
  return data as Timeline
}

/** A tiny real render of a look on the artist's own words. Returns its URL. */
export async function renderLook(req: GenerateRequest): Promise<string> {
  const { data } = await http.post('/api/timeline/look', req, { timeout: 3 * 60_000 })
  return `${API_BASE}/api/timeline/look/${(data as { id: string }).id}`
}

export async function validateTimeline(
  timeline: Timeline,
  beats?: number[] | null,
): Promise<ValidationResult> {
  const { data } = await http.post('/api/timeline/validate', {
    timeline,
    beats: beats ?? null,
  })
  return data as ValidationResult
}

export async function renderTimeline(
  timeline: Timeline,
  quality: 'preview' | 'final' = 'final',
): Promise<RenderJob> {
  const { data } = await http.post('/api/timeline/render', {
    timeline,
    quality,
  })
  return data as RenderJob
}

export async function getRenderJob(jobId: string): Promise<RenderJob> {
  const { data } = await http.get(`/api/render/${jobId}`)
  return data as RenderJob
}

/** Every exported video that's still on disk, newest first. */
export async function listFinishedVideos(): Promise<FinishedVideo[]> {
  const { data } = await http.get('/api/render')
  return data as FinishedVideo[]
}

export async function deleteFinishedVideo(id: string): Promise<void> {
  await http.delete(`/api/render/${encodeURIComponent(id)}`)
}

export function finishedThumbUrl(id: string): string {
  return `${API_BASE}/api/render/${encodeURIComponent(id)}/thumb`
}

/** One frame of a finished video as a full-size JPEG. */
export function coverUrl(id: string, at: number): string {
  return `${API_BASE}/api/render/${encodeURIComponent(id)}/cover?at=${at.toFixed(2)}`
}

/** The finished video, for playing in the app. */
export function renderVideoUrl(jobId: string): string {
  return `${API_BASE}/api/render/${jobId}/video`
}

export function renderDownloadUrl(jobId: string): string {
  return `${API_BASE}/api/render/${jobId}/download`
}

// ── footage from YouTube ──────────────────────────────────────────────────

export async function fetchYouTube(url: string): Promise<AssetRef> {
  const { data } = await http.post('/api/footage/youtube', { url }, { timeout: 15 * 60_000 })
  return data as AssetRef
}

// ── desktop app ───────────────────────────────────────────────────────────

export interface SetupInfo {
  ready: boolean
  text: string
  progress: number | null
  update: string | null
  busy: boolean
}

export async function getSetup(): Promise<SetupInfo> {
  const { data } = await http.get('/api/setup')
  return data as SetupInfo
}

// ── projects ──────────────────────────────────────────────────────────────

export interface ProjectSummary {
  id: string
  name: string
  updatedAt: string
  step: number
  footageId: string | null
}

export async function listProjects(): Promise<ProjectSummary[]> {
  const { data } = await http.get('/api/projects')
  return data as ProjectSummary[]
}

export async function openProject(id: string): Promise<ProjectSummary & { data: unknown }> {
  const { data } = await http.get(`/api/projects/${encodeURIComponent(id)}`)
  return data as ProjectSummary & { data: unknown }
}

export async function saveProject(id: string, body: string): Promise<void> {
  await http.put(`/api/projects/${encodeURIComponent(id)}`, body, { headers: { 'Content-Type': 'application/json' } })
}

/** Last save while the window closes: the browser finishes it on its own (up to 64 KB). */
export function saveProjectOnClose(id: string, body: string): void {
  void fetch(`${API_BASE}/api/projects/${encodeURIComponent(id)}`, {
    method: 'PUT',
    body,
    keepalive: true,
    headers: { 'Content-Type': 'application/json' },
  }).catch(() => undefined)
}

export async function deleteProject(id: string): Promise<void> {
  await http.delete(`/api/projects/${encodeURIComponent(id)}`)
}

// ── fonts ─────────────────────────────────────────────────────────────────

export interface InstalledFont {
  family: string
  source: 'bundled' | 'online' | 'user' | 'system'
  file: string
  url: string
}

export interface CatalogFont {
  id: string
  family: string
  category: string
  weights: number[]
}

export async function listFonts(): Promise<InstalledFont[]> {
  const { data } = await http.get('/api/fonts')
  return data as InstalledFont[]
}

/** Fonts installed on this computer. */
export async function listSystemFonts(): Promise<InstalledFont[]> {
  const { data } = await http.get('/api/fonts/system')
  return data as InstalledFont[]
}

export async function searchFonts(q: string, category = ''): Promise<CatalogFont[]> {
  const { data } = await http.get('/api/fonts/catalog', { params: { q, category, limit: 40 } })
  return data as CatalogFont[]
}

export async function installFont(id: string): Promise<InstalledFont> {
  const { data } = await http.post(`/api/fonts/install/${encodeURIComponent(id)}`)
  return data as InstalledFont
}

export async function uploadFont(file: File): Promise<InstalledFont> {
  const form = new FormData()
  form.append('file', file)
  const { data } = await http.post('/api/fonts/upload', form, { timeout: 0 })
  return data as InstalledFont
}

/** Human-readable message from an axios/HTTP error (FastAPI `detail`). */
export function errorText(err: unknown): string {
  const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if ((err as { code?: string })?.code === 'ERR_NETWORK') return 'Onbeat isn’t answering. Is its window still open?'
  return err instanceof Error ? err.message : 'Something went wrong'
}

/** Streamable URL for an uploaded song (supports seeking). */
export function audioFileUrl(assetId: string): string {
  return `${API_BASE}/api/audio/${encodeURIComponent(assetId)}/file`
}

/** A still from the clip; works for every codec. */
export function footageThumbUrl(assetId: string): string {
  return `${API_BASE}/api/footage/${encodeURIComponent(assetId)}/thumb`
}

export function footageFileUrl(assetId: string): string {
  return `${API_BASE}/api/footage/${encodeURIComponent(assetId)}/file`
}

export async function deleteFootage(assetId: string): Promise<void> {
  await http.delete(`/api/footage/${encodeURIComponent(assetId)}`)
}
