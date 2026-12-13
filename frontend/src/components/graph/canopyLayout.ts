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
/** Agent boxes in the agent flow are a bit wider: they show the agent and its task. */
export const FLOW_W = 200

export interface Point { x: number; y: number }

export function isTreeKind(kind: string): kind is TreeKind {
  return (TREE_ROWS as string[]).includes(kind)
}

export function widthOf(kind: string): number {
  return kind === 'request' ? REQUEST_W : kind === 'agent' ? FLOW_W : NODE_W
}

/** How many nodes fit side by side in a panel of this width at a readable zoom (3 to 8). */
export function perLineFor(panelWidth: number, nodeW = NODE_W): number {
  if (!(panelWidth > 0)) return MAX_PER_LINE
  const n = Math.floor((panelWidth / READABLE_ZOOM + GAP_X) / (nodeW + GAP_X))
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

/**
 * Agent flow layout (FS-04, RK-08 "agents" mode): the request alone on top, then every agent call in
 * the order it ran (data.layer), as a snake: left to right, the next line right to left, and so on.
 * Consecutive calls are always next to each other or right below, so no line has to cross the graph.
 */
export function layoutFlow(graph: ProjectGraph, perLine = MAX_PER_LINE): Map<string, Point> {
  const pos = new Map<string, Point>()
  const request = graph.nodes.find((n) => n.kind === 'request')
  const calls = graph.nodes
    .map((n, i) => ({ n, i }))
    .filter(({ n }) => n.kind !== 'request')
    .sort((a, b) => Number(a.n.data.layer ?? a.i) - Number(b.n.data.layer ?? b.i) || a.i - b.i)
    .map(({ n }) => n)
  let y = 0
  if (request) {
    pos.set(request.id, { x: -REQUEST_W / 2, y })
    y += NODE_H + GAP_Y
  }
  const cols = Math.max(1, Math.min(perLine, calls.length))
  const left = -(cols * FLOW_W + (cols - 1) * GAP_X) / 2
  calls.forEach((n, i) => {
    const line = Math.floor(i / cols)
    const j = i % cols
    const col = line % 2 === 0 ? j : cols - 1 - j
    pos.set(n.id, { x: left + col * (FLOW_W + GAP_X), y: y + line * (NODE_H + GAP_Y) })
  })
  return pos
}

export type SideHandles = { sourceHandle: string; targetHandle: string } | undefined

/** Which sides a line between two boxes uses: sideways when they are on one line, else bottom to top. */
export function sideHandles(from: Point | undefined, to: Point | undefined): SideHandles {
  if (!from || !to || from.y !== to.y) return undefined
  return to.x > from.x ? { sourceHandle: 'r-out', targetHandle: 'l-in' } : { sourceHandle: 'l-out', targetHandle: 'r-in' }
}
