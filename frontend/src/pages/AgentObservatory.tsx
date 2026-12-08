// Agent observatory. Owner: Nisa (FS-07). Design: /design/09-observatory.png
// Every value comes from GET /projects/{id} (executions, session.tokens_used, token_budget).
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Download } from 'lucide-react'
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
  const [selectedId, setSelectedId] = useState<string | undefined>()

  // Load again each time a call starts or finishes, so a running project updates by itself.
  const callEvents = events.filter((e) => e.type === 'agent_started' || e.type === 'agent_finished').length
  useEffect(() => {
    api.project(id)
      .then((s) => { setSummary(s); setError(null) })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : 'Could not load the project.'))
  }, [id, callEvents])

  if (error) return <p className="card p-6 text-peach-text">{error}</p>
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
