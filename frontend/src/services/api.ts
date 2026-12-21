// Frontend-backend contract: docs/api-contracts/api.md. Owner: Nisa.
import type { AgentExecution, CodeBundle, Design, ProjectGraph, ProjectRequest, ProjectSession, Requirements, Review, StoryTrace, TestBundle, TestRun } from '../types/project'

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

/** Shown on every page when the backend is not running, instead of a raw "Internal Server Error". */
export const BACKEND_DOWN = "Can't reach the backend. Is it running? From the repo root: uvicorn backend.main:app --reload --port 8000"
export const BACKEND_SLOW = 'The backend took too long to answer. Try again in a moment.'

async function call<T>(path: string, init?: RequestInit, timeoutMs = 20000): Promise<T> {
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), timeoutMs)
  try {
    let res: Response
    try {
      res = await fetch(`/api${path}`, { ...init, signal: ctrl.signal, headers: { 'Content-Type': 'application/json', ...init?.headers } })
    } catch (e) {
      // fetch only throws when no answer came back at all: backend down, network gone, or our timeout.
      throw new ApiError(0, e instanceof DOMException && e.name === 'AbortError' ? BACKEND_SLOW : BACKEND_DOWN)
    }
    if (!res.ok) {
      // FastAPI always answers with JSON {detail}. A non-JSON 5xx comes from the dev proxy: the backend is not there.
      const body = await res.json().catch(() => null) as { detail?: unknown } | null
      if (body === null && res.status >= 500) throw new ApiError(0, BACKEND_DOWN)
      throw new ApiError(res.status, typeof body?.detail === 'string' ? body.detail : res.statusText)
    }
    return res.json() as Promise<T>
  } finally {
    clearTimeout(timer)
  }
}

export interface ProjectSummary {
  session: ProjectSession; requirements: Requirements | null; design: Design | null; executions: AgentExecution[]; fix_rounds: number; token_budget: number
  counts: { stories: number; files: number; tests: number; runs: number }
  /** Older backends do not send it. */
  app_ui?: AppInfo
}

/** The web page the Developer writes for a tested web API, after the review (backend/agents/app_ui.py). */
export interface AppInfo { available: boolean; files: string[]; notes: string; reason: string | null }
export type AppStatus =
  | { status: 'stopped' }
  | { status: 'running'; url: string; api_docs: string; port: number; started_at: number; stops_at: number }

/** RK-06: where the QA agent's coverage map and its test files disagree (agent mistakes, not app errors). */
export interface TraceWarning {
  kind: 'unknown_criterion' | 'test_not_in_coverage' | 'unparsable_test_file'
  message: string
  test?: string
  criterion_id?: string
  file?: string
}

// ---- Benchmark lab (FS-08). Result files are written by the runner (CA-10) and the summary command (RK-10).
export type BenchSystem = 'multi_agent' | 'single_agent'
export type BenchStatus = 'running' | 'completed' | 'failed' | 'cancelled' | 'queued'

export interface BenchmarkRequest { id: string; type?: string; request: string }

export interface BenchmarkRunInfo {
  id: string; status: BenchStatus; mode: 'quick' | 'deep' | null; live: boolean
  planned: number | null; done: number
  counts: Partial<Record<BenchSystem, { rows: number; counted: number; completed: number; failed: number; not_counted: number }>>
  created_at: string | null; finished_at: string | null; stopped_because: string | null; updated_at: string
}

export interface BenchmarkRow {
  request_id: string; system: BenchSystem; run: number
  status: 'completed' | 'failed' | 'cancelled' | 'provider_error'; counted: boolean
  metrics: Record<string, number | null>
  tokens?: number | null; seconds?: number | null; finished_at?: string | null; error?: string | null
}

export interface BenchmarkResultFile {
  run: { id: string; request_ids: string[]; mode: string; status: BenchStatus; created_at: string }
  settings: { live: boolean; model?: string; mode?: string; token_budget?: number; max_fix_rounds?: number; runs_per_request?: number; systems?: BenchSystem[] }
  planned: number; results: BenchmarkRow[]; stopped_because: string | null; finished_at: string | null
}

/** n = requests with a value; projects = counted projects with a value; mean, min, max are over the request means. */
export interface SummaryCell { metric: string; system: BenchSystem; n: number; projects?: number; missing: number; mean: number | null; min: number | null; max: number | null }
export interface BenchmarkSummary { run_id: string; source: 'summary' | 'results'; stale: boolean; table: SummaryCell[] }

export const api = {
  health: () => call<{ status: string; mode: 'live' | 'offline' }>('/health'),
  startProject: (req: ProjectRequest) => call<{ id: string; run_label: string }>('/projects', { method: 'POST', body: JSON.stringify(req) }),
  history: (q = '', status?: ProjectSession['status'], favorite?: boolean) => {
    const params = new URLSearchParams({ q })
    if (status !== undefined) params.set('status', status)
    if (favorite !== undefined) params.set('favorite', String(favorite))
    return call<Array<Pick<ProjectSession, 'id' | 'title' | 'status' | 'run_label' | 'favorite' | 'created_at' | 'updated_at'>>>(`/projects/history?${params}`)
  },
  project: (id: string) => call<ProjectSummary>(`/projects/${id}`),
  /** build: the Build Canopy tree; agents: every agent call in order (RK-08 modes). */
  graph: (id: string, mode: 'build' | 'agents' = 'build') => call<ProjectGraph>(`/projects/${id}/graph${mode === 'build' ? '' : `?mode=${mode}`}`),
  code: (id: string, version?: number) => call<{ versions: number; code: CodeBundle; tests: TestBundle | null }>(`/projects/${id}/code${version ? `?version=${version}` : ''}`),
  tests: (id: string) => call<{ runs: TestRun[]; fix_rounds: number; stop_reason: string | null }>(`/projects/${id}/tests`),
  traceability: (id: string) => call<StoryTrace[]>(`/projects/${id}/traceability`),
  traceabilityWarnings: (id: string) => call<TraceWarning[]>(`/projects/${id}/traceability/warnings`),
  benchmarkRequests: () => call<BenchmarkRequest[]>('/benchmark/requests'),
  benchmarkRuns: () => call<BenchmarkRunInfo[]>('/benchmark'),
  benchmarkResults: (id: string) => call<BenchmarkResultFile>(`/benchmark/${id}/results`),
  benchmarkSummary: (id: string) => call<BenchmarkSummary>(`/benchmark/${id}/summary`),
  review: (id: string) => call<Review>(`/projects/${id}/review`),
  appStatus: (id: string) => call<AppStatus & { app_ui: AppInfo }>(`/projects/${id}/app`),
  startApp: (id: string) => call<AppStatus>(`/projects/${id}/app`, { method: 'POST' }, 30000),
  stopApp: (id: string) => call<{ stopped: boolean }>(`/projects/${id}/app`, { method: 'DELETE' }),
  eventsUrl: (id: string) => `/api/projects/${id}/events`,
}
