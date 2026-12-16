import { describe, expect, it } from 'vitest'
import type { GraphEdge, GraphNode, ProjectGraph } from '../../types/project'
import { GAP_X, GAP_Y, MAX_PER_LINE, NODE_H, NODE_W, READABLE_ZOOM, REQUEST_W, layoutCanopy, layoutFlow, perLineFor, sideHandles } from './canopyLayout'

const node = (id: string, kind: GraphNode['kind']): GraphNode => ({ id, kind, label: id, data: {} })
const edge = (source: string, target: string, kind: string): GraphEdge => ({ id: `${source}->${target}`, source, target, kind })

// Same shape as the offline demo graph from the backend (to-do API, 5 stories, 3 files, 6 tests, 2 runs).
const demo: ProjectGraph = {
  nodes: [
    node('REQ', 'request'),
    ...['US-1', 'US-2', 'US-3', 'US-4', 'US-5'].map((id) => node(id, 'story')),
    node('models.py', 'file'), node('storage.py', 'file'), node('todo_api.py', 'file'),
    node('t_add', 'test'), node('t_list_empty', 'test'), node('t_list', 'test'),
    node('t_delete', 'test'), node('t_404', 'test'), node('t_empty_title', 'test'),
    node('R1', 'run'), node('R2', 'run'), node('REVIEW', 'review'),
  ],
  edges: [
    ...['US-1', 'US-2', 'US-3', 'US-4', 'US-5'].map((s) => edge('REQ', s, 'generates')),
    edge('US-1', 'models.py', 'implements'), edge('US-5', 'models.py', 'implements'),
    edge('US-1', 'storage.py', 'implements'), edge('US-2', 'storage.py', 'implements'), edge('US-3', 'storage.py', 'implements'),
    ...['US-1', 'US-2', 'US-3', 'US-4', 'US-5'].map((s) => edge(s, 'todo_api.py', 'implements')),
    edge('US-1', 't_add', 'verifies'), edge('US-2', 't_list_empty', 'verifies'), edge('US-2', 't_list', 'verifies'),
    edge('US-3', 't_delete', 'verifies'), edge('US-4', 't_404', 'verifies'), edge('US-5', 't_empty_title', 'verifies'),
    ...['t_add', 't_list_empty', 't_list', 't_delete', 't_404', 't_empty_title'].map((t) => edge(t, 'R2', 'runs')),
    edge('R1', 'R2', 'fixes'), edge('R2', 'REVIEW', 'reviews'),
  ],
}

const rowY = (pos: Map<string, { y: number }>, id: string) => pos.get(id)!.y

describe('FS-04 Build Canopy layout', () => {
  it('gives every node a position and keeps the rows in order', () => {
    const pos = layoutCanopy(demo)
    expect(pos.size).toBe(demo.nodes.length)
    const order = ['REQ', 'US-1', 'models.py', 't_add', 'R1', 'REVIEW'].map((id) => rowY(pos, id))
    expect(order).toEqual([...order].sort((a, b) => a - b))
    expect(new Set(order).size).toBe(order.length)
  })

  it('puts all nodes of one kind on the same row', () => {
    const pos = layoutCanopy(demo)
    expect(new Set(['US-1', 'US-2', 'US-3', 'US-4', 'US-5'].map((id) => rowY(pos, id))).size).toBe(1)
    expect(rowY(pos, 'R1')).toBe(rowY(pos, 'R2'))
  })

  it('keeps stories and runs in the backend order, left to right', () => {
    const pos = layoutCanopy(demo)
    const xs = ['US-1', 'US-2', 'US-3', 'US-4', 'US-5'].map((id) => pos.get(id)!.x)
    expect(xs).toEqual([...xs].sort((a, b) => a - b))
    expect(pos.get('R1')!.x).toBeLessThan(pos.get('R2')!.x)
  })

  it('places a node under its parents (fewer crossing lines)', () => {
    const graph: ProjectGraph = {
      nodes: [node('US-1', 'story'), node('US-2', 'story'), node('b.py', 'file'), node('a.py', 'file')],
      edges: [edge('US-1', 'a.py', 'implements'), edge('US-2', 'b.py', 'implements')],
    }
    const pos = layoutCanopy(graph)
    // b.py comes first from the backend, but its story is on the right, so it moves right.
    expect(pos.get('a.py')!.x).toBeLessThan(pos.get('b.py')!.x)
  })

  it('centres every line on x = 0 and does not overlap nodes', () => {
    const pos = layoutCanopy(demo)
    const lines = new Map<number, number[]>()
    for (const n of demo.nodes) {
      if (n.kind === 'request') continue
      const p = pos.get(n.id)!
      lines.set(p.y, [...(lines.get(p.y) ?? []), p.x])
    }
    for (const xs of lines.values()) {
      xs.sort((a, b) => a - b)
      expect(xs[0] + xs[xs.length - 1] + NODE_W).toBeCloseTo(0)
      xs.slice(1).forEach((x, i) => expect(x - xs[i]).toBe(NODE_W + GAP_X))
    }
  })

  it('wraps a long row into more lines (Deep mode with many tests)', () => {
    const many = Array.from({ length: MAX_PER_LINE + 3 }, (_, i) => node(`t${i}`, 'test'))
    const pos = layoutCanopy({ nodes: [node('REQ', 'request'), ...many], edges: [] })
    const ys = new Set(many.map((n) => rowY(pos, n.id)))
    expect(ys.size).toBe(2)
    expect(rowY(pos, `t${MAX_PER_LINE}`) - rowY(pos, 't0')).toBeGreaterThanOrEqual(NODE_H)
  })

  it('puts more nodes on a line in a wider panel', () => {
    const tests = Array.from({ length: 8 }, (_, i) => node(`t${i}`, 'test'))
    const lines = (perLine: number) => new Set(tests.map((n) => rowY(layoutCanopy({ nodes: tests, edges: [] }, perLine), n.id))).size
    expect(lines(3)).toBe(3)
    expect(lines(8)).toBe(1)
  })

  it('chooses nodes per line from the panel width, between 3 and 8', () => {
    expect(perLineFor(200)).toBe(3)
    expect(perLineFor(5000)).toBe(8)
    expect(perLineFor(0)).toBe(MAX_PER_LINE) // not measured yet
    // the chosen line really fits the panel at the readable zoom
    for (const w of [480, 640, 800, 960]) {
      const n = perLineFor(w)
      expect((n * NODE_W + (n - 1) * GAP_X) * READABLE_ZOOM).toBeLessThanOrEqual(w)
    }
  })

  it('skips agent nodes and does not change the input', () => {
    const graph: ProjectGraph = { nodes: [node('REQ', 'request'), node('analyst', 'agent')], edges: [] }
    const copy = structuredClone(graph)
    const pos = layoutCanopy(graph)
    expect(pos.has('analyst')).toBe(false)
    expect(graph).toEqual(copy)
  })

  it('handles an empty graph', () => {
    expect(layoutCanopy({ nodes: [], edges: [] }).size).toBe(0)
  })

  it('lays out 60 nodes quickly', () => {
    const nodes = [node('REQ', 'request'), ...Array.from({ length: 59 }, (_, i) => node(`n${i}`, i % 2 ? 'test' : 'file'))]
    const t = performance.now()
    expect(layoutCanopy({ nodes, edges: [] }).size).toBe(60)
    expect(performance.now() - t).toBeLessThan(100)
  })
})


describe('FS-04 agent flow layout', () => {
  const flow: ProjectGraph = {
    nodes: [node('REQ', 'request'), ...Array.from({ length: 8 }, (_, i) => ({ ...node(`X${i + 1}`, 'agent'), data: { layer: i + 1 } }))],
    edges: [],
  }

  it('puts the request alone on top and the calls below it', () => {
    const pos = layoutFlow(flow, 4)
    expect(pos.get('REQ')!.y).toBeLessThan(pos.get('X1')!.y)
    expect(pos.get('REQ')!.x + REQUEST_W / 2).toBeCloseTo(0)
  })

  it('runs as a snake: left to right, then right to left', () => {
    const pos = layoutFlow(flow, 4)
    const xs = (ids: string[]) => ids.map((id) => pos.get(id)!.x)
    const first = xs(['X1', 'X2', 'X3', 'X4'])
    const second = xs(['X5', 'X6', 'X7', 'X8'])
    expect(first).toEqual([...first].sort((a, b) => a - b))
    expect(second).toEqual([...second].sort((a, b) => b - a))
    expect(pos.get('X5')!.x).toBe(pos.get('X4')!.x) // the line turns right below the last call
    expect(pos.get('X5')!.y - pos.get('X4')!.y).toBe(NODE_H + GAP_Y)
  })

  it('keeps the order the calls ran in, not the order of the list', () => {
    const shuffled = { nodes: [flow.nodes[0], flow.nodes[3], flow.nodes[1], flow.nodes[2]], edges: [] }
    const pos = layoutFlow(shuffled, 4)
    expect(pos.get('X1')!.x).toBeLessThan(pos.get('X2')!.x)
    expect(pos.get('X2')!.x).toBeLessThan(pos.get('X3')!.x)
  })

  it('never puts two boxes on the same place', () => {
    const pos = layoutFlow(flow, 3)
    const keys = [...pos.values()].map((p) => `${p.x},${p.y}`)
    expect(new Set(keys).size).toBe(keys.length)
  })

  it('draws a line sideways on one line and from bottom to top between lines', () => {
    expect(sideHandles({ x: 0, y: 0 }, { x: 200, y: 0 })).toEqual({ sourceHandle: 'r-out', targetHandle: 'l-in' })
    expect(sideHandles({ x: 200, y: 0 }, { x: 0, y: 0 })).toEqual({ sourceHandle: 'l-out', targetHandle: 'r-in' })
    expect(sideHandles({ x: 0, y: 0 }, { x: 0, y: 100 })).toBeUndefined()
    expect(sideHandles(undefined, { x: 0, y: 0 })).toBeUndefined()
  })
})
