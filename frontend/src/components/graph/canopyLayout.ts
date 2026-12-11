// Build Canopy layout: puts graph nodes into fixed rows. Owner: Nisa (FS-04).
// Pure function, no React. The rows never change (request -> stories -> files -> tests -> runs -> review),
// so a small layered layout is enough and we do not need dagre/ELK.
//
// Inside a row, nodes are sorted by the average position of their parents in the row above
// (the "barycenter" rule). A file used by US-1 and US-2 sits under them, so fewer lines cross.
// Long rows wrap into more lines (how many per line depends on the panel width), so a Deep-mode
// project with 20 tests still fits the screen at a readable size.
import type { GraphEdge, GraphNode, ProjectGraph } from '../../types/project'

export type TreeKind = 'request' | 'story' | 'file' | 'test' | 'run' | 'review'

/** Row order of the build tree. Agent nodes are not part of it (they belong to "Agent flow"). */
export const TREE_ROWS: TreeKind[] = ['request', 'story', 'file', 'test', 'run', 'review']

export const NODE_W = 168
export const NODE_H = 58
export const REQUEST_W = 300
export const GAP_X = 16
export const GAP_Y = 44
export const MAX_PER_LINE = 5
export const READABLE_ZOOM = 0.65

export interface Point { x: number; y: number }

export function isTreeKind(kind: string): kind is TreeKind {
  return (TREE_ROWS as string[]).includes(kind)
}

export function widthOf(kind: string): number {
  return kind === 'request' ? REQUEST_W : NODE_W
}

/** How many nodes fit side by side in a panel of this width at a readable zoom (3 to 8). */
export function perLineFor(panelWidth: number): number {
  if (!(panelWidth > 0)) return MAX_PER_LINE
  const n = Math.floor((panelWidth / READABLE_ZOOM + GAP_X) / (NODE_W + GAP_X))
  return Math.min(8, Math.max(3, n))
}

/**
 * Top-left position of every build-tree node, centred on x = 0.
 * Nodes of other kinds (agent) get no position. The input is not changed.
 */
export function layoutCanopy(graph: ProjectGraph, perLine = MAX_PER_LINE): Map<string, Point> {
  const parents = parentMap(graph.edges)
  const rank = new Map<string, number>() // place of a node inside its own row, used by the row below
  const pos = new Map<string, Point>()
  let y = 0

  for (const kind of TREE_ROWS) {
    const row = graph.nodes.filter((n) => n.kind === kind)
    if (row.length === 0) continue
    const sorted = sortByParents(row, parents, rank)
    sorted.forEach((n, i) => rank.set(n.id, i))

    for (let start = 0; start < sorted.length; start += perLine) {
      const line = sorted.slice(start, start + perLine)
      const w = widthOf(kind)
      const total = line.length * w + (line.length - 1) * GAP_X
      line.forEach((n, i) => pos.set(n.id, { x: -total / 2 + i * (w + GAP_X), y }))
      y += NODE_H + GAP_Y
    }
  }
  return pos
}

function parentMap(edges: GraphEdge[]): Map<string, string[]> {
  const m = new Map<string, string[]>()
  for (const e of edges) {
    if (e.kind === 'fixes') continue // R1 -> R2 is a side link inside the run row, not a parent
    m.set(e.target, [...(m.get(e.target) ?? []), e.source])
  }
  return m
}

function sortByParents(row: GraphNode[], parents: Map<string, string[]>, rank: Map<string, number>): GraphNode[] {
  const score = (n: GraphNode, original: number) => {
    const ranks = (parents.get(n.id) ?? []).map((p) => rank.get(p)).filter((r): r is number => r !== undefined)
    return ranks.length ? ranks.reduce((a, b) => a + b, 0) / ranks.length : original
  }
  // Stories, runs and single nodes keep the backend order (US-1, US-2 … / R1, R2 …).
  if (row[0].kind === 'story' || row[0].kind === 'run' || row.length === 1) return row
  return row
    .map((n, i) => ({ n, i, s: score(n, i) }))
    .sort((a, b) => a.s - b.s || a.i - b.i) // ties keep the backend order, so the layout is stable
    .map((x) => x.n)
}
