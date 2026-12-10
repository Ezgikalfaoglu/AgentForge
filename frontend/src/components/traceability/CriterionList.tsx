// Left column of the traceability map: one card per acceptance criterion, and below it the details
// of what is picked ("Why failing?" with pytest's real message). Owner: Nisa (FS-06).
import type { ReactNode } from 'react'
import { AlertTriangle, Check, Clock, HelpCircle, X } from 'lucide-react'
import type { CriterionTrace, TestRun, TraceStatus } from '../../types/project'
import { Tag } from '../common/Tag'
import { testResult, whyFailing, type Pick } from './traceModel'

const CHIP: Record<TraceStatus, { tone: 'mint' | 'peach' | 'lemon' | 'gray'; icon: typeof Check; word: string }> = {
  passed: { tone: 'mint', icon: Check, word: 'Passed' },
  failing: { tone: 'peach', icon: X, word: 'Failing' },
  untested: { tone: 'lemon', icon: HelpCircle, word: 'Untested' },
  not_run: { tone: 'gray', icon: Clock, word: 'Not run yet' },
}
const BORDER: Record<TraceStatus, string> = {
  passed: 'border-transparent', failing: 'border-peach', untested: 'border-dashed border-lemon', not_run: 'border-transparent',
}

export function StatusTag({ status }: { status: TraceStatus }) {
  const { tone, icon: Icon, word } = CHIP[status]
  return <Tag tone={tone} className="!px-2 !py-0.5 !text-[11.5px]"><Icon size={12} strokeWidth={3} aria-hidden />{word}</Tag>
}

/** "1 test · failed in R1" / "no test yet" / "2 tests · not run yet" */
function summary(c: CriterionTrace, run: TestRun | undefined): string {
  const n = c.tests.length
  if (n === 0) return 'no test yet'
  const tests = `${n} test${n === 1 ? '' : 's'}`
  if (!run) return `${tests} · not run yet`
  return `${tests} · ${c.status === 'passed' ? 'passed' : 'failed'} in ${run.id}`
}

interface Props {
  criteria: CriterionTrace[]
  run: TestRun | undefined
  pick: Pick
  onPick: (p: Pick) => void
}

export function CriterionList({ criteria, run, pick, onPick }: Props) {
  return (
    <div className="flex flex-col gap-3">
      <ul className="flex max-h-[560px] flex-col gap-3 overflow-y-auto pr-1" aria-label="Acceptance criteria">
        {criteria.map((c) => {
          const picked = pick?.kind === 'criterion' && pick.id === c.criterion_id
          return (
            <li key={c.criterion_id}>
              <button
                type="button" aria-pressed={picked}
                onClick={() => onPick(picked ? null : { kind: 'criterion', id: c.criterion_id })}
                className={`card flex w-full flex-col items-start gap-2 border-2 p-4 text-left transition hover:-translate-y-0.5
                  ${BORDER[c.status]} ${picked ? '!border-indigo ring-4 ring-indigo/20' : ''}`}
              >
                <StatusTag status={c.status} />
                {/* Long criteria (live runs write Given/When/Then with JSON) show 3 lines; the picked card opens fully. */}
                <span className={`break-words text-[14.5px] font-bold leading-snug ${picked ? '' : 'line-clamp-3'}`} title={picked ? undefined : c.text}>
                  <span className="font-mono text-[13px] text-indigo-text">{c.criterion_id}</span> · {c.text}
                </span>
                <span className="help">{summary(c, run)}</span>
              </button>
            </li>
          )
        })}
      </ul>
      <Details criteria={criteria} run={run} pick={pick} />
    </div>
  )
}

/** The box under the list: why a criterion fails, or the last result of a picked test. */
function Details({ criteria, run, pick }: { criteria: CriterionTrace[]; run: TestRun | undefined; pick: Pick }) {
  if (!pick) {
    return <Box title="How to read this">Pick a criterion, a test or a file. Its links light up on the map and the details appear here.</Box>
  }
  if (pick.kind === 'criterion') {
    const c = criteria.find((x) => x.criterion_id === pick.id)
    if (!c) return null
    if (c.status === 'untested') return <Box title="Why “Untested”?" warn>No test claims to check this criterion, so nothing proves it works.</Box>
    if (c.status === 'not_run') return <Box title="Why “Not run yet”?">Its tests exist, but pytest has not run them yet.</Box>
    if (c.status === 'passed') return <Box title="Why “Passed”?">Every test linked to it passed in run {run?.id}: {c.tests.join(', ')}.</Box>
    return (
      <Box title="Why “Failing”?" warn>
        {whyFailing(c, run).map((f) => (
          <span key={f.test} className="block">
            <b className="font-mono text-[12.5px]">{f.test}</b>{' '}
            {f.outcome === 'missing' ? `did not run in ${run?.id}.` : `${f.outcome} in ${run?.id}.`}
            {f.message && <PytestMessage text={f.message} />}
          </span>
        ))}
      </Box>
    )
  }
  if (pick.kind === 'test') {
    const r = testResult(pick.id, run)
    const checks = criteria.filter((c) => c.tests.includes(pick.id)).map((c) => c.criterion_id)
    return (
      <Box title={pick.id} warn={!!r && (r.outcome === 'failed' || r.outcome === 'error')}>
        {r ? `${r.outcome[0].toUpperCase()}${r.outcome.slice(1)} in ${run?.id}.` : run ? `Did not run in ${run.id}.` : 'Not run yet.'}
        {' '}Checks {checks.join(', ') || 'no criterion'}.
        {r?.message && <PytestMessage text={r.message} />}
      </Box>
    )
  }
  const builds = criteria.filter((c) => c.files.includes(pick.id)).map((c) => c.criterion_id)
  return <Box title={pick.id}>Planned by the Architect and written by the Developer. It builds {builds.join(', ') || 'no visible criterion'}.</Box>
}

/**
 * pytest's message: the first line is the point of the failure ("AssertionError: assert 204 == 404"),
 * the rest is Python detail. The first line is always shown; the full text opens on demand.
 */
function PytestMessage({ text }: { text: string }) {
  const lines = text.trim().split('\n')
  const first = lines.find((l) => l.trim()) ?? ''
  const more = lines.length > 1
  const code = 'block whitespace-pre-wrap break-all rounded-lg bg-ink px-2 py-1.5 font-mono text-[11.5px] text-white'
  return (
    <span className="mt-1 block">
      <code className={code}>{first.trim()}</code>
      {more && (
        <details className="mt-1">
          <summary className="cursor-pointer text-[12px] font-bold text-indigo-text">Show full output</summary>
          <code className={`${code} mt-1 max-h-48 overflow-auto`}>{text.trim()}</code>
        </details>
      )}
    </span>
  )
}

function Box({ title, warn, children }: { title: string; warn?: boolean; children: ReactNode }) {
  return (
    <section className={`rounded-card border-2 border-dashed p-4 text-[13px] leading-relaxed ${warn ? 'border-peach/60 bg-peach-tint/40' : 'border-line bg-white'}`} aria-live="polite">
      <h3 className="mb-1 flex items-center gap-1.5 break-all font-extrabold">{warn && <AlertTriangle size={14} className="text-peach-text" aria-hidden />}{title}</h3>
      {children}
    </section>
  )
}
