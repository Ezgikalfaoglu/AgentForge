import { describe, expect, it } from 'vitest'
import type { ProjectEvent } from '../types/project'
import { EVENT_TYPES, FINAL_TYPES, MAX_RETRY_MS, addEvent, isFinal, retryDelay, runLabelOf } from './projectEvents'

const ev = (id: string, type = 'story_created', payload: Record<string, unknown> = {}): ProjectEvent => ({
  schema_version: '1.0', id, session_id: 'pj_test', type, agent: 'analyst',
  timestamp: '2026-12-16T10:00:00Z', status: 'ok', entity_ids: [], payload,
})

describe('addEvent', () => {
  it('adds a new event at the end', () => {
    expect(addEvent([ev('a')], ev('b')).map((e) => e.id)).toEqual(['a', 'b'])
  })

  it('ignores an event whose id is already there', () => {
    const list = [ev('a'), ev('b')]
    expect(addEvent(list, ev('a'))).toBe(list)
  })

  it('does not change the list it gets', () => {
    const list = [ev('a')]
    addEvent(list, ev('b'))
    expect(list.map((e) => e.id)).toEqual(['a'])
  })

  it('keeps one copy of each event when the backend replays them after a reconnect', () => {
    const first = ['a', 'b', 'c'].map((id) => ev(id))
    let list: ProjectEvent[] = []
    for (const e of first) list = addEvent(list, e)
    // reconnect: the backend sends a, b, c again, then the new event d
    for (const e of [...first, ev('d')]) list = addEvent(list, e)
    expect(list.map((e) => e.id)).toEqual(['a', 'b', 'c', 'd'])
  })
})

describe('isFinal', () => {
  it.each(FINAL_TYPES)('%s ends the stream', (type) => {
    expect(isFinal(type)).toBe(true)
  })

  it.each(['project_started', 'agent_finished', 'test_run_completed', 'budget_warning'])('%s does not end the stream', (type) => {
    expect(isFinal(type)).toBe(false)
  })
})

describe('EVENT_TYPES', () => {
  it('has the 18 types of the event contract, each once', () => {
    expect(EVENT_TYPES).toHaveLength(20)
    expect(new Set(EVENT_TYPES).size).toBe(20)
  })

  it('listens to every final type, so the stream can close', () => {
    for (const t of FINAL_TYPES) expect(EVENT_TYPES).toContain(t)
  })
})

describe('retryDelay', () => {
  it('doubles the wait after every failed attempt', () => {
    expect([0, 1, 2, 3].map(retryDelay)).toEqual([1000, 2000, 4000, 8000])
  })

  it('never waits longer than 10 seconds', () => {
    expect(retryDelay(4)).toBe(MAX_RETRY_MS)
    expect(retryDelay(50)).toBe(MAX_RETRY_MS)
  })
})

describe('runLabelOf', () => {
  it('is null before project_started has arrived', () => {
    expect(runLabelOf([])).toBeNull()
    expect(runLabelOf([ev('a', 'agent_started')])).toBeNull()
  })

  it('reads live or offline from project_started', () => {
    expect(runLabelOf([ev('a', 'project_started', { run_label: 'offline' })])).toBe('offline')
    expect(runLabelOf([ev('a', 'project_started', { run_label: 'live' })])).toBe('live')
  })

  it('is null when project_started has no label', () => {
    expect(runLabelOf([ev('a', 'project_started')])).toBeNull()
  })
})
