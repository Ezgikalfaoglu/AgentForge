import { describe, expect, it } from 'vitest'
import type { GraphNode, ProjectGraph } from '../../types/project'
import { explainNode, projectGlance } from './explainNode'

const node = (id: string, kind: GraphNode['kind'], extra: Partial<GraphNode> = {}): GraphNode => ({ id, kind, label: id, data: {}, ...extra })

// Same shape as the live book-library run: 3 stories, 7 criteria, R1 failed one test, R2 passed all.
const finished: ProjectGraph = {
  nodes: [
    node('REQ', 'request'),
    node('US-1', 'story', { data: { criteria: [{}, {}, {}] } }),
    node('US-2', 'story', { data: { criteria: [{}, {}] } }),
    node('US-3', 'story', { data: { criteria: [{}, {}] } }),
    node('app.py', 'file'), node('models.py', 'file'),
    node('t1', 'test'), node('t2', 'test'),
    node('R1', 'run', { label: 'Run R1 · 5/6 passed', status: 'failing', data: { round: 0 } }),
    node('R2', 'run', { label: 'Run R2 · 6/6 passed', status: 'passed', data: { round: 1 } }),
    node('REVIEW', 'review', { label: 'Review: approve', status: 'approve' }),
  ],
  edges: [],
}

describe('FS-03 project at a glance', () => {
  it('counts stories, criteria, files and tests from the graph', () => {
    const g = projectGlance(finished)
    expect([g.stories, g.criteria, g.files, g.tests]).toEqual([3, 7, 2, 2])
  })

  it('reads every test run in order, with its real numbers', () => {
    expect(projectGlance(finished).runs).toEqual([
      { id: 'R1', passed: 5, total: 6, ok: false, round: 0 },
      { id: 'R2', passed: 6, total: 6, ok: true, round: 1 },
    ])
  })

  it('gives the reviewer verdict, or null before the review', () => {
    expect(projectGlance(finished).review).toBe('approve')
    expect(projectGlance({ nodes: finished.nodes.filter((n) => n.kind !== 'review'), edges: [] }).review).toBeNull()
  })

  it('works on a project that has only just started', () => {
    expect(projectGlance({ nodes: [node('REQ', 'request')], edges: [] })).toEqual({ stories: 0, criteria: 0, files: 0, tests: 0, runs: [], review: null })
  })

  it('does not invent numbers when a run label has none', () => {
    const g = projectGlance({ nodes: [node('R1', 'run', { label: 'Run R1', status: 'failing' })], edges: [] })
    expect(g.runs[0].passed).toBeNull()
  })
})

describe('FS-03 node explanation', () => {
  it('explains a failing run', () => {
    const r = finished.nodes.find((n) => n.id === 'R1')!
    expect(explainNode(r).rows).toContainEqual({ k: 'When', v: 'First run' })
  })
})
