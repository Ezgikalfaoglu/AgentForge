// Build Canopy graph: request -> stories -> files and tests -> test runs -> review. Owner: Nisa (FS-04).
// Baseline: one row per node kind. TODO(nisa, FS-04): custom node components from the design,
// dagre/ELK layout, chain highlighting on select, filters, minimap, "agent flow" + "story focus" modes.
import { Background, Controls, ReactFlow, type Edge, type Node } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import type { ProjectGraph } from '../../types/project'

const ROW: Record<string, number> = { request: 0, story: 1, file: 2, test: 3, run: 4, review: 5, agent: 1 }
const LOOK: Record<string, string> = {
  request: 'bg-indigo text-white font-extrabold', story: 'bg-indigo-tint text-indigo-text',
  file: 'bg-white border-2 border-mint font-mono', test: 'bg-lemon-tint text-[#5C4700]',
  run: 'bg-white border-2 border-peach rounded-full', review: 'bg-pink-tint text-pink-text border-2 border-dashed border-pink',
}
const EDGE: Record<string, string> = { generates: '#5B5BFF', implements: '#2DD4A4', verifies: '#E5B400', runs: '#FF8A5B', fixes: '#FF8A5B', reviews: '#FF5C9A', pending: '#B4B9D6' }
const STATUS: Record<string, string> = { passed: '✓', failing: '✕', failed: '✕', error: '✕', untested: '?', not_run: '○', approve: '✓', changes_requested: '!' }

export function BuildCanopy({ graph, onSelect }: { graph: ProjectGraph; onSelect?: (id: string) => void }) {
  const perRow: Record<number, number> = {}
  const nodes: Node[] = graph.nodes.map((n) => {
    const row = ROW[n.kind] ?? 0
    const col = (perRow[row] = (perRow[row] ?? 0) + 1) - 1
    const mark = n.status ? `${STATUS[n.status] ?? ''} ` : ''
    return {
      id: n.id, position: { x: col * 190, y: row * 110 },
      data: { label: <span title={n.label}>{mark}{n.kind === 'story' ? `${n.id} · ` : ''}{n.label.slice(0, 40)}</span> },
      className: `rounded-xl px-3 py-2 text-xs font-bold shadow-sm ${LOOK[n.kind] ?? 'bg-white'}`,
      style: { width: 170, border: undefined },
    }
  })
  const edges: Edge[] = graph.edges.map((e) => ({
    id: e.id, source: e.source, target: e.target,
    style: { stroke: EDGE[e.kind] ?? '#B4B9D6', strokeWidth: 2, strokeDasharray: ['fixes', 'pending'].includes(e.kind) ? '6 5' : undefined },
  }))
  return (
    <div className="h-[560px] rounded-card bg-[#FAFBFF]">
      <ReactFlow nodes={nodes} edges={edges} fitView onNodeClick={(_, n) => onSelect?.(n.id)} proOptions={{ hideAttribution: true }}>
        <Background gap={22} color="#DCE0F5" />
        <Controls />
      </ReactFlow>
    </div>
  )
}
