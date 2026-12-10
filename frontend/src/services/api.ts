// Frontend-backend contract: docs/api-contracts/api.md. Owner: Nisa.
import type { AgentExecution, CodeBundle, Design, ProjectGraph, ProjectRequest, ProjectSession, Requirements, Review, StoryTrace, TestBundle, TestRun } from '../types/project'

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

async function call<T>(path: string, init?: RequestInit, timeoutMs = 20000): Promise<T> {
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), timeoutMs)
  try {
    const res = await fetch(`/api${path}`, { ...init, signal: ctrl.signal, headers: { 'Content-Type': 'application/json', ...init?.headers } })
    if (!res.ok) {
      const body = await res.json().catch(() => ({ detail: res.statusText }))
      throw new ApiError(res.status, typeof body.detail === 'string' ? body.detail : res.statusText)
    }
    return res.json() as Promise<T>
  } finally {
    clearTimeout(timer)
  }
}

export interface ProjectSummary {
  session: ProjectSession; requirements: Requirements | null; design: Design | null; executions: AgentExecution[]; fix_rounds: number; token_budget: number
  counts: { stories: number; files: number; tests: number; runs: number }
}

/** RK-06: where the QA agent's coverage map and its test files disagree (agent mistakes, not app errors). */
export interface TraceWarning {
  kind: 'unknown_criterion' | 'test_not_in_coverage' | 'unparsable_test_file'
  message: string
  test?: string
  criterion_id?: string
  file?: string
}

export const api = {
  health: () => call<{ status: string; mode: 'live' | 'offline' }>('/health'),
  startProject: (req: ProjectRequest) => call<{ id: string; run_label: string }>('/projects', { method: 'POST', body: JSON.stringify(req) }),
  history: (q = '') => call<Array<Pick<ProjectSession, 'id' | 'title' | 'status' | 'run_label' | 'favorite' | 'created_at' | 'updated_at'>>>(`/projects/history?q=${encodeURIComponent(q)}`),
  project: (id: string) => call<ProjectSummary>(`/projects/${id}`),
  graph: (id: string) => call<ProjectGraph>(`/projects/${id}/graph`),
  code: (id: string, version?: number) => call<{ versions: number; code: CodeBundle; tests: TestBundle | null }>(`/projects/${id}/code${version ? `?version=${version}` : ''}`),
  tests: (id: string) => call<{ runs: TestRun[]; fix_rounds: number; stop_reason: string | null }>(`/projects/${id}/tests`),
  traceability: (id: string) => call<StoryTrace[]>(`/projects/${id}/traceability`),
  traceabilityWarnings: (id: string) => call<TraceWarning[]>(`/projects/${id}/traceability/warnings`),
  review: (id: string) => call<Review>(`/projects/${id}/review`),
  eventsUrl: (id: string) => `/api/projects/${id}/events`,
}
