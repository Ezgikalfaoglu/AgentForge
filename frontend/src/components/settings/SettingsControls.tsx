import { useEffect, useState } from 'react'
import { Button } from '../common/Button'
import { StatusChip } from '../common/StatusChip'
import { Tag } from '../common/Tag'
import { api } from '../../services/api'
import type { BuildMode } from '../../types/project'

export interface HealthData { status: string | null; mode: 'live' | 'offline' | null; llmConfigured: boolean | null }

export function parseHealth(value: unknown): HealthData {
  const data = value && typeof value === 'object' ? value as Record<string, unknown> : {}
  return {
    status: typeof data.status === 'string' && data.status.trim() ? data.status : null,
    mode: data.mode === 'live' || data.mode === 'offline' ? data.mode : null,
    llmConfigured: typeof data.llm_configured === 'boolean' ? data.llm_configured : null,
  }
}

export function HealthPanel() {
  const [attempt, setAttempt] = useState(0)
  const [health, setHealth] = useState<HealthData | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  useEffect(() => {
    let active = true
    api.health().then((value: unknown) => {
      if (active) setHealth(parseHealth(value))
    }).catch((e: unknown) => {
      if (active) setError(e instanceof Error ? e.message : 'Could not reach the backend.')
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [attempt])
  function retry() { setHealth(null); setError(null); setLoading(true); setAttempt((n) => n + 1) }
  const complete = health !== null && health.status !== null && health.mode !== null && health.llmConfigured !== null
  return (
    <div className="flex flex-col gap-4">
      <div className="rounded-2xl bg-indigo-tint p-4 text-sm text-indigo-text">Connection details come from the backend health endpoint. API keys stay on the server.</div>
      <div aria-live="polite" className="rounded-2xl border border-line p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <b>Backend connection</b>
          <StatusChip status={loading ? 'not_run' : error || !complete || health?.status !== 'ok' ? 'failing' : 'passed'} />
        </div>
        {loading ? <p className="help">Checking /api/health…</p> : error ? <p role="alert" className="text-sm text-pink-text">{error}</p> : health && (
          <>
            <dl className="grid gap-2 text-sm sm:grid-cols-3">
              <div><dt className="help">Status</dt><dd className="font-bold">{health.status ?? 'Unknown'}</dd></div>
              <div><dt className="help">Mode</dt><dd><Tag tone={health.mode === 'offline' ? 'lemon' : 'gray'}>{health.mode ?? 'Unknown'}</Tag></dd></div>
              <div><dt className="help">LLM configured</dt><dd className="font-bold">{health.llmConfigured === null ? 'Unknown' : health.llmConfigured ? 'Yes' : 'No'}</dd></div>
            </dl>
            {!complete && <p role="alert" className="mt-3 text-sm text-peach-text">The health response is missing expected fields.</p>}
          </>
        )}
      </div>
      <Button type="button" variant="secondary" className="self-start" onClick={retry} disabled={loading}>Run checks again</Button>
    </div>
  )
}

export function ModePicker({ mode, onChange }: { mode: BuildMode; onChange: (mode: BuildMode) => void }) {
  return (
    <div role="group" aria-label="Build mode" className="grid gap-3 sm:grid-cols-2">
      {(['quick', 'deep'] as const).map((value) => (
        <button key={value} type="button" aria-pressed={mode === value} onClick={() => onChange(value)}
          className={`flex flex-col gap-1 rounded-[18px] border-2 p-4 text-left ${mode === value ? 'border-indigo bg-indigo-tint' : 'border-line bg-white'}`}>
          <b className="capitalize">{value}</b>
          <span className="help">{value === 'quick' ? 'Up to 1 fix round' : 'Up to 3 fix rounds'}</span>
        </button>
      ))}
    </div>
  )
}
