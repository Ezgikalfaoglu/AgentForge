// Traceability map. Owner: Nisa (FS-06). Design: /design/06-traceability.png
// Data: GET /projects/{id}/traceability, /tests (every real pytest run) and /traceability/warnings (RK-06).
// Logic lives in components/traceability/traceModel.ts; this page only loads data and lays out.
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { PageQuestion } from '../components/common/PageQuestion'
import { AlertTriangle, ListChecks, Search } from 'lucide-react'
import { api, type TraceWarning } from '../services/api'
import { useProjectEvents } from '../hooks/useProjectEvents'
import type { StoryTrace, TestRun, TraceStatus } from '../types/project'
import { ConnectionBadge } from '../components/workspace/ConnectionBadge'
import { ProjectPicker } from '../components/observatory/ProjectPicker'
import { CriterionList } from '../components/traceability/CriterionList'
import { FileListView } from '../components/traceability/FileListView'
import { TraceMap } from '../components/traceability/TraceMap'
import { countByStatus, criteriaOf, sortForReading, traceInRun, visibleCriteria, type Pick } from '../components/traceability/traceModel'

export default function TraceabilityMap() {
  const { id } = useParams()
  return id ? <Traceability key={id} id={id} /> : (
    <ProjectPicker basePath="/traceability" title="Traceability map" action="Open traceability"
      subtitle="Pick a project to see which tests prove each acceptance criterion and which files build it."
      emptyText="Start a project on Home, then check its traceability here." />
  )
}

const FILTERS: { status: TraceStatus; label: string; dot: string }[] = [
  { status: 'passed', label: 'Passed', dot: 'bg-mint' },
  { status: 'failing', label: 'Failing', dot: 'bg-peach' },
  { status: 'untested', label: 'Untested', dot: 'bg-lemon' },
  { status: 'not_run', label: 'Not run', dot: 'bg-ink-soft' },
]

const runName = (r: TestRun) => `Run ${r.id} · ${r.round === 0 ? 'first run' : `after fix round ${r.round}`}`

function Traceability({ id }: { id: string }) {
  const { events, connection, runLabel } = useProjectEvents(id)
  const [title, setTitle] = useState('')
  const [trace, setTrace] = useState<StoryTrace[] | null>(null)
  const [runs, setRuns] = useState<TestRun[]>([])
  const [warnings, setWarnings] = useState<TraceWarning[]>([])
  const [error, setError] = useState<string | null>(null)
  const [runId, setRunId] = useState<string | null>(null) // null = always the latest run
  const [view, setView] = useState<'map' | 'list'>('map')
  const [query, setQuery] = useState('')
  const [hidden, setHidden] = useState<Set<TraceStatus>>(new Set())
  const [pick, setPick] = useState<Pick>(null)

  const load = useCallback(() => {
    Promise.all([api.project(id), api.traceability(id), api.tests(id), api.traceabilityWarnings(id)])
      .then(([p, t, tests, w]) => { setTitle(p.session.title); setTrace(t); setRuns(tests.runs); setWarnings(w); setError(null) })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : 'Could not load the traceability.'))
  }, [id])

  // Load once, then again while a project runs. Past events are replayed on open, so reloads are
  // grouped: one request after the events stop arriving, not one per event.
  useEffect(() => {
    const t = window.setTimeout(load, events.length === 0 ? 0 : 400)
    return () => window.clearTimeout(t)
  }, [load, events.length])

  const run = runs.find((r) => r.id === runId) ?? runs[runs.length - 1]
  const all = useMemo(() => criteriaOf(traceInRun(trace ?? [], run)), [trace, run])
  const shown = useMemo(() => sortForReading(visibleCriteria(all, query, hidden)), [all, query, hidden])
  const counts = useMemo(() => countByStatus(all), [all])

  // A pick that the search or filters hide is dropped, so nothing invisible stays lit.
  useEffect(() => {
    if (!pick) return
    const still = pick.kind === 'criterion' ? shown.some((c) => c.criterion_id === pick.id)
      : shown.some((c) => (pick.kind === 'test' ? c.tests : c.files).includes(pick.id))
    if (!still) setPick(null)
  }, [shown, pick])

  const toggle = (s: TraceStatus) => setHidden((cur) => {
    const next = new Set(cur)
    if (next.has(s)) next.delete(s)
    else next.add(s)
    return next
  })

  if (error) {
    return <section className="card flex flex-col gap-2 p-6"><h1 className="h1">Traceability map</h1><p className="text-peach-text">{error}</p></section>
  }
  if (!trace) return <section className="card p-6"><p className="help">Loading the traceability…</p></section>

  return (
    <section className="flex flex-col gap-4">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex flex-col gap-1">
          <p className="help font-semibold"><Link to={`/workspace/${id}`} className="hover:text-indigo-text">{title || id}</Link> / Traceability</p>
          <PageQuestion icon={ListChecks}>Is every requirement proven by a test?</PageQuestion>
          <h1 className="h1">Traceability map</h1>
          <p className="text-ink-muted">
            Pick an acceptance criterion to see which tests prove it and which files build it.{' '}
            {run ? <>Statuses come from <b>run {run.id}</b>.</> : 'No test run yet.'}
          </p>
          <ConnectionBadge connection={connection} runLabel={runLabel} />
        </div>
        <div className="flex rounded-btn bg-mist p-1" role="tablist" aria-label="View">
          {(['map', 'list'] as const).map((v) => (
            <button key={v} role="tab" aria-selected={view === v} onClick={() => setView(v)}
              className={`rounded-[10px] px-4 py-2 text-[13.5px] font-bold ${view === v ? 'bg-white shadow-sm' : 'text-ink-muted'}`}>
              {v === 'map' ? 'Map' : 'File list'}
            </button>
          ))}
        </div>
      </header>

      {warnings.length > 0 && (
        <section className="flex gap-3 rounded-card border-2 border-lemon bg-lemon-tint p-4" role="status">
          <AlertTriangle size={20} className="mt-0.5 shrink-0 text-lemon-text" aria-hidden />
          <div className="text-[13.5px]">
            <p className="font-extrabold">The agents' test plan has {warnings.length} gap{warnings.length === 1 ? '' : 's'}, so the map may be incomplete.</p>
            <ul className="mt-1 list-disc pl-5">{warnings.map((w, i) => <li key={i}>{w.message}</li>)}</ul>
          </div>
        </section>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <label className="relative w-[280px]">
          <span className="sr-only">Search criteria, tests or files</span>
          <Search size={17} className="absolute left-3.5 top-3 text-ink-soft" aria-hidden />
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search criteria, tests or files"
            className="h-[42px] w-full rounded-btn border-[1.5px] border-line bg-white pl-10 pr-3 text-[14px] outline-none focus:border-indigo" />
        </label>
        <span className="help font-semibold">Show:</span>
        {FILTERS.map((f) => {
          const on = !hidden.has(f.status)
          return (
            <button key={f.status} type="button" aria-pressed={on} onClick={() => toggle(f.status)}
              className={`flex items-center gap-2 rounded-full border-[1.5px] px-3 py-1.5 text-[13px] font-bold transition
                ${on ? 'border-indigo bg-indigo-tint text-indigo-text' : 'border-line bg-white text-ink-soft line-through'}`}>
              <span className={`h-2 w-2 rounded-full ${f.dot}`} aria-hidden />{f.label} <span className="font-semibold opacity-70">{counts[f.status]}</span>
            </button>
          )
        })}
        {runs.length > 0 && (
          <label className="ml-auto flex items-center gap-2">
            <span className="help font-semibold">Run</span>
            <select value={run?.id} onChange={(e) => { const last = runs[runs.length - 1]; setRunId(e.target.value === last.id ? null : e.target.value) }}
              className="h-[42px] rounded-btn border-[1.5px] border-line bg-white px-3 text-[14px] font-semibold outline-none focus:border-indigo">
              {runs.map((r) => <option key={r.id} value={r.id}>{runName(r)} · {r.passed}/{r.passed + r.failed + r.errors} passed</option>)}
            </select>
          </label>
        )}
      </div>

      {all.length === 0 ? (
        <section className="card p-6"><p className="help">The Requirements Analyst has not written the stories yet. The map fills in as the agents work.</p></section>
      ) : (
        <div className="grid grid-cols-[320px_1fr] items-start gap-4">
          <CriterionList criteria={shown} run={run} pick={pick} onPick={setPick} />
          {view === 'map'
            ? <TraceMap criteria={shown} run={run} pick={pick} onPick={setPick} />
            : <FileListView criteria={shown} pick={pick} onPick={setPick} />}
        </div>
      )}
    </section>
  )
}
