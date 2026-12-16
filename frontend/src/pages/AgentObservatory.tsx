// Agent observatory. Owner: Nisa (FS-07). Design: /design/09-observatory.png
// Every value comes from GET /projects/{id} (executions, session.tokens_used, token_budget).
import { useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { PageQuestion } from '../components/common/PageQuestion'
import { Download, Eye } from 'lucide-react'
import { api, type ProjectSummary } from '../services/api'
import { useProjectEvents } from '../hooks/useProjectEvents'
import { Button } from '../components/common/Button'
import { ConnectionBadge } from '../components/workspace/ConnectionBadge'
import { CallDetail } from '../components/observatory/CallDetail'
import { CallList } from '../components/observatory/CallList'
import { ProjectPicker } from '../components/observatory/ProjectPicker'
import { RunTimeline } from '../components/observatory/RunTimeline'
import { StatCards } from '../components/observatory/StatCards'
import { downloadJson } from '../components/observatory/downloadJson'
import { callStats, timeline } from '../components/observatory/observatoryStats'

export default function AgentObservatory() {
  const { id } = useParams()
  return id ? <Observatory key={id} id={id} /> : <ProjectPicker />
}

function Observatory({ id }: { id: string }) {
  const { events, connection, runLabel } = useProjectEvents(id)
  const [summary, setSummary] = useState<ProjectSummary | null>(null)
  const [error, setError] = useState<string | null>(null)
  // ?call=<id> (from the workspace's agent flow) opens with that call picked; an unknown id falls back to the last call.
  const [params] = useSearchParams()
  const [selectedId, setSelectedId] = useState<string | undefined>(() => params.get('call') ?? undefined)

  // Load again when calls start or finish, so a running project updates by itself. Past events are
  // replayed on open, so reloads are grouped: one request after the events stop arriving (FS-10, known issue #9).
  const callEvents = events.filter((e) => e.type === 'agent_started' || e.type === 'agent_finished').length
  useEffect(() => {
    const t = window.setTimeout(() => {
      api.project(id)
        .then((s) => { setSummary(s); setError(null) })
        .catch((e: unknown) => setError(e instanceof Error ? e.message : 'Could not load the project.'))
    }, callEvents === 0 ? 0 : 300)
    return () => window.clearTimeout(t)
  }, [id, callEvents])

  if (error) {
    return (
      <section className="card flex flex-col items-start gap-3 p-6">
        <h1 className="h1 text-[26px]">Agent observatory</h1>
        <p role="alert" className="text-peach-text">{error === 'Project session not found' ? 'This project was not found. It may have been deleted.' : error}</p>
        <Link to="/observatory" className="btn-secondary">Pick a project</Link>
      </section>
    )
  }
  if (!summary) return <p className="help p-6">Loading agent calls…</p>

  const calls = summary.executions
  const running = summary.session.status === 'running'
  const selected = calls.find((c) => c.id === selectedId) ?? calls[calls.length - 1]
  const line = timeline(calls)

  return (
    <section className="flex flex-col gap-5">
      <header className="flex items-start justify-between gap-6">
        <div className="flex min-w-0 flex-col gap-1">
          <p className="help truncate text-[13.5px] font-semibold">
            <Link className="hover:text-indigo-text" to={`/workspace/${id}`}>{summary.session.title}</Link> / Agents
          </p>
          <PageQuestion icon={Eye}>What did each agent get, return and cost?</PageQuestion>
          <h1 className="h1">Agent observatory</h1>
          <p className="text-ink-muted">See what each agent received, what it returned and what it cost.</p>
        </div>
        <div className="flex shrink-0 flex-col items-end gap-3">
          <ConnectionBadge connection={connection} runLabel={runLabel} />
          <div className="flex gap-2">
            <Link className="btn-secondary" to={`/workspace/${id}`}>Back to workspace</Link>
            <Button variant="secondary" disabled={calls.length === 0} onClick={() => downloadJson(`${id}-trace.json`, calls)}>
              <Download size={18} aria-hidden />Export trace (JSON)
            </Button>
          </div>
        </div>
      </header>
      <StatCards stats={callStats(calls)} tokensUsed={summary.session.tokens_used} budget={summary.token_budget} running={running} />
      {calls.length === 0
        ? <p className="card help p-6">No agent has been called yet.</p>
        : (
          <>
            <RunTimeline seconds={line.seconds} lanes={line.lanes} selectedId={selected?.id} onSelect={(c) => setSelectedId(c.id)} />
            <div className="grid grid-cols-[minmax(320px,400px)_1fr] items-start gap-4">
              <CallList calls={calls} selectedId={selected?.id} onSelect={(c) => setSelectedId(c.id)} />
              <CallDetail call={selected} />
            </div>
          </>
        )}
    </section>
  )
}
