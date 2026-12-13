import { describe, expect, it } from 'vitest'
import type { GraphEdge, GraphNode, ProjectGraph } from '../../types/project'
import { bridgeEdges, chainOf, neighbours } from './chain'

const node = (id: string, kind: GraphNode['kind']): GraphNode => ({ id, kind, label: id, data: {} })
const edge = (source: string, target: string, kind: string): GraphEdge => ({ id: `${source}->${target}`, source, target, kind })

// A small project: two stories, two files, two tests, a failing first run fixed by a second run, then review.
const graph: ProjectGraph = {
  nodes: [
    node('REQ', 'request'), node('US-1', 'story'), node('US-2', 'story'),
    node('api.py', 'file'), node('store.py', 'file'),
    node('t_add', 'test'), node('t_404', 'test'),
    node('R1', 'run'), node('R2', 'run'), node('REVIEW', 'review'),
  ],
  edges: [
    edge('REQ', 'US-1', 'generates'), edge('REQ', 'US-2', 'generates'),
    edge('US-1', 'api.py', 'implements'), edge('US-2', 'api.py', 'implements'), edge('US-1', 'store.py', 'implements'),
    edge('US-1', 't_add', 'verifies'), edge('US-2', 't_404', 'verifies'),
    edge('t_add', 'R2', 'runs'), edge('t_404', 'R2', 'runs'),
    edge('R1', 'R2', 'fixes'), edge('R2', 'REVIEW', 'reviews'),
  ],
}

const sorted = (s: Set<string>) => [...s].sort()

describe('FS-04 chain highlighting', () => {
  it('a story shows where it came from and everything built and tested for it', () => {
    const c = chainOf(graph, 'US-2')
    expect(sorted(c.nodes)).toEqual(sorted(new Set(['REQ', 'US-2', 'api.py', 't_404', 'R1', 'R2', 'REVIEW'])))
    // the other story, its file and its test are not in the chain
    expect(c.nodes.has('US-1')).toBe(false)
    expect(c.nodes.has('store.py')).toBe(false)
    expect(c.nodes.has('t_add')).toBe(false)
  })

  it('only marks edges it really walked', () => {
    const c = chainOf(graph, 'US-2')
    expect(sorted(c.edges)).toEqual(sorted(new Set(['REQ->US-2', 'US-2->api.py', 'US-2->t_404', 't_404->R2', 'R1->R2', 'R2->REVIEW'])))
    // US-1 -> api.py joins two nodes but US-1 is not in the chain
    expect(c.edges.has('US-1->api.py')).toBe(false)
  })

  it('a test shows its story above and the run and review below', () => {
    const c = chainOf(graph, 't_add')
    expect(sorted(c.nodes)).toEqual(sorted(new Set(['REQ', 'US-1', 't_add', 'R1', 'R2', 'REVIEW'])))
  })

  it('the last run shows its tests, the earlier failing run and the review', () => {
    const c = chainOf(graph, 'R2')
    expect(c.nodes.has('R1')).toBe(true)
    expect(c.edges.has('R1->R2')).toBe(true)
    expect(c.nodes.has('t_add') && c.nodes.has('t_404') && c.nodes.has('REVIEW')).toBe(true)
  })

  it('the request reaches every node, the earlier run included', () => {
    const c = chainOf(graph, 'REQ')
    expect(c.nodes.size).toBe(graph.nodes.length)
    expect(c.edges.size).toBe(graph.edges.length)
  })

  it('a test also shows the earlier failing run (fix history)', () => {
    const c = chainOf(graph, 't_404')
    expect(c.nodes.has('R1')).toBe(true)
    expect(c.edges.has('R1->R2')).toBe(true)
  })

  it('returns an empty chain for no selection or an unknown id', () => {
    expect(chainOf(graph, null).nodes.size).toBe(0)
    expect(chainOf(graph, 'nope').nodes.size).toBe(0)
  })

  it('does not loop forever on a cycle', () => {
    const cyc: ProjectGraph = { nodes: [node('a', 'file'), node('b', 'file')], edges: [edge('a', 'b', 'x'), edge('b', 'a', 'x')] }
    expect(sorted(chainOf(cyc, 'a').nodes)).toEqual(['a', 'b'])
  })
})

describe('FS-04 short-cut lines for hidden kinds', () => {
  const visible = (...hiddenKinds: GraphNode['kind'][]) =>
    new Set(graph.nodes.filter((n) => !hiddenKinds.includes(n.kind)).map((n) => n.id))
  const ids = (edges: GraphEdge[]) => edges.map((e) => e.id).sort()

  it('with stories hidden, the request is joined to its files and tests', () => {
    const b = bridgeEdges(graph, visible('story'))
    expect(ids(b)).toEqual(['REQ~>api.py', 'REQ~>store.py', 'REQ~>t_404', 'REQ~>t_add'])
    expect(b.every((e) => e.kind === 'bridge')).toBe(true)
  })

  it('with tests hidden, each story is joined to the run', () => {
    expect(ids(bridgeEdges(graph, visible('test')))).toEqual(['US-1~>R2', 'US-2~>R2'])
  })

  it('goes through several hidden kinds in a row', () => {
    expect(ids(bridgeEdges(graph, visible('story', 'test')))).toEqual(['REQ~>R2', 'REQ~>api.py', 'REQ~>store.py'])
  })

  it('adds nothing when nothing is hidden, or when a hidden kind has nothing below it', () => {
    expect(bridgeEdges(graph, visible())).toEqual([])
    expect(bridgeEdges(graph, visible('file'))).toEqual([])
  })

  it('never starts or ends a short-cut at a hidden node', () => {
    const v = visible('story', 'run')
    for (const e of bridgeEdges(graph, v)) expect(v.has(e.source) && v.has(e.target)).toBe(true)
  })

  it('chain highlighting follows the short-cut lines', () => {
    const v = visible('story')
    const tree = { nodes: graph.nodes.filter((n) => v.has(n.id)), edges: [...graph.edges.filter((e) => v.has(e.source) && v.has(e.target)), ...bridgeEdges(graph, v)] }
    const c = chainOf(tree, 't_404')
    expect(c.nodes.has('REQ')).toBe(true)
    expect(c.edges.has('REQ~>t_404')).toBe(true)
  })
})

describe('FS-04 agent flow picking', () => {
  const flow: ProjectGraph = {
    nodes: [node('REQ', 'request'), node('X1', 'agent'), node('X2', 'agent'), node('X3', 'agent')],
    edges: [edge('REQ', 'X1', 'generates'), edge('X1', 'X2', 'generates'), edge('X2', 'X3', 'runs')],
  }
  it('lights the picked call and the hand-overs right before and after it', () => {
    const c = neighbours(flow, 'X2')
    expect(sorted(c.nodes)).toEqual(['X1', 'X2', 'X3'])
    expect(sorted(c.edges)).toEqual(['X1->X2', 'X2->X3'])
  })
  it('is empty without a pick', () => {
    expect(neighbours(flow, null).nodes.size).toBe(0)
    expect(neighbours(flow, 'nope').nodes.size).toBe(0)
  })
})
