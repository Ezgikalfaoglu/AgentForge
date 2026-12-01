// Research Canopy graph. Owner: Nisa (FS-04).
// Baseline: one row per node kind. TODO(nisa, FS-04): custom node components from the design,
// dagre/ELK layout, path highlighting on select, filters, minimap, agent-flow + evidence-network modes.
import { Background, Controls, ReactFlow, type Edge, type Node } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import type { ResearchGraph } from '../../types/research'

const ROW: Record<string, number> = { question: 0, subquestion: 1, source: 2, evidence: 3, claim: 4, insight: 4, report: 5, agent: 1 }
const LOOK: Record<string, string> = {
  question: 'bg-indigo text-white font-extrabold', subquestion: 'bg-indigo-tint text-indigo-text',
  source: 'bg-white border-2 border-mint', evidence: 'bg-lemon-tint text-[#5C4700]',
  claim: 'bg-white border-2 border-peach rounded-full', report: 'bg-pink-tint text-pink-text border-2 border-dashed border-pink',
}
const EDGE: Record<string, string> = { supports: '#0FBF8C', contradicts: '#FF8A5B', insufficient: '#C9A100', retrieved: '#2DD4A4', extracts: '#E5B400', generates: '#5B5BFF', synthesizes: '#FF5C9A', pending: '#B4B9D6' }

export function CanopyGraph({ graph, onSelect }: { graph: ResearchGraph; onSelect?: (id: string) => void }) {
  const perRow: Record<number, number> = {}
  const nodes: Node[] = graph.nodes.map((n) => {
    const row = ROW[n.kind] ?? 0
    const col = (perRow[row] = (perRow[row] ?? 0) + 1) - 1
    return {
      id: n.id, position: { x: col * 190, y: row * 110 },
      data: { label: <span title={n.label}>{n.id.startsWith('S') || n.id.startsWith('E') || n.id.startsWith('C') ? `${n.id} · ` : ''}{n.label.slice(0, 40)}</span> },
      className: `rounded-xl px-3 py-2 text-xs font-bold shadow-sm ${LOOK[n.kind] ?? 'bg-white'}`,
      style: { width: 170, border: undefined },
    }
  })
  const edges: Edge[] = graph.edges.map((e) => ({
    id: e.id, source: e.source, target: e.target,
    style: { stroke: EDGE[e.kind] ?? '#B4B9D6', strokeWidth: 2, strokeDasharray: ['contradicts', 'pending', 'insufficient'].includes(e.kind) ? '6 5' : undefined },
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
