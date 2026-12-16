// Benchmark lab logic: metric cards, comparison chart and run log. Owner: Nisa (FS-08).
// Pure functions, no React. Every number comes from GET /benchmark/{id}/summary, which averages with
// Eda's own summarize() (backend/benchmark/summary.py): the mean of the runs of each request first, then the
// mean over the requests, so the screen, summary.csv, the report and slide 10 show the same values. A missing value is shown as "not measured", never as 0.
import type { BenchmarkResultFile, BenchmarkRow, BenchmarkRunInfo, BenchSystem, SummaryCell } from '../../services/api'

export type Unit = 'rate' | 'score' | 'tokens' | 'seconds' | 'count'

export interface MetricDef {
  key: string
  title: string
  help: string
  unit: Unit
  dot: string
  /** Needs `python -m backend.benchmark.summary <id>` (hidden tests, human ratings). */
  needsSummary?: boolean
}

/** The eight cards of the design (10-benchmark-lab), in its order. Keys are the metric names of RK-09 / RK-10. */
export const METRICS: MetricDef[] = [
  { key: 'final_pass_rate', title: 'Final pass rate', help: 'Share of its own tests that pass in the last run', unit: 'rate', dot: 'bg-mint' },
  { key: 'reference_pass_rate', title: 'Reference tests passed', help: 'Hidden tests written by us, never seen by either system', unit: 'rate', dot: 'bg-mint', needsSummary: true },
  { key: 'criteria_coverage', title: 'Criteria covered', help: 'Acceptance criteria with at least one test', unit: 'rate', dot: 'bg-indigo' },
  { key: 'first_run_pass_rate', title: 'First-run pass rate', help: 'Pass rate before any fix round', unit: 'rate', dot: 'bg-peach' },
  { key: 'code_quality_rating', title: 'Code quality rating', help: 'Blind 1–5 rubric, average of two raters', unit: 'score', dot: 'bg-indigo', needsSummary: true },
  { key: 'tokens_used', title: 'Tokens used', help: 'All model calls for one request', unit: 'tokens', dot: 'bg-lemon' },
  { key: 'execution_seconds', title: 'Time to delivery', help: 'From start to reviewed code', unit: 'seconds', dot: 'bg-lemon' },
  { key: 'failed_runs', title: 'Failed runs', help: 'Runs that stopped before delivery', unit: 'count', dot: 'bg-ink-soft' },
]

export const SYSTEMS: { key: BenchSystem; short: string; name: string }[] = [
  { key: 'single_agent', short: 'Single', name: 'Single agent' },
  { key: 'multi_agent', short: 'Team', name: 'AgentForge team' },
]

export function formatValue(value: number | null | undefined, unit: Unit): string | null {
  if (value === null || value === undefined || Number.isNaN(value)) return null
  switch (unit) {
    case 'rate': return `${Math.round(value * 100)}%`
    case 'score': return `${value.toFixed(1)} / 5`
    case 'tokens': return value >= 1000 ? `${(value / 1000).toFixed(1)}k` : `${Math.round(value)}`
    case 'seconds': {
      if (value < 60) return `${Math.round(value)} s`
      const s = Math.round(value % 60)
      return s === 0 ? `${Math.floor(value / 60)} min` : `${Math.floor(value / 60)} min ${s} s`
    }
    case 'count': return `${Math.round(value)}`
  }
}

export interface CardValue { system: BenchSystem; text: string | null; n: number; projects: number; missing: number }

/** One card: a value per system. Failed runs come from the run counts, every other metric from the summary table. */
export function cardValues(def: MetricDef, table: SummaryCell[] | null, run: BenchmarkRunInfo | null): CardValue[] {
  return SYSTEMS.map(({ key }) => {
    if (def.key === 'failed_runs') {
      const c = run?.counts?.[key]
      return { system: key, text: c && c.counted > 0 ? `${c.failed} of ${c.counted}` : null, n: c?.counted ?? 0, projects: c?.counted ?? 0, missing: 0 }
    }
    const cell = table?.find((r) => r.metric === def.key && r.system === key)
    return { system: key, text: formatValue(cell?.mean, def.unit), n: cell?.n ?? 0, projects: cell?.projects ?? cell?.n ?? 0, missing: cell?.missing ?? 0 }
  })
}

/** Why a value is empty, in words for the card. */
export function emptyReason(def: MetricDef, hasRun: boolean, source: 'summary' | 'results' | null): string {
  if (!hasRun) return 'not run'
  if (def.needsSummary && source !== 'summary') return 'waiting for summary'
  return 'not measured'
}

export interface ChartPoint { metric: string; single: number | null; team: number | null }

/** Bar chart: only the rate metrics (same 0–100 % scale), only those with at least one real value. */
export function chartData(table: SummaryCell[] | null): ChartPoint[] {
  if (!table) return []
  const pct = (metric: string, system: BenchSystem) => {
    const v = table.find((r) => r.metric === metric && r.system === system)?.mean
    return v === null || v === undefined ? null : Math.round(v * 1000) / 10
  }
  return METRICS.filter((m) => m.unit === 'rate')
    .map((m) => ({ metric: m.title, single: pct(m.key, 'single_agent'), team: pct(m.key, 'multi_agent') }))
    .filter((p) => p.single !== null || p.team !== null)
}

export type Headline = { tone: 'gray' | 'lemon' | 'mint' | 'peach'; text: string }

/** The badge next to the title. */
export function headline(run: BenchmarkRunInfo | null): Headline {
  if (!run) return { tone: 'lemon', text: 'Not yet measured' }
  if (!run.live) return { tone: 'peach', text: 'Offline file · not a measurement' }
  const progress = run.planned ? ` · ${run.done} of ${run.planned} projects` : ''
  switch (run.status) {
    case 'running': return { tone: 'lemon', text: `Running${progress}` }
    case 'completed': return { tone: 'mint', text: `Measured${progress}` }
    case 'cancelled': return { tone: 'gray', text: `Stopped${progress}` }
    case 'failed': return { tone: 'peach', text: `Stopped with an error${progress}` }
    default: return { tone: 'gray', text: run.status }
  }
}

/** A running file that has not changed for this long probably belongs to a stopped command. */
export const QUIET_MINUTES = 15

export function minutesSince(iso: string | null | undefined, now: number): number | null {
  if (!iso) return null
  const t = Date.parse(iso)
  return Number.isNaN(t) ? null : Math.max(0, Math.round((now - t) / 60000))
}

export interface LogLine { key: string; request: string; system: string; run: number; status: BenchmarkRow['status']; counted: boolean; tokens: number | null; seconds: number | null }

/** Run log: the newest projects first (the runner appends rows in the order it finishes them). */
export function logLines(file: BenchmarkResultFile | null, limit = 8): LogLine[] {
  if (!file) return []
  return [...file.results].reverse().slice(0, limit).map((r) => ({
    key: `${r.request_id}-${r.system}-${r.run}`,
    request: r.request_id,
    system: SYSTEMS.find((s) => s.key === r.system)?.short ?? r.system,
    run: r.run,
    status: r.status,
    counted: r.counted,
    tokens: r.tokens ?? null,
    seconds: r.seconds ?? null,
  }))
}
