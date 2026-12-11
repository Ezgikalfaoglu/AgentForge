// Live project workspace. Owner: Nisa (FS-03, FS-04, FS-05, FS-06 link). Design: /design/05-workspace.png
import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { api } from '../services/api'
import { useProjectEvents } from '../hooks/useProjectEvents'
import { ConnectionBadge } from '../components/workspace/ConnectionBadge'
import { Inspector } from '../components/workspace/Inspector'
import { StepProgress } from '../components/workspace/StepProgress'
import { ActivityFeed } from '../components/workspace/ActivityFeed'
import { buildSteps } from '../components/workspace/buildSteps'
import { BuildCanopy } from '../components/graph/BuildCanopy'
import { PageScaffold } from '../components/common/PageScaffold'
import type { ProjectGraph } from '../types/project'

export default function ProjectWorkspace() {
  const { id } = useParams()
  const { events, done, connection, runLabel } = useProjectEvents(id)
  const [graph, setGraph] = useState<ProjectGraph | null>(null)
  const [selected, setSelected] = useState<string | null>(null)

  useEffect(() => { if (id) api.graph(id).then(setGraph).catch(() => setGraph(null)) }, [id, events.length])

  if (!id) return <PageScaffold title="Live workspace" subtitle="Start a request on Home to watch the team build it." owner="Nisa" design="05-workspace.png"
    tasks={['FS-03 agent pipeline lane, activity feed, inspector', 'FS-04 Build Canopy custom nodes and layout', 'FS-05 live events with reconnect']} />

  const node = graph?.nodes.find((n) => n.id === selected)
  const started = events.find((e) => e.type === 'project_started')
  const request = (started?.payload.description as string | undefined) ?? ''
  const steps = buildSteps(events)
  return (
    <section className="flex flex-col gap-4">
      <header className="flex items-start justify-between gap-6">
        <div className="flex flex-col gap-2">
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
      <StepProgress steps={steps} />
      <div className="grid grid-cols-[280px_1fr_300px] gap-4">
        <ActivityFeed events={events} />
        <div className="card p-2">{graph ? <BuildCanopy graph={graph} onSelect={setSelected} /> : <p className="help p-6">Waiting for the first event…</p>}</div>
        <Inspector node={node} graph={graph} />
 </div>
    </section>
  )
}
