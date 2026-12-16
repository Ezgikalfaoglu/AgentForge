// Traceability map logic: criterion -> tests -> files, per test run. Owner: Nisa (FS-06).
// Pure functions, no React. Data: GET /projects/{id}/traceability (stories, criteria, tests, files)
// and GET /projects/{id}/tests (every real pytest run with its results and messages).
//
// The backend gives criterion statuses for the LAST run only. To show an earlier run (R1 before the
// fix round) the same rules as backend/core/traceability.py are applied to that run's results:
//   untested  no test claims to check the criterion
//   not_run   tests exist but there is no run
//   failing   a mapped test failed, errored or did not run at all in that run
//   passed    every mapped test passed (a skipped case does not fail it)
// traceModel.test.ts checks this against the backend's own statuses for every run of the demo.
import type { CriterionTrace, StoryTrace, TestResult, TestRun, TraceStatus } from '../../types/project'

export type Outcome = TestResult['outcome']
export type Outcomes = Map<string, Outcome>

const RANK: Record<string, number> = { error: 3, failed: 2, skipped: 1, passed: 0 }

/** pytest name -> bare test name: "tests/test_api.py::test_x[2]" -> "test_x" (same as the backend). */
export function bareName(name: string): string {
  return name.split('::').pop()!.split('[', 1)[0]
}

/** Bare test name -> worst outcome of its cases in this run (error > failed > skipped > passed). */
export function outcomesOf(run: TestRun | undefined): Outcomes | null {
  if (!run) return null
  const out: Outcomes = new Map()
  for (const r of run.results) {
    const name = bareName(r.name)
    const cur = out.get(name)
    if (cur === undefined || (RANK[r.outcome] ?? 3) > (RANK[cur] ?? 3)) out.set(name, r.outcome)
  }
  return out
}

export function statusInRun(tests: string[], outcomes: Outcomes | null): TraceStatus {
  if (tests.length === 0) return 'untested'
  if (!outcomes) return 'not_run'
  const bad = tests.some((t) => { const o = outcomes.get(t); return o === undefined || o === 'failed' || o === 'error' })
  return bad ? 'failing' : 'passed'
}

/** Story status from its criteria, same order of importance as the backend. */
export function combine(statuses: TraceStatus[]): TraceStatus {
  if (statuses.length === 0) return 'not_run'
  for (const s of ['failing', 'untested', 'not_run'] as const) if (statuses.includes(s)) return s
  return 'passed'
}

/** The traceability as it was in one run. Without a run the backend statuses are kept as they are. */
export function traceInRun(trace: StoryTrace[], run: TestRun | undefined): StoryTrace[] {
  if (!run) return trace
  const outcomes = outcomesOf(run)
  return trace.map((s) => {
    const criteria = s.criteria.map((c) => ({ ...c, status: statusInRun(c.tests, outcomes) }))
    return { ...s, criteria, status: combine(criteria.map((c) => c.status)) }
  })
}

export const criteriaOf = (trace: StoryTrace[]): CriterionTrace[] => trace.flatMap((s) => s.criteria)

/** Most important first: failing, untested, not run, passed; inside a group the backend order (US-1.1, US-1.2 …). */
export function sortForReading(criteria: CriterionTrace[]): CriterionTrace[] {
  const order: Record<TraceStatus, number> = { failing: 0, untested: 1, not_run: 2, passed: 3 }
  return criteria.map((c, i) => ({ c, i })).sort((a, b) => order[a.c.status] - order[b.c.status] || a.i - b.i).map((x) => x.c)
}

/** Search in criterion id and text, its tests and its files; empty query keeps everything. */
export function matches(c: CriterionTrace, query: string): boolean {
  const q = query.trim().toLowerCase()
  if (!q) return true
  return [c.criterion_id, c.text, ...c.tests, ...c.files].some((s) => s.toLowerCase().includes(q))
}

export function visibleCriteria(criteria: CriterionTrace[], query: string, hidden: Set<TraceStatus>): CriterionTrace[] {
  return criteria.filter((c) => !hidden.has(c.status) && matches(c, query))
}

export interface FailingTest { test: string; outcome: Outcome | 'missing'; message: string | null }

/** Why a criterion is failing in this run: its tests that did not pass, with pytest's real message. */
export function whyFailing(c: CriterionTrace, run: TestRun | undefined): FailingTest[] {
  if (!run) return []
  const outcomes = outcomesOf(run)!
  return c.tests.flatMap((t): FailingTest[] => {
    const o = outcomes.get(t)
    if (o === 'passed' || o === 'skipped') return []
    if (o === undefined) return [{ test: t, outcome: 'missing', message: null }]
    const r = run.results.find((x) => bareName(x.name) === t && x.outcome === o)
    return [{ test: t, outcome: o, message: r?.message?.trim() || null }]
  })
}

/** The last result of one test in this run (for the test details), or null when it did not run. */
export function testResult(test: string, run: TestRun | undefined): { outcome: Outcome; message: string | null } | null {
  const o = outcomesOf(run)?.get(test)
  if (!run || !o) return null
  const r = run.results.find((x) => bareName(x.name) === test && x.outcome === o)
  return { outcome: o, message: r?.message?.trim() || null }
}

export interface MapData {
  files: string[]
  tests: string[]
  criteria: CriterionTrace[]
  /** "file|test": the file builds a story whose criterion this test checks. */
  fileTest: Set<string>
  /** "test|criterion" */
  testCriterion: Set<string>
}

/** Columns and lines of the map, from the visible criteria only. Order follows the criteria. */
export function mapData(criteria: CriterionTrace[]): MapData {
  const files: string[] = []
  const tests: string[] = []
  const fileTest = new Set<string>()
  const testCriterion = new Set<string>()
  const add = (list: string[], x: string) => { if (!list.includes(x)) list.push(x) }
  for (const c of criteria) {
    for (const t of c.tests) { add(tests, t); testCriterion.add(`${t}|${c.criterion_id}`) }
    for (const f of c.files) {
      add(files, f)
      for (const t of c.tests) fileTest.add(`${f}|${t}`)
    }
  }
  return { files, tests, criteria, fileTest, testCriterion }
}

/** What lights up when a criterion is picked: exactly its tests and its files (FS-06 acceptance). */
export function litBy(c: CriterionTrace | undefined): Set<string> {
  return c ? new Set([c.criterion_id, ...c.tests, ...c.files]) : new Set()
}

export interface FileRow { file: string; criteria: CriterionTrace[]; tests: string[]; status: TraceStatus }

/** File list view: every file with the criteria it builds, their tests and a combined status. */
export function fileRows(criteria: CriterionTrace[]): FileRow[] {
  const byFile = new Map<string, CriterionTrace[]>()
  for (const c of criteria) for (const f of c.files) byFile.set(f, [...(byFile.get(f) ?? []), c])
  return [...byFile.entries()].map(([file, cs]) => ({
    file,
    criteria: cs,
    tests: [...new Set(cs.flatMap((c) => c.tests))],
    status: combine(cs.map((c) => c.status)),
  }))
}

/** Criteria nobody builds (their story has no planned file): shown under the file list so nothing is lost. */
export const withoutFiles = (criteria: CriterionTrace[]) => criteria.filter((c) => c.files.length === 0)

export function countByStatus(criteria: CriterionTrace[]): Record<TraceStatus, number> {
  const n: Record<TraceStatus, number> = { passed: 0, failing: 0, untested: 0, not_run: 0 }
  for (const c of criteria) n[c.status] += 1
  return n
}

export type Pick = { kind: 'criterion' | 'test' | 'file'; id: string } | null

/**
 * What lights up for a picked item. A criterion lights its tests and files (FS-06 acceptance);
 * a test lights the criteria it checks and the files that build them; a file lights the criteria
 * it builds and their tests.
 */
export function litFor(pick: Pick, criteria: CriterionTrace[]): Set<string> {
  if (!pick) return new Set()
  if (pick.kind === 'criterion') return litBy(criteria.find((c) => c.criterion_id === pick.id))
  const hit = criteria.filter((c) => (pick.kind === 'test' ? c.tests : c.files).includes(pick.id))
  const lit = new Set<string>([pick.id])
  for (const c of hit) {
    lit.add(c.criterion_id)
    for (const x of pick.kind === 'test' ? c.files : c.tests) lit.add(x)
  }
  return lit
}
