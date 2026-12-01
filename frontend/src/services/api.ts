// Frontend-backend contract: docs/api-contracts/api.md. Owner: Nisa.
import type { Claim, Evidence, ResearchGraph, ResearchReport, ResearchRequest, ResearchSession, Source } from '../types/research'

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
      throw new ApiError(res.status, body.detail ?? res.statusText)
    }
    return res.json() as Promise<T>
  } finally {
    clearTimeout(timer)
  }
}

export const api = {
  health: () => call<{ status: string; mode: 'live' | 'offline' }>('/health'),
  startResearch: (req: ResearchRequest) => call<{ id: string; run_label: string }>('/research', { method: 'POST', body: JSON.stringify(req) }),
  history: (q = '') => call<Array<Pick<ResearchSession, 'id' | 'title' | 'status' | 'run_label' | 'favorite' | 'created_at' | 'updated_at'>>>(`/research/history?q=${encodeURIComponent(q)}`),
  session: (id: string) => call<{ session: ResearchSession }>(`/research/${id}`),
  graph: (id: string) => call<ResearchGraph>(`/research/${id}/graph`),
  sources: (id: string) => call<Source[]>(`/research/${id}/sources`),
  evidence: (id: string) => call<Evidence[]>(`/research/${id}/evidence`),
  claims: (id: string) => call<{ claims: Claim[] }>(`/research/${id}/claims`),
  report: (id: string) => call<ResearchReport>(`/research/${id}/report`),
  eventsUrl: (id: string) => `/api/research/${id}/events`,
}
