// Benchmark lab. Owner: Nisa (FS-08). Design: /design/10-benchmark-lab.png
// Single agent vs the AgentForge team. Every number comes from a real result file:
//   GET /benchmark              which runs exist (newest first)
//   GET /benchmark/{id}/summary metric x system averages, the same as summary.csv, the report and slide 10
//   GET /benchmark/{id}/results setup and run log
// The benchmark is started from the command line, so its settings are recorded and it can be repeated;
// this page only shows it (no button that spends the shared model budget).
import { useCallback, useEffect, useMemo, useState } from 'react'
import { AlertTriangle, BarChart3, Terminal, User } from 'lucide-react'
import { PageQuestion } from '../components/common/PageQuestion'
import { api, type BenchmarkRequest, type BenchmarkResultFile, type BenchmarkRunInfo, type BenchmarkSummary } from '../services/api'
import { Tag } from '../components/common/Tag'
import { MetricCard } from '../components/benchmark/MetricCard'
import { ComparisonChart } from '../components/benchmark/ComparisonChart'
import { RunLog } from '../components/benchmark/RunLog'
import { METRICS, QUIET_MINUTES, chartData, formatValue, headline, logLines, minutesSince } from '../components/benchmark/benchModel'
import { agentLook } from '../components/observatory/agentLook'

const TEAM = ['analyst', 'architect', 'developer', 'qa', 'reviewer'].map(agentLook)

const POLL_MS = 10_000

export default function BenchmarkLab() {
  const [requests, setRequests] = useState<BenchmarkRequest[]>([])
  const [runs, setRuns] = useState<BenchmarkRunInfo[] | null>(null)
  const [runId, setRunId] = useState<string | null>(null) // null = the newest run
  const [file, setFile] = useState<BenchmarkResultFile | null>(null)
  const [summary, setSummary] = useState<BenchmarkSummary | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [now, setNow] = useState(() => Date.now())

  const run = runs?.find((r) => r.id === runId) ?? runs?.[0] ?? null

  const loadRuns = useCallback(() => {
    api.benchmarkRuns().then((r) => { setRuns(r); setError(null) })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : 'Could not load the benchmark runs.'))
  }, [])

  useEffect(() => {
    api.benchmarkRequests().then(setRequests).catch(() => setRequests([]))
    loadRuns()
  }, [loadRuns])

  // Result file and summary of the selected run. An offline file is shown as such, without numbers.
  useEffect(() => {
    setFile(null); setSummary(null)
    if (!run) return
    api.benchmarkResults(run.id).then(setFile).catch(() => setFile(null))
    if (run.live) api.benchmarkSummary(run.id).then(setSummary).catch(() => setSummary(null))
  }, [run?.id, run?.done, run?.status, run?.live]) // eslint-disable-line react-hooks/exhaustive-deps

  // While a run is going on, the command line rewrites its file after every project: follow it.
  useEffect(() => {
    if (run?.status !== 'running') return
    const t = window.setInterval(() => { loadRuns(); setNow(Date.now()) }, POLL_MS)
    return () => window.clearInterval(t)
  }, [run?.status, loadRuns])

  const table = summary?.table ?? null
  const chart = useMemo(() => chartData(table), [table])
  const badge = headline(run)
  const quiet = run?.status === 'running' ? minutesSince(run.updated_at, now) : null
  const s = file?.settings

  return (
    <section className="flex flex-col gap-5">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex max-w-[680px] flex-col gap-2">
          <PageQuestion icon={BarChart3}>Is a team of agents better than one agent?</PageQuestion>
          <h1 className="h1">Benchmark lab</h1>
          <p className="text-ink-muted">Same requests, same model, same budget, same test runner. One single agent against the AgentForge team. Numbers show up here only after a real run.</p>
        </div>
        <div className="flex flex-col items-end gap-2">
          <Tag tone={badge.tone} className="!px-3 !py-1.5 !text-[13px]">● {badge.text}</Tag>
          {runs && runs.length > 1 && (
            <label className="flex items-center gap-2">
              <span className="help font-semibold">Run</span>
              <select value={run?.id} onChange={(e) => setRunId(e.target.value === runs[0].id ? null : e.target.value)}
                className="h-[38px] rounded-btn border-[1.5px] border-line bg-white px-3 text-[13.5px] font-semibold outline-none focus:border-indigo">
                {runs.map((r) => <option key={r.id} value={r.id}>{r.id} · {r.status}{r.live ? '' : ' · offline'}</option>)}
              </select>
            </label>
          )}
        </div>
      </header>

      {error && <p className="card border-2 border-peach p-4 text-peach-text" role="alert">{error}</p>}
      {quiet !== null && quiet >= QUIET_MINUTES && (
        <p className="flex items-center gap-2 rounded-card border-2 border-lemon bg-lemon-tint p-3 text-[13.5px]" role="status">
          <AlertTriangle size={17} className="text-lemon-text" aria-hidden />
          This run says "running" but its file has not changed for {quiet} minutes. The command may have stopped; run the same command again to continue it.
        </p>
      )}
      {summary?.stale && (
        <p className="rounded-card border-2 border-lemon bg-lemon-tint p-3 text-[13.5px]" role="status">
          The results changed after the last summary. Run <code className="font-mono">python -m backend.benchmark.summary {run?.id}</code> again so the hidden tests and ratings cover every project.
        </p>
      )}

      <div className="grid grid-cols-2 gap-4">
        <section className="card flex items-center gap-4 bg-[#F1F2FA] p-5">
          <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-ink-soft text-white"><User size={26} aria-hidden /></span>
          <div><h2 className="text-[18px] font-extrabold">Single agent (baseline)</h2><p className="help text-[13px]">One model call writes the code and the tests, with the same fix rounds.</p></div>
        </section>
        <section className="card flex items-center gap-4 bg-gradient-to-r from-indigo-tint to-pink-tint p-5">
          <span className="flex shrink-0 -space-x-2" aria-hidden>
            {TEAM.map((a) => { const Icon = a.icon; return <span key={a.name} className={`flex h-10 w-10 items-center justify-center rounded-xl ring-2 ring-white ${a.tile}`}><Icon size={18} /></span> })}
          </span>
          <div><h2 className="text-[18px] font-extrabold">AgentForge team</h2><p className="help text-[13px]">Analyse, design, code, test, review. Five agents plus the orchestrator.</p></div>
        </section>
      </div>

      <div className="grid grid-cols-[340px_1fr] items-start gap-4">
        <div className="flex flex-col gap-4">
          <section className="card flex flex-col gap-2 p-5">
            <h3 className="text-[16px] font-extrabold">Setup</h3>
            {[
              ['Requests', String(file?.run.request_ids.length ?? requests.length)],
              ['Model (both)', s?.model ?? 'from backend .env'],
              ['Mode', s?.mode ?? run?.mode ?? 'set when the run starts'],
              ['Budget per request', formatValue(s?.token_budget, 'tokens') ? `${formatValue(s?.token_budget, 'tokens')} tokens` : 'from backend .env'],
              ['Runs per request', s?.runs_per_request ? String(s.runs_per_request) : 'set when the run starts'],
            ].map(([k, v]) => (
              <p key={k} className="flex justify-between gap-3 text-[13.5px]"><span className="text-ink-muted">{k}</span><b className="truncate text-right">{v}</b></p>
            ))}
          </section>

          <section className="card flex flex-col gap-3 p-5">
            <h3 className="flex items-center gap-2 text-[16px] font-extrabold"><Terminal size={17} aria-hidden />How this benchmark is run</h3>
            <p className="text-[13px] text-ink-muted">The official run is started from the command line, so its settings are recorded and it can be repeated. Both commands run from the repo root with live mode in <code className="font-mono">backend/.env</code>.</p>
            <code className="block whitespace-pre-wrap break-all rounded-lg bg-ink px-3 py-2 font-mono text-[12px] text-white">python -m evaluation.evaluation_runner</code>
            <code className="block whitespace-pre-wrap break-all rounded-lg bg-ink px-3 py-2 font-mono text-[12px] text-white">python -m backend.benchmark.summary {run?.id ?? 'bench_quick'}</code>
            <p className="help">The first command runs every request on both systems. The second adds the hidden reference tests and the human ratings.</p>
          </section>

          <section className="card flex flex-col gap-3 p-5">
            <h3 className="text-[16px] font-extrabold">Request set</h3>
            {requests.length === 0 ? <p className="help">Could not load the request set.</p> : (
              <ol className="flex flex-col gap-2.5">
                {requests.map((r) => (
                  <li key={r.id} className="flex gap-2.5 text-[13.5px] leading-snug">
                    <span className="h-fit shrink-0 rounded-md bg-indigo-tint px-1.5 py-0.5 font-mono text-[11.5px] font-bold text-indigo-text">{r.id}</span>{r.request}
                  </li>
                ))}
              </ol>
            )}
          </section>

          <p className="rounded-card bg-mint-tint p-4 text-[13.5px] leading-relaxed"><b>Fair rating:</b> both systems are also judged by hidden reference tests they never saw, and two team members score the code on a 1–5 rubric without knowing which system wrote it.</p>
        </div>

        <div className="flex flex-col gap-4">
          <div className="grid grid-cols-2 gap-4">
            {METRICS.map((m) => <MetricCard key={m.key} def={m} table={table} run={run} source={summary?.source ?? null} />)}
          </div>
          {summary?.source === 'results' && (
            <p className="help">Reference tests and code quality appear after the summary command. Averages leave out cancelled runs and model API errors, the same as summary.csv.</p>
          )}
          <div className="grid grid-cols-[1.4fr_1fr] items-start gap-4">
            <ComparisonChart data={chart} />
            <RunLog lines={logLines(file)} note={run ? `${run.id}${run.live ? '' : ' · offline file, not a measurement'}` : undefined} />
          </div>
        </div>
      </div>
    </section>
  )
}
