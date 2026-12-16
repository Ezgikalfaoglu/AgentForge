import { describe, expect, it } from 'vitest'
import type { BenchmarkResultFile, BenchmarkRunInfo, SummaryCell } from '../../services/api'
import { wrapLabel } from './ComparisonChart'
import { METRICS, cardValues, chartData, emptyReason, formatValue, headline, logLines, minutesSince } from './benchModel'

// Made-up values, only to test the formatting and wiring. The app never shows numbers that are not in a result file.
const cell = (metric: string, system: SummaryCell['system'], mean: number | null, n = 3, missing = 0): SummaryCell =>
  ({ metric, system, n: mean === null ? 0 : n, missing, mean, min: mean, max: mean })

const table: SummaryCell[] = [
  cell('final_pass_rate', 'multi_agent', 0.95), cell('final_pass_rate', 'single_agent', 0.8),
  cell('first_run_pass_rate', 'multi_agent', 0.7), cell('first_run_pass_rate', 'single_agent', null, 0, 3),
  cell('reference_pass_rate', 'multi_agent', null), cell('reference_pass_rate', 'single_agent', null),
  cell('tokens_used', 'multi_agent', 23400), cell('execution_seconds', 'single_agent', 75),
]

const run = (over: Partial<BenchmarkRunInfo> = {}): BenchmarkRunInfo => ({
  id: 'bench_quick', status: 'completed', mode: 'quick', live: true, planned: 60, done: 60,
  counts: { multi_agent: { rows: 30, counted: 29, completed: 27, failed: 2, not_counted: 1 } },
  created_at: '2026-12-12T10:00:00Z', finished_at: null, stopped_because: null, updated_at: '2026-12-12T11:00:00Z', ...over,
})

const def = (key: string) => METRICS.find((m) => m.key === key)!

describe('FS-08 metric cards', () => {
  it('has the eight cards of the design, in its order', () => {
    expect(METRICS.map((m) => m.title)).toEqual(['Final pass rate', 'Reference tests passed', 'Criteria covered', 'First-run pass rate',
      'Code quality rating', 'Tokens used', 'Time to delivery', 'Failed runs'])
  })

  it('formats every unit and keeps "not measured" empty, never 0', () => {
    expect(formatValue(0.953, 'rate')).toBe('95%')
    expect(formatValue(0, 'rate')).toBe('0%') // a real zero stays a zero
    expect(formatValue(3.25, 'score')).toBe('3.3 / 5')
    expect(formatValue(23400, 'tokens')).toBe('23.4k')
    expect(formatValue(42, 'seconds')).toBe('42 s')
    expect(formatValue(75, 'seconds')).toBe('1 min 15 s')
    expect(formatValue(120, 'seconds')).toBe('2 min')
    expect(formatValue(null, 'rate')).toBeNull()
    expect(formatValue(undefined, 'rate')).toBeNull()
  })

  it('takes each system from the summary table', () => {
    const [single, team] = cardValues(def('final_pass_rate'), table, run())
    expect([single.system, single.text, team.system, team.text]).toEqual(['single_agent', '80%', 'multi_agent', '95%'])
    const firstRun = cardValues(def('first_run_pass_rate'), table, run())
    expect(firstRun[0]).toMatchObject({ text: null, n: 0, missing: 3 })
  })

  it('failed runs come from the run counts', () => {
    const [single, team] = cardValues(def('failed_runs'), table, run())
    expect(team.text).toBe('2 of 29')
    expect(single.text).toBeNull() // no counted single-agent project yet
  })

  it('says why a card is empty', () => {
    expect(emptyReason(def('final_pass_rate'), false, null)).toBe('not run')
    expect(emptyReason(def('reference_pass_rate'), true, 'results')).toBe('waiting for summary')
    expect(emptyReason(def('reference_pass_rate'), true, 'summary')).toBe('not measured')
    expect(emptyReason(def('final_pass_rate'), true, 'results')).toBe('not measured')
  })

  it('without any run, every card is empty', () => {
    for (const m of METRICS) expect(cardValues(m, null, null).every((v) => v.text === null)).toBe(true)
  })
})

describe('FS-08 comparison chart', () => {
  it('draws only rate metrics that have a real value, in percent', () => {
    expect(chartData(table)).toEqual([
      { metric: 'Final pass rate', single: 80, team: 95 },
      { metric: 'First-run pass rate', single: null, team: 70 },
    ])
  })

  it('breaks long metric names into short lines for the x axis', () => {
    expect(wrapLabel('Reference tests passed')).toEqual(['Reference', 'tests passed'])
    expect(wrapLabel('Final pass rate')).toEqual(['Final pass', 'rate'])
    expect(wrapLabel('Criteria covered')).toEqual(['Criteria', 'covered'])
    expect(wrapLabel('')).toEqual([''])
  })

  it('draws nothing without results', () => {
    expect(chartData(null)).toEqual([])
    expect(chartData([cell('final_pass_rate', 'multi_agent', null)])).toEqual([])
  })
})

describe('FS-08 status and run log', () => {
  it('shows the state of the run in the title badge', () => {
    expect(headline(null).text).toBe('Not yet measured')
    expect(headline(run({ status: 'running', done: 24 })).text).toBe('Running · 24 of 60 projects')
    expect(headline(run()).tone).toBe('mint')
    expect(headline(run({ live: false })).text).toContain('not a measurement')
  })

  it('counts minutes since the last update', () => {
    expect(minutesSince('2026-12-12T11:00:00Z', Date.parse('2026-12-12T11:20:00Z'))).toBe(20)
    expect(minutesSince(null, 0)).toBeNull()
  })

  it('lists the newest projects first', () => {
    const file = {
      run: { id: 'b', request_ids: ['R1'], mode: 'quick', status: 'running', created_at: '' }, settings: { live: true }, planned: 4,
      stopped_because: null, finished_at: null,
      results: [
        { request_id: 'R1', system: 'multi_agent', run: 1, status: 'completed', counted: true, metrics: {}, tokens: 900, seconds: 40 },
        { request_id: 'R1', system: 'single_agent', run: 1, status: 'provider_error', counted: false, metrics: {} },
      ],
    } as BenchmarkResultFile
    const lines = logLines(file)
    expect(lines.map((l) => [l.request, l.system, l.status])).toEqual([['R1', 'Single', 'provider_error'], ['R1', 'Team', 'completed']])
    expect(lines[1].tokens).toBe(900)
    expect(logLines(null)).toEqual([])
  })
})
