// Build Canopy graph: request -> stories -> files and tests -> test runs -> review. Owner: Nisa (FS-04).
// Everything comes from GET /projects/{id}/graph; nothing is drawn that the backend did not send.
// - layout: canopyLayout.ts (fixed rows, fewer crossing lines, long rows wrap)
// - click or Enter on a node: its whole chain is highlighted (chain.ts), the rest fades
// - filters hide whole kinds; the minimap and Fit help in big Deep-mode projects
// - when new nodes arrive during a live run, the graph fits itself to the screen again
// - "Agent flow" tab (RK-08 mode=agents): every agent call in the order it ran, as a snake (layoutFlow)
import { useCallback, useEffect, useMemo, useRef, useState, type RefObject } from 'react'
import { Background, ControlButton, Controls, MiniMap, ReactFlow, useReactFlow, useStore, type Edge } from '@xyflow/react'
import { Maximize } from 'lucide-react'
import '@xyflow/react/dist/style.css'
import type { GraphNode, ProjectGraph } from '../../types/project'
import { CanopyNode, type CanopyFlowNode } from './CanopyNode'
import { bridgeEdges, chainOf, neighbours } from './chain'
import { FLOW_W, NODE_H, isTreeKind, layoutCanopy, layoutFlow, perLineFor, sideHandles, widthOf } from './canopyLayout'

const nodeTypes = { canopy: CanopyNode }

const EDGE_COLOR: Record<string, string> = {
  generates: '#5B5BFF', implements: '#2DD4A4', verifies: '#E5B400', reviews: '#FF5C9A', pending: '#B4B9D6',
}
const PASSED = '#2DD4A4'
const FAILED = '#FF8A5B'
const FIX = '#C9A100'
const WAITING = '#B4B9D6'
const BRIDGE = '#9AA0BF'

const MINIMAP: Record<string, string> = {
  request: '#5B5BFF', story: '#C9C9FF', file: '#2DD4A4', test: '#FFD23F', run: '#FF8A5B', review: '#FF5C9A', agent: '#C9C9FF',
}

// Agent flow lines: what was handed over (RK-08 edge kinds).
const FLOW_LOOK: Record<string, { stroke: string; dash?: string; label: string }> = {
  generates: { stroke: '#5B5BFF', label: 'hand-over' },
  runs: { stroke: '#FF8A5B', label: 'test run' },
  fixes: { stroke: FIX, dash: '2 6', label: 'fix round' },
  reviews: { stroke: '#FF5C9A', label: 'review' },
}

export type GraphMode = 'build' | 'agents'

// Fit never shrinks the text below a readable size. If the graph is then taller than the panel,
// it starts at the top (the request) and the rest is reached by scrolling or with the minimap.
const FIT = { padding: 24, minZoom: 0.6, maxZoom: 1.1 }

// In a narrow panel the minimap would cover the graph itself, so it is shown only from this width.
const MINIMAP_MIN_PANEL = 480

type Filterable = 'story' | 'file' | 'test' | 'run'
const FILTERS: { kind: Filterable; label: string }[] = [
  { kind: 'story', label: 'Stories' }, { kind: 'file', label: 'Files' }, { kind: 'test', label: 'Tests' }, { kind: 'run', label: 'Runs' },
]

/** Style of one edge. Lines into a test run show the test's real result, as in the design legend. */
function edgeLook(kind: string, sourceStatus: string | null | undefined) {
  if (kind === 'bridge') return { stroke: BRIDGE, dash: '3 4' }
  if (kind === 'fixes') return { stroke: FIX, dash: '2 6' }
  if (kind === 'pending') return { stroke: WAITING, dash: '6 5' }
  if (kind === 'runs') {
    if (sourceStatus === 'passed') return { stroke: PASSED, dash: undefined }
    if (sourceStatus === 'failed' || sourceStatus === 'error') return { stroke: FAILED, dash: '6 5' }
    return { stroke: WAITING, dash: '6 5' }
  }
  return { stroke: EDGE_COLOR[kind] ?? WAITING, dash: undefined }
}

interface Props {
  graph: ProjectGraph
  /** The agent flow graph (mode=agents); null until it is loaded. */
  flow?: ProjectGraph | null
  mode?: GraphMode
  onModeChange?: (mode: GraphMode) => void
  onSelect?: (id: string | null) => void
  /** Node picked when the graph first appears, e.g. a file opened from Delivery with ?node= (GA-08). */
  initialPick?: string | null
}

export function BuildCanopy({ graph, flow = null, mode = 'build', onModeChange, onSelect, initialPick = null }: Props) {
  const agents = mode === 'agents'
  const [picked, setPicked] = useState<string | null>(initialPick)
  const [hidden, setHidden] = useState<Set<Filterable>>(new Set())

  const tree: ProjectGraph = useMemo(() => {
    if (agents) return flow ?? { nodes: [], edges: [] }
    const all = graph.nodes.filter((n) => isTreeKind(n.kind))
    const allIds = new Set(all.map((n) => n.id))
    const full = { nodes: all, edges: graph.edges.filter((e) => allIds.has(e.source) && allIds.has(e.target)) }
    const nodes = all.filter((n) => !hidden.has(n.kind as Filterable))
    const ids = new Set(nodes.map((n) => n.id))
    const direct = full.edges.filter((e) => ids.has(e.source) && ids.has(e.target))
    // Hidden kinds leave a dashed short-cut line, so the request never looks unconnected.
    return { nodes, edges: hidden.size ? [...direct, ...bridgeEdges(full, ids)] : direct }
  }, [graph, hidden, agents, flow])

  // A picked node that disappeared (hidden by a filter, or gone after a refresh) is dropped.
  const pickedHere = picked && tree.nodes.some((n) => n.id === picked) ? picked : null

  const select = useCallback((id: string | null) => { setPicked(id); onSelect?.(id) }, [onSelect])
  // A second click on the same node clears the highlight.
  const pick = useCallback((id: string) => select(pickedHere === id ? null : id), [select, pickedHere])
  useEffect(() => { if (picked && !pickedHere) select(null) }, [picked, pickedHere, select])

  // Build tree: the whole chain. Agent flow is one long chain, so only the hand-overs around the pick light up.
  const chain = useMemo(() => (agents ? neighbours(tree, pickedHere) : chainOf(tree, pickedHere)), [agents, tree, pickedHere])
  const box = useRef<HTMLDivElement>(null)
  const panelWidth = usePanelWidth(box)
  const perLine = agents ? perLineFor(panelWidth, FLOW_W) : perLineFor(panelWidth)
  const positions = useMemo(() => (agents ? layoutFlow(tree, perLine) : layoutCanopy(tree, perLine)), [agents, tree, perLine])

  const nodes: CanopyFlowNode[] = useMemo(() => tree.nodes.map((n) => ({
    id: n.id,
    type: 'canopy',
    position: positions.get(n.id) ?? { x: 0, y: 0 },
    // Fixed size, given as already measured: the graph is fetched again after every event, and without
    // this React Flow treats the new node objects as unmeasured and hides their lines until a resize.
    width: widthOf(n.kind),
    height: NODE_H,
    measured: { width: widthOf(n.kind), height: NODE_H },
    data: { node: n, picked: n.id === pickedHere, dimmed: pickedHere !== null && !chain.nodes.has(n.id), onPick: pick },
    draggable: false,
    connectable: false,
  })), [tree, positions, chain, pickedHere, pick])

  const edges: Edge[] = useMemo(() => {
    const byId = new Map<string, GraphNode>(tree.nodes.map((n) => [n.id, n]))
    return tree.edges.map((e) => {
      const look = agents ? FLOW_LOOK[e.kind] ?? { stroke: WAITING } : edgeLook(e.kind, byId.get(e.source)?.status)
      const on = pickedHere !== null && chain.edges.has(e.id)
      const off = pickedHere !== null && !on
      const fix = e.kind === 'fixes'
      return {
        id: e.id, source: e.source, target: e.target,
        ...(agents ? sideHandles(positions.get(e.source), positions.get(e.target))
          : { sourceHandle: fix ? 'fix-out' : undefined, targetHandle: fix ? 'fix-in' : undefined }),
        focusable: false, selectable: false,
        zIndex: on ? 1 : 0,
        style: { stroke: look.stroke, strokeWidth: on ? 3.5 : e.kind === 'bridge' ? 1.5 : 2, strokeDasharray: look.dash, opacity: off ? 0.15 : 1, transition: 'opacity .2s' },
      }
    })
  }, [tree, chain, pickedHere, agents, positions])

  const toggle = (kind: Filterable) => setHidden((cur) => {
    const next = new Set(cur)
    if (next.has(kind)) next.delete(kind)
    else next.add(kind)
    return next
  })

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center justify-between gap-2 px-2 pt-1">
        <div className="flex rounded-btn bg-mist p-1" role="tablist" aria-label="Graph view">
          {([['build', 'Build tree'], ['agents', 'Agent flow']] as const).map(([m, label]) => (
            <button key={m} role="tab" aria-selected={mode === m} onClick={() => onModeChange?.(m)}
              className={`rounded-[10px] px-3 py-1.5 text-[13.5px] font-bold ${mode === m ? 'bg-white shadow-sm' : 'text-ink-muted hover:text-ink'}`}>
              {label}
            </button>
          ))}
        </div>
        {!agents && <div className="flex flex-wrap items-center gap-1.5" aria-label="Show in graph">
          {FILTERS.map((f) => {
            const on = !hidden.has(f.kind)
            return (
              <button key={f.kind} type="button" aria-pressed={on} onClick={() => toggle(f.kind)}
                className={`rounded-full border-[1.5px] px-2.5 py-0.5 text-[12px] font-bold transition
                  ${on ? 'border-indigo bg-indigo-tint text-indigo-text' : 'border-line bg-white text-ink-soft line-through'}`}>
                {f.label}
              </button>
            )
          })}
        </div>}
      </div>
      <p className="help px-2">{agents
        ? (pickedHere ? 'Showing the hand-overs around the selected call. Click empty space to clear.' : 'Every agent call in the order it ran. Click one to see its task, tokens and attempts.')
        : (pickedHere ? 'Showing the chain of the selected node. Click empty space to clear.' : 'Click any node to see its chain and details.')}</p>

      <div ref={box} className="relative h-[600px] rounded-card bg-[#FAFBFF]">
        {agents && !flow && <p className="help absolute inset-x-0 top-1/2 z-10 text-center">Loading the agent flow…</p>}
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          onNodeClick={(_, n) => pick(n.id)}
          onPaneClick={() => { if (pickedHere) select(null) }}
          nodesDraggable={false}
          nodesConnectable={false}
          nodesFocusable={false}
          elementsSelectable={false}
          minZoom={0.2}
          proOptions={{ hideAttribution: true }}
        >
          <Background gap={22} color="#DCE0F5" />
          <Controls showInteractive={false} showFitView={false} position="bottom-right">
            <FitButton />
          </Controls>
          {panelWidth >= MINIMAP_MIN_PANEL && <MiniMap pannable zoomable position="top-right" style={{ width: 130, height: 90 }} ariaLabel="Mini map of the build graph"
            nodeColor={(n) => MINIMAP[(n.data as { node?: GraphNode }).node?.kind ?? ''] ?? '#DCE0F5'}
            nodeBorderRadius={8} maskColor="rgba(244,246,255,.7)" className="!rounded-xl !border !border-line" />}
          <FitOnGrow count={nodes.length} perLine={perLine} mode={mode} />
        </ReactFlow>
        {agents ? <FlowLegend /> : <Legend bridges={tree.edges.some((e) => e.kind === 'bridge')} />}
      </div>
    </div>
  )
}

/** Fits the graph into the panel, never below a readable zoom; a tall graph starts at the top. */
function useCanopyFit() {
  const { getNodes, getNodesBounds, setViewport } = useReactFlow()
  const w = useStore((st) => st.width)
  const h = useStore((st) => st.height)
  return useCallback((duration = 300) => {
    const nodes = getNodes()
    if (!nodes.length || !w || !h) return
    const b = getNodesBounds(nodes)
    const fit = Math.min((w - 2 * FIT.padding) / b.width, (h - 2 * FIT.padding) / b.height)
    const zoom = Math.min(FIT.maxZoom, Math.max(FIT.minZoom, fit))
    const x = w / 2 - (b.x + b.width / 2) * zoom
    const y = b.height * zoom + 2 * FIT.padding <= h ? h / 2 - (b.y + b.height / 2) * zoom : FIT.padding - b.y * zoom
    void setViewport({ x, y, zoom }, { duration })
  }, [getNodes, getNodesBounds, setViewport, w, h])
}

/** Fits again when the number of nodes changes (new stories, tests, runs during a live run, or a filter), the panel width changes the lines, or the tab changes. */
function FitOnGrow({ count, perLine, mode }: { count: number; perLine: number; mode: GraphMode }) {
  const fit = useCanopyFit()
  useEffect(() => {
    const t = window.setTimeout(() => fit(), 50)
    return () => window.clearTimeout(t)
  }, [count, perLine, mode, fit])
  return null
}

function FitButton() {
  const fit = useCanopyFit()
  return (
    <ControlButton onClick={() => fit()} title="Fit graph" aria-label="Fit graph">
      <Maximize size={12} aria-hidden />
    </ControlButton>
  )
}

/** Width of the graph panel; follows window resizes (0 until measured). */
function usePanelWidth(ref: RefObject<HTMLDivElement>) {
  const [width, setWidth] = useState(0)
  useEffect(() => {
    const el = ref.current
    if (!el || typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(([entry]) => setWidth(Math.round(entry.contentRect.width)))
    ro.observe(el)
    return () => ro.disconnect()
  }, [ref])
  return width
}

function FlowLegend() {
  return (
    <div className="pointer-events-none absolute bottom-3 left-3 flex max-w-[calc(100%-64px)] flex-wrap gap-x-3 gap-y-0.5 whitespace-nowrap rounded-xl bg-white/90 px-3 py-1.5 text-[12px] font-semibold text-ink-muted shadow-sm">
      {Object.values(FLOW_LOOK).map((l) => (
        <span key={l.label} className="flex items-center gap-1.5">
          <svg width="18" height="6" aria-hidden><line x1="0" y1="3" x2="18" y2="3" stroke={l.stroke} strokeWidth="3" strokeDasharray={l.dash} /></svg>
          {l.label}
        </span>
      ))}
    </div>
  )
}

function Legend({ bridges }: { bridges: boolean }) {
  const item = (label: string, color: string, dash?: string) => (
    <span className="flex items-center gap-1.5">
      <svg width="18" height="6" aria-hidden><line x1="0" y1="3" x2="18" y2="3" stroke={color} strokeWidth="3" strokeDasharray={dash} /></svg>
      {label}
    </span>
  )
  return (
    <div className="pointer-events-none absolute bottom-3 left-3 flex max-w-[calc(100%-64px)] flex-wrap gap-x-3 gap-y-0.5 whitespace-nowrap rounded-xl bg-white/90 px-3 py-1.5 text-[12px] font-semibold text-ink-muted shadow-sm">
      {item('passed', PASSED)}
      {item('failed', FAILED, '6 5')}
      {item('fix round', FIX, '2 6')}
      {item('waiting', WAITING, '6 5')}
      {bridges && item('via hidden', BRIDGE, '3 4')}
    </div>
  )
}
