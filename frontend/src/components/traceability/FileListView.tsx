// "File list" view of the traceability map: every code file, the criteria it builds and the tests
// that check them. Same picking as the map. Owner: Nisa (FS-06).
import { FileCode } from 'lucide-react'
import type { CriterionTrace } from '../../types/project'
import { StatusTag } from './CriterionList'
import { fileRows, litFor, withoutFiles, type Pick } from './traceModel'

interface Props {
  criteria: CriterionTrace[]
  pick: Pick
  onPick: (p: Pick) => void
}

export function FileListView({ criteria, pick, onPick }: Props) {
  const rows = fileRows(criteria)
  const lit = litFor(pick, criteria)
  const dim = (id: string) => (pick !== null && !lit.has(id) ? 'opacity-30' : '')
  const orphans = withoutFiles(criteria)

  if (criteria.length === 0) return <div className="card p-8 text-center"><p className="help">No criteria match the search and filters.</p></div>

  return (
    <div className="flex flex-col gap-3">
      {rows.map((r) => (
        <section key={r.file} className={`card flex flex-col gap-3 p-4 transition-opacity ${dim(r.file)}`}>
          <header className="flex items-center gap-2">
            <button type="button" aria-pressed={pick?.kind === 'file' && pick.id === r.file}
              onClick={() => onPick(pick?.id === r.file ? null : { kind: 'file', id: r.file })}
              className="flex items-center gap-2 rounded-lg font-mono text-[14px] font-bold hover:text-indigo-text">
              <FileCode size={18} className="text-mint-text" aria-hidden />{r.file}
            </button>
            <StatusTag status={r.status} />
            <span className="help ml-auto">{r.criteria.length} criteria · {r.tests.length} tests</span>
          </header>
          <ul className="grid gap-2 md:grid-cols-2">
            {r.criteria.map((c) => (
              <li key={c.criterion_id} className={`rounded-xl bg-mist p-3 transition-opacity ${dim(c.criterion_id)}`}>
                <button type="button" className="flex w-full flex-col items-start gap-1 text-left"
                  onClick={() => onPick(pick?.id === c.criterion_id ? null : { kind: 'criterion', id: c.criterion_id })}>
                  <span className="flex items-center gap-2"><StatusTag status={c.status} /><b className="font-mono text-[12.5px] text-indigo-text">{c.criterion_id}</b></span>
                  <span className="text-[13px] font-semibold">{c.text}</span>
                  <span className="help font-mono">{c.tests.join(', ') || 'no test yet'}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {orphans.length > 0 && (
        <section className="card flex flex-col gap-2 border-2 border-dashed border-lemon p-4">
          <h3 className="font-extrabold">Criteria without a planned file</h3>
          <p className="help">The Architect planned no file for these stories.</p>
          <ul className="flex flex-wrap gap-2">{orphans.map((c) => <li key={c.criterion_id}><StatusTag status={c.status} /> <b className="font-mono text-[12.5px]">{c.criterion_id}</b></li>)}</ul>
        </section>
      )}
    </div>
  )
}
