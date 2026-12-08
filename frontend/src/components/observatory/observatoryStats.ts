// Pure functions for the Agent observatory. Owner: Nisa (FS-07).
// Every number comes from the executions list of GET /projects/{id}; nothing is typed by hand.
import type { AgentExecution } from '../../types/project'

const ms = (iso: string) => new Date(iso).getTime()

// A call that is still running has no finished_at yet, so it ends "now".
const endOf = (x: AgentExecution, now: number) => (x.finished_at ? ms(x.finished_at) : now)

export function callSeconds(x: AgentExecution, now = Date.now()): number {
  return (endOf(x, now) - ms(x.started_at)) / 1000
}

export interface CallStats { calls: number; retried: number; failed: number; seconds: number }

export function callStats(xs: AgentExecution[], now = Date.now()): CallStats {
  if (xs.length === 0) return { calls: 0, retried: 0, failed: 0, seconds: 0 }
  const start = Math.min(...xs.map((x) => ms(x.started_at)))
  const end = Math.max(...xs.map((x) => endOf(x, now)))
  return {
    calls: xs.length,
    retried: xs.filter((x) => x.attempts > 1).length,
    failed: xs.filter((x) => x.status === 'failed').length,
    seconds: (end - start) / 1000,
  }
}

// One lane per agent (in the order they first worked), one bar per call.
// left and width are percentages of the whole run, so the bars line up across lanes.
export interface TimelineBar { call: AgentExecution; left: number; width: number }
export interface TimelineLane { agent: string; bars: TimelineBar[] }

export function timeline(xs: AgentExecution[], now = Date.now()): { seconds: number; lanes: TimelineLane[] } {
  if (xs.length === 0) return { seconds: 0, lanes: [] }
  const start = Math.min(...xs.map((x) => ms(x.started_at)))
  const total = Math.max(Math.max(...xs.map((x) => endOf(x, now))) - start, 1)
  const lanes: TimelineLane[] = []
  for (const call of xs) {
    let lane = lanes.find((l) => l.agent === call.agent)
    if (!lane) lanes.push((lane = { agent: call.agent, bars: [] }))
    // A very short call still gets 1% so it stays clickable; left is pulled back so the bar never passes 100%.
    const width = Math.max(((endOf(call, now) - ms(call.started_at)) / total) * 100, 1)
    const left = Math.min(((ms(call.started_at) - start) / total) * 100, 100 - width)
    lane.bars.push({ call, left, width })
  }
  return { seconds: total / 1000, lanes }
}

// 15400 → "15.4k", 980 → "980"
export function formatTokens(n: number): string {
  return n >= 1000 ? `${(n / 1000).toFixed(1).replace(/\.0$/, '')}k` : String(n)
}

// 0.1 → "0.1 s", 26 → "26.0 s", 75 → "1:15"
export function formatClock(seconds: number): string {
  if (seconds < 60) return formatSeconds(seconds)
  const s = Math.round(seconds)
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

// 3.24 → "3.2 s"
export function formatSeconds(seconds: number): string {
  return `${seconds.toFixed(1)} s`
}
