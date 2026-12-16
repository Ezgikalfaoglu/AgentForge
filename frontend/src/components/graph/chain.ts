// Chain highlighting for the Build Canopy. Owner: Nisa (FS-04).
// Pure function, no React. From the clicked node it walks the edges up (what it came from)
// and down (what came out of it). Only the edges it really walked are part of the chain,
// so clicking US-4 shows REQ -> US-4 -> its files and tests -> the run -> the review, and nothing else.
// Test runs linked by a fix round (R1 -> R2) always come together: tests only point at the last run,
// and the earlier failing run is part of their story.
import type { GraphEdge, ProjectGraph } from '../../types/project'

export interface Chain { nodes: Set<string>; edges: Set<string> }

export const EMPTY_CHAIN: Chain = { nodes: new Set(), edges: new Set() }

export function chainOf(graph: ProjectGraph, id: string | null): Chain {
  if (!id || !graph.nodes.some((n) => n.id === id)) return EMPTY_CHAIN
  const nodes = new Set([id])
  const edges = new Set<string>()
  walk(graph, id, 'down', nodes, edges)
  walk(graph, id, 'up', nodes, edges)
  addFixHistory(graph, nodes, edges)
  return { nodes, edges }
}

function walk(graph: ProjectGraph, start: string, dir: 'up' | 'down', nodes: Set<string>, edges: Set<string>) {
  const seen = new Set([start])
  const queue = [start]
  while (queue.length) {
    const cur = queue.shift()!
    for (const e of graph.edges) {
      const from = dir === 'down' ? e.source : e.target
      const to = dir === 'down' ? e.target : e.source
      if (from !== cur) continue
      edges.add(e.id)
      nodes.add(to)
      if (!seen.has(to)) { seen.add(to); queue.push(to) }
    }
  }
}

/** Runs joined by "fixes" edges are one history: if one is in the chain, all of them are. */
function addFixHistory(graph: ProjectGraph, nodes: Set<string>, edges: Set<string>) {
  const fixes = graph.edges.filter((e) => e.kind === 'fixes')
  let grew = true
  while (grew) {
    grew = false
    for (const e of fixes) {
      if (!nodes.has(e.source) && !nodes.has(e.target)) continue
      if (!edges.has(e.id)) { edges.add(e.id); grew = true }
      for (const id of [e.source, e.target]) if (!nodes.has(id)) { nodes.add(id); grew = true }
    }
  }
}

/**
 * Short-cut lines for the filters. When a kind is hidden (for example Stories), the lines through it
 * would disappear and the request would look unconnected. For every visible node this finds the first
 * visible nodes below it, going only through hidden nodes, and returns one "bridge" edge to each.
 * Nothing new is invented: every bridge stands for a real path of backend edges.
 */
export function bridgeEdges(graph: ProjectGraph, visible: Set<string>): GraphEdge[] {
  const out = new Map<string, GraphEdge[]>()
  for (const e of graph.edges) out.set(e.source, [...(out.get(e.source) ?? []), e])
  const direct = new Set(graph.edges.map((e) => `${e.source}->${e.target}`))
  const bridges = new Map<string, GraphEdge>()

  for (const start of visible) {
    const seen = new Set<string>()
    const stack = (out.get(start) ?? []).filter((e) => !visible.has(e.target)).map((e) => e.target)
    while (stack.length) {
      const hidden = stack.pop()!
      if (seen.has(hidden)) continue
      seen.add(hidden)
      for (const e of out.get(hidden) ?? []) {
        if (!visible.has(e.target)) { stack.push(e.target); continue }
        if (e.target === start || direct.has(`${start}->${e.target}`)) continue
        const id = `${start}~>${e.target}`
        bridges.set(id, { id, source: start, target: e.target, kind: 'bridge' })
      }
    }
  }
  return [...bridges.values()]
}

/** Agent flow: the picked call and the calls right before and after it (the hand-overs). */
export function neighbours(graph: ProjectGraph, id: string | null): Chain {
  if (!id || !graph.nodes.some((n) => n.id === id)) return EMPTY_CHAIN
  const nodes = new Set([id])
  const edges = new Set<string>()
  for (const e of graph.edges) {
    if (e.source === id || e.target === id) { edges.add(e.id); nodes.add(e.source); nodes.add(e.target) }
  }
  return { nodes, edges }
}
