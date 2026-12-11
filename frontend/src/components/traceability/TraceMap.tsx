// Traceability map: Code files -> Tests -> Acceptance criteria, design 06-traceability. Owner: Nisa (FS-06).
// Same tool as the Build Canopy (React Flow), laid out in three fixed columns.
// Picking an item lights its links (traceModel.litFor); the rest fades.
import { memo, useEffect, useMemo, type KeyboardEvent } from 'react'
import { Background, Controls, Handle, Position, ReactFlow, useReactFlow, type Edge, type Node, type NodeProps } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { Check, Clock, HelpCircle, MinusCircle, X, type LucideIcon } from 'lucide-react'
import type { CriterionTrace, TestRun } from '../../types/project'
import { litFor, mapData, outcomesOf, type Outcome, type Pick } from './traceModel'

const COL_X = { file: 0, test: 300, criterion: 600 }
const W = 240
const H = 72 // room for two lines of a long criterion
const GAP = 14

type Look = { icon: LucideIcon; word: string; text: string }
const LOOK: Record<string, Look> = {
  passed: { icon: Check, word: 'Passed', text: 'text-mint-text' },
  failing: { icon: X, word: 'Failing', text: 'text-peach-text' },
  failed: { icon: X, word: 'Failed', text: 'text-peach-text' },
  error: { icon: X, word: 'Error', text: 'text-peach-text' },
  skipped: { icon: MinusCircle, word: 'Skipped', text: 'text-ink-muted' },
  untested: { icon: HelpCircle, word: 'Untested', text: 'text-lemon-text' },
  not_run: { icon: Clock, word: 'Not run yet', text: 'text-ink-muted' },
  missing: { icon: X, word: 'Did not run', text: 'text-peach-text' },
}
const BOX = {
  file: 'bg-white border-2 border-mint',
  test: 'bg-lemon-tint border-2 border-lemon',
  criterion: 'bg-white border-2 border-indigo-tint',
}

type TraceNodeData = {
  kind: 'file' | 'test' | 'criterion'
  title: string
  sub: string
  status: string | null
  dimmed: boolean
  picked: boolean
  onPick: (p: Pick) => void
  id: string
}
type TraceFlowNode = Node<TraceNodeData, 'trace'>

function TraceNodeView({ data }: NodeProps<TraceFlowNode>) {
  const look = data.status ? LOOK[data.status] : undefined
  const Icon = look?.icon
  const onKey = (e: KeyboardEvent) => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); data.onPick({ kind: data.kind, id: data.id }) }
  }
  return (
    <div
      role="button" tabIndex={0} aria-pressed={data.picked} onKeyDown={onKey} title={`${data.title}${data.sub ? ` · ${data.sub}` : ''}`}
      aria-label={`${data.kind === 'criterion' ? 'Criterion' : data.kind === 'test' ? 'Test' : 'File'} ${data.title}${look ? `, ${look.word}` : ''}`}
      style={{ width: W, height: H }}
      className={`flex flex-col justify-center gap-0.5 rounded-xl px-3 shadow-sm outline-none transition-[opacity,box-shadow] duration-200
        focus-visible:ring-4 focus-visible:ring-indigo/40 ${BOX[data.kind]}
        ${data.picked ? 'ring-4 ring-indigo/50' : ''} ${data.dimmed ? 'opacity-25' : 'opacity-100'}
        ${data.kind === 'criterion' && data.status === 'failing' ? '!border-peach' : ''}
        ${data.kind === 'criterion' && data.status === 'untested' ? '!border-dashed !border-lemon' : ''}`}
    >
      <Handle type="target" position={Position.Left} isConnectable={false} className="!opacity-0" />
      <span className={`text-[12.5px] font-bold leading-snug text-ink ${data.kind === 'criterion' ? 'line-clamp-2 break-words' : 'truncate font-mono'}`}>{data.title}</span>
      <span className="flex min-w-0 items-center gap-1 text-[11.5px] font-bold">
        {look && Icon && <span className={`flex shrink-0 items-center gap-1 ${look.text}`}><Icon size={13} strokeWidth={2.8} aria-hidden />{look.word}</span>}
        {data.sub && <span className="truncate font-semibold text-ink-muted">{look ? '· ' : ''}{data.sub}</span>}
      </span>
      <Handle type="source" position={Position.Right} isConnectable={false} className="!opacity-0" />
    </div>
  )
}
const nodeTypes = { trace: memo(TraceNodeView) }

const PASSED = '#2DD4A4'
const FAILED = '#FF8A5B'
const WAITING = '#B4B9D6'
const BUILDS = '#9FE8D2'

interface Props {
  criteria: CriterionTrace[]
  run: TestRun | undefined
  pick: Pick
  onPick: (p: Pick) => void
}

export function TraceMap({ criteria, run, pick, onPick }: Props) {
  const data = useMemo(() => mapData(criteria), [criteria])
  const outcomes = useMemo(() => outcomesOf(run), [run])
  const lit = useMemo(() => litFor(pick, criteria), [pick, criteria])

  const nodes: TraceFlowNode[] = useMemo(() => {
    const on = (id: string) => pick === null || lit.has(id)
    const tallest = Math.max(data.files.length, data.tests.length, data.criteria.length)
    const top = (n: number) => ((tallest - n) * (H + GAP)) / 2 // centre shorter columns
    const node = (kind: TraceNodeData['kind'], id: string, i: number, n: number, title: string, sub: string, status: string | null): TraceFlowNode => ({
      id: `${kind}:${id}`, type: 'trace', position: { x: COL_X[kind], y: top(n) + i * (H + GAP) },
      width: W, height: H, measured: { width: W, height: H }, draggable: false, connectable: false,
      data: { kind, id, title, sub, status, dimmed: !on(id), picked: pick?.id === id && pick.kind === kind, onPick },
    })
    const testOutcome = (t: string): Outcome | 'missing' | 'not_run' => (!outcomes ? 'not_run' : outcomes.get(t) ?? 'missing')
    const storiesOf = (f: string) => [...new Set(criteria.filter((c) => c.files.includes(f)).map((c) => c.story_id))].join(', ')
    return [
      ...data.files.map((f, i) => node('file', f, i, data.files.length, f, storiesOf(f), null)),
      ...data.tests.map((t, i) => node('test', t, i, data.tests.length, t, '', testOutcome(t))),
      ...data.criteria.map((c, i) => node('criterion', c.criterion_id, i, data.criteria.length, `${c.criterion_id} · ${c.text}`, '', c.status)),
    ]
  }, [data, outcomes, lit, pick, onPick, criteria])

  const edges: Edge[] = useMemo(() => {
    const lineOn = (a: string, b: string) => pick !== null && lit.has(a) && lit.has(b)
    const style = (stroke: string, dash: string | undefined, a: string, b: string) => ({
      stroke, strokeDasharray: dash, strokeWidth: lineOn(a, b) ? 3 : 1.8,
      opacity: pick === null || lineOn(a, b) ? 1 : 0.12, transition: 'opacity .2s',
    })
    const fileTest = [...data.fileTest].map((k) => {
      const [f, t] = k.split('|')
      return { id: `ft:${k}`, source: `file:${f}`, target: `test:${t}`, focusable: false, selectable: false, style: style(BUILDS, undefined, f, t) }
    })
    const testCrit = [...data.testCriterion].map((k) => {
      const [t, c] = k.split('|')
      const o = outcomes?.get(t)
      const [stroke, dash] = o === 'passed' || o === 'skipped' ? [PASSED, undefined] : o ? [FAILED, '6 5'] : [WAITING, '6 5']
      return { id: `tc:${k}`, source: `test:${t}`, target: `criterion:${c}`, focusable: false, selectable: false, zIndex: lineOn(t, c) ? 1 : 0, style: style(stroke, dash, t, c) }
    })
    return [...fileTest, ...testCrit]
  }, [data, outcomes, lit, pick])

  if (criteria.length === 0) {
    return <div className="flex h-[560px] items-center justify-center rounded-card bg-[#FAFBFF]"><p className="help">No criteria match the search and filters.</p></div>
  }

  return (
    <div className="flex flex-col rounded-card bg-[#FAFBFF]">
      {/* Column titles sit above the canvas, so a node can never cover them. */}
      <div className="grid grid-cols-3 border-b border-line px-6 py-3 text-[12px] font-extrabold uppercase tracking-wide text-ink-muted">
        <span>Code files</span><span className="text-center">Tests</span><span className="text-right">Acceptance criteria</span>
      </div>
      <div className="relative h-[580px]">
      <ReactFlow
        nodes={nodes} edges={edges} nodeTypes={nodeTypes}
        onNodeClick={(_, n) => { const d = n.data as TraceNodeData; onPick(pick?.id === d.id && pick.kind === d.kind ? null : { kind: d.kind, id: d.id }) }}
        onPaneClick={() => onPick(null)}
        nodesDraggable={false} nodesConnectable={false} nodesFocusable={false} elementsSelectable={false}
        minZoom={0.3} maxZoom={1.5} proOptions={{ hideAttribution: true }}
      >
        <Background gap={22} color="#DCE0F5" />
        <Controls showInteractive={false} position="bottom-right" fitViewOptions={FIT} />
        <FitOnChange count={nodes.length} />
      </ReactFlow>
      <div className="pointer-events-none absolute bottom-3 left-3 flex flex-wrap gap-x-3 rounded-xl bg-white/90 px-3 py-1.5 text-[12px] font-semibold text-ink-muted shadow-sm">
        {legend('builds', BUILDS)}{legend('passed', PASSED)}{legend('failed', FAILED, '6 5')}{legend('not run', WAITING, '6 5')}
      </div>
      </div>
    </div>
  )
}

const FIT = { padding: 0.08, minZoom: 0.55, maxZoom: 1 }

/** Fit when the visible items change (search, filters, another run). */
function FitOnChange({ count }: { count: number }) {
  const { fitView } = useReactFlow()
  useEffect(() => {
    const t = window.setTimeout(() => { void fitView({ ...FIT, duration: 250 }) }, 30)
    return () => window.clearTimeout(t)
  }, [count, fitView])
  return null
}

function legend(label: string, color: string, dash?: string) {
  return (
    <span key={label} className="flex items-center gap-1.5 whitespace-nowrap">
      <svg width="18" height="6" aria-hidden><line x1="0" y1="3" x2="18" y2="3" stroke={color} strokeWidth="3" strokeDasharray={dash} /></svg>
      {label}
    </span>
  )
}
