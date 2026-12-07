// Live project workspace. Owner: Nisa (FS-03, FS-04, FS-05). Design: /design/05-workspace.png
// Baseline wiring: events -> activity feed, graph refetched on every event. Build the full design on top.
import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { api } from '../services/api'
import { useProjectEvents } from '../hooks/useProjectEvents'
import { ConnectionBadge } from '../components/workspace/ConnectionBadge'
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
  return (
    <section className="flex flex-col gap-4">
      <div className="flex items-center justify-between"><h1 className="h1 text-[26px]">Live workspace</h1>
      <ConnectionBadge connection={connection} runLabel={runLabel} />
        {done && <Link className="btn-primary" to={`/delivery/${id}`}>Open delivery</Link>}</div>
      <div className="grid grid-cols-[280px_1fr_300px] gap-4">
        <aside className="card flex max-h-[600px] flex-col gap-2 overflow-auto p-4"><h2 className="font-extrabold">What’s happening</h2>
          {events.map((e) => <div key={e.id} className="rounded-xl bg-mist px-3 py-2 text-[13px]"><b>{e.agent ?? 'system'}</b> · {e.type.replaceAll('_', ' ')}</div>)}</aside>
        <div className="card p-2">{graph ? <BuildCanopy graph={graph} onSelect={setSelected} /> : <p className="help p-6">Waiting for the first event…</p>}</div>
        <aside className="card p-4"><h2 className="font-extrabold">Details</h2>
          <p className="help mt-2">{node ? `${node.kind} · ${node.label}` : 'Click a node to inspect it.'}</p></aside>
      </div>
    </section>
  )
}
