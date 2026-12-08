// The "Details" panel on the right of the workspace. Owner: Nisa (FS-03). Text comes from explainNode.ts.
import { Fragment } from 'react'
import type { GraphNode } from '../../types/project'
import { explainNode } from './explainNode'

export function Inspector({ node }: { node: GraphNode | undefined }) {
  if (!node) {
    return (
      <aside className="card p-4">
        <h2 className="font-extrabold">Details</h2>
        <p className="help mt-2">Click a node in the graph to see what it means.</p>
      </aside>
    )
  }
  const x = explainNode(node)
  return (
    <aside className="card flex flex-col gap-3 p-4">
      <span className="help font-bold uppercase">{x.kind}</span>
      <h2 className="font-extrabold">{x.title}</h2>
      {x.rows.length > 0 && (
        <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-[13px]">
          {x.rows.map((r) => (
            <Fragment key={r.k}>
              <dt className="text-ink-muted">{r.k}</dt>
              <dd className="font-semibold">{r.v}</dd>
            </Fragment>
          ))}
        </dl>
      )}
      <div className="rounded-xl bg-mist p-3">
        <h3 className="text-[13px] font-extrabold">What this means</h3>
        <p className="text-[13px]">{x.means}</p>
      </div>
    </aside>
  )
}