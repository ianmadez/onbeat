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
  RenderJob,
  TemplateInfo,
  Timeline,
  ValidationResult,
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
  const { data } = await http.post('/api/audio/upload', form)
  return data as AssetRef
}

export async function analyzeAudio(
  assetId: string,
  separateVocals = true,
): Promise<AnalysisResult> {
  const { data } = await http.post(`/api/audio/${assetId}/analyze`, {
    separateVocals,
  })
  return data as AnalysisResult
}

export async function getAnalysis(jobId: string): Promise<AnalysisResult> {
  const { data } = await http.get(`/api/audio/analyze/${jobId}`)
  return data as AnalysisResult
}

// ── footage ───────────────────────────────────────────────────────────────

export async function listFootage(): Promise<AssetRef[]> {
  const { data } = await http.get('/api/footage')
  return data as AssetRef[]
}

export async function uploadFootage(file: File): Promise<AssetRef> {
  const form = new FormData()
  form.append('file', file)
  const { data } = await http.post('/api/footage/upload', form)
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
  const { data } = await http.post('/api/timeline/generate', req)
  return data as Timeline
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
  outputName?: string,
): Promise<RenderJob> {
  const { data } = await http.post('/api/timeline/render', {
    timeline,
    outputName: outputName ?? null,
  })
  return data as RenderJob
}

export async function getRenderJob(jobId: string): Promise<RenderJob> {
  const { data } = await http.get(`/api/render/${jobId}`)
  return data as RenderJob
}

export function renderDownloadUrl(jobId: string): string {
  return `${API_BASE}/api/render/${jobId}/download`
}
