// The "Details" panel on the right of the workspace. Owner: Nisa (FS-03). Text comes from explainNode.ts.
// With no node picked it shows the project at a glance, so the panel is never empty.
import { Fragment } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, Check, ClipboardList, Eye, FlaskConical, MousePointerClick, X } from 'lucide-react'
import type { GraphNode, ProjectGraph } from '../../types/project'
import { explainNode, projectGlance } from './explainNode'

// Agent flow boxes use the call id as node id, so the observatory can open with that call already picked.
export const observatoryHref = (projectId: string, callId: string) =>
  `/observatory/${encodeURIComponent(projectId)}?call=${encodeURIComponent(callId)}`

interface Props { node: GraphNode | undefined; graph?: ProjectGraph | null; projectId?: string }

export function Inspector({ node, graph, projectId }: Props) {
  if (!node) return <Glance graph={graph ?? null} />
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
      {node.kind === 'agent' && projectId && (
        <Link className="btn-secondary justify-center" to={observatoryHref(projectId, node.id)}>
          <Eye size={17} aria-hidden />Open in Agent observatory
        </Link>
      )}
    </aside>
  )
}
const count = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`

function Glance({ graph }: { graph: ProjectGraph | null }) {
  const g = graph ? projectGlance(graph) : null
  return (
    <aside className="card flex flex-col gap-4 p-4">
      <h2 className="font-extrabold">Project at a glance</h2>
      {!g || g.stories === 0 ? (
        <p className="help">The agents are reading your request. Stories, files and tests appear here as they are made.</p>
      ) : (
        <ul className="flex flex-col gap-3 text-[13.5px]">
          <li className="flex items-start gap-2">
            <ClipboardList size={17} className="mt-0.5 shrink-0 text-indigo-text" aria-hidden />
            <span><b>{count(g.stories, 'story', 'stories')}</b> · {count(g.criteria, 'criterion', 'criteria')}
              {g.files > 0 && <> · {count(g.files, 'file', 'files')}</>}{g.tests > 0 && <> · {count(g.tests, 'test', 'tests')}</>}</span>
          </li>
          <li className="flex items-start gap-2">
            <FlaskConical size={17} className="mt-0.5 shrink-0 text-peach-text" aria-hidden />
            {g.runs.length === 0 ? <span className="text-ink-muted">Waiting for the first test run…</span> : (
              <span className="flex flex-wrap items-center gap-x-1.5 gap-y-1">
                {g.runs.map((r, i) => (
                  <Fragment key={r.id}>
                    {i > 0 && <><ArrowRight size={13} className="text-ink-soft" aria-hidden /><span className="text-ink-muted">fix round {r.round}</span><ArrowRight size={13} className="text-ink-soft" aria-hidden /></>}
                    <span className={`inline-flex items-center gap-1 font-bold ${r.ok ? 'text-mint-text' : 'text-peach-text'}`}>
                      {r.id}: {r.passed !== null ? `${r.passed}/${r.total} passed` : r.ok ? 'passed' : 'failing'}
                      {r.ok ? <Check size={13} strokeWidth={3} aria-label="passed" /> : <X size={13} strokeWidth={3} aria-label="failing" />}
                    </span>
                  </Fragment>
                ))}
              </span>
            )}
          </li>
          <li className="flex items-start gap-2">
            {g.review === 'approve' ? <Check size={17} className="mt-0.5 shrink-0 text-mint-text" aria-hidden /> : <X size={17} className={`mt-0.5 shrink-0 ${g.review ? 'text-pink-text' : 'text-ink-soft'}`} aria-hidden />}
            <span>{g.review === 'approve' ? <>Reviewer: <b>Approved</b></> : g.review ? <>Reviewer: <b>Changes requested</b></> : <span className="text-ink-muted">Waiting for the review…</span>}</span>
          </li>
        </ul>
      )}
      <p className="help flex items-center gap-1.5 rounded-xl bg-mist p-3"><MousePointerClick size={15} aria-hidden />Click any node in the graph to see what it means.</p>
    </aside>
  )
}
