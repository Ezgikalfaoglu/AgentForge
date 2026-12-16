// Live project workspace. Owner: Nisa (FS-03, FS-04, FS-05, FS-06 link, FS-10 states). Design: /design/05-workspace.png
import { useEffect, useState } from 'react'
import { useParams, useSearchParams, Link } from 'react-router-dom'
import { Sprout } from 'lucide-react'
import { PageQuestion } from '../components/common/PageQuestion'
import { api, ApiError } from '../services/api'
import { useProjectEvents } from '../hooks/useProjectEvents'
import { ConnectionBadge } from '../components/workspace/ConnectionBadge'
import { Inspector } from '../components/workspace/Inspector'
import { StepProgress } from '../components/workspace/StepProgress'
import { ActivityFeed } from '../components/workspace/ActivityFeed'
import { buildSteps } from '../components/workspace/buildSteps'
import { BuildCanopy, type GraphMode } from '../components/graph/BuildCanopy'
import { ProjectPicker } from '../components/observatory/ProjectPicker'
import type { ProjectGraph } from '../types/project'

export default function ProjectWorkspace() {
  const { id } = useParams()
  if (!id) {
    return <ProjectPicker basePath="/workspace" title="Live workspace" action="Open workspace"
      subtitle="Pick a project to watch the team build it, or start a new one on Home."
      emptyText="Start a project on Home, then watch the team build it here." />
  }
  return <Workspace key={id} id={id} />
}

function Workspace({ id }: { id: string }) {
  const { events, done, connection, runLabel } = useProjectEvents(id)
  const [graph, setGraph] = useState<ProjectGraph | null>(null)
  const [flow, setFlow] = useState<ProjectGraph | null>(null)
  const [mode, setMode] = useState<GraphMode>('build')
  // ?node=<id> (from Delivery's "Show in canopy", GA-08) opens with that node picked.
  const [params] = useSearchParams()
  const [selected, setSelected] = useState<string | null>(() => params.get('node'))
  const [missing, setMissing] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Does the project exist at all? Without this an unknown id keeps "Reconnecting…" for ever.
  useEffect(() => {
    api.project(id).then(() => setError(null)).catch((e: unknown) => {
      if (e instanceof ApiError && e.status === 404) setMissing(true)
      else setError(e instanceof Error ? e.message : 'Could not load the project.')
    })
  }, [id, connection])

  // The graph follows the events. Past events are replayed on open, so reloads are grouped:
  // one request after the events stop arriving, not one per event.
  useEffect(() => {
    const t = window.setTimeout(() => {
      api.graph(id).then(setGraph).catch(() => undefined)
      // The agent flow is loaded only while its tab is open (FS-04, RK-08 mode=agents).
      if (mode === 'agents') api.graph(id, 'agents').then(setFlow).catch(() => undefined)
    }, events.length === 0 ? 0 : 300)
    return () => window.clearTimeout(t)
  }, [id, events.length, mode])

  if (missing) {
    return (
      <section className="card mx-auto mt-6 flex max-w-[560px] flex-col items-center gap-3 p-10 text-center">
        <h1 className="h1 text-[28px]">Project not found</h1>
        <p className="text-ink-muted">There is no project with the id <code className="font-mono text-[14px]">{id}</code>. It may have been deleted.</p>
        <div className="mt-2 flex gap-2"><Link to="/workspace" className="btn-secondary">Pick a project</Link><Link to="/" className="btn-primary">Start a new one</Link></div>
      </section>
    )
  }

  const node = (mode === 'agents' ? flow : graph)?.nodes.find((n) => n.id === selected)
  const started = events.find((e) => e.type === 'project_started')
  const request = (started?.payload.description as string | undefined) ?? ''
  const steps = buildSteps(events)
  return (
    <section className="flex flex-col gap-4">
      <header className="flex items-start justify-between gap-6">
        <div className="flex flex-col gap-2">
          <PageQuestion icon={Sprout}>What is the team doing right now?</PageQuestion>
          <h1 className="h1 text-[26px]">Live workspace</h1>
          {request && <p className="text-[17px] font-bold">{request}</p>}
          <ConnectionBadge connection={connection} runLabel={runLabel} />
        </div>
        <div className="flex gap-2">
          <Link className="btn-secondary" to={`/traceability/${id}`}>Traceability</Link>
          <Link className="btn-secondary" to={`/observatory/${id}`}>Agent observatory</Link>
          {done && <Link className="btn-primary" to={`/delivery/${id}`}>Open delivery</Link>}
        </div>
      </header>
      {error && <p role="alert" className="rounded-xl bg-pink-tint px-4 py-3 text-sm font-semibold text-pink-text">{error}</p>}
      <StepProgress steps={steps} />
      {/* 1280 px: narrower side panels; from 1400 px the widths of the design. minmax(0,1fr) lets the graph shrink. */}
      <div className="grid grid-cols-[240px_minmax(0,1fr)_260px] gap-4 min-[1400px]:grid-cols-[280px_minmax(0,1fr)_300px]">
        <ActivityFeed events={events} />
        <div className="card p-2">{graph ? <BuildCanopy graph={graph} flow={flow} mode={mode} onModeChange={setMode} onSelect={setSelected} initialPick={selected} /> : <p className="help p-6">Waiting for the first event…</p>}</div>
        <Inspector node={node} graph={graph} projectId={id} />
      </div>
    </section>
  )
}
