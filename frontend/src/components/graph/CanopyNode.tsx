// One node of the Build Canopy, styled by kind as in the design (05-workspace). Owner: Nisa (FS-04).
// Status is always an icon + a word, never colour alone. Names are the real names from the backend,
// only shortened for the card; the full text is in the tooltip and in the inspector.
import { memo, type KeyboardEvent } from 'react'
import { Handle, Position, type Node, type NodeProps } from '@xyflow/react'
import { AlertCircle, Check, Clock, HelpCircle, Loader2, MinusCircle, RotateCcw, X, type LucideIcon } from 'lucide-react'
import { agentLook } from '../observatory/agentLook'
import { formatTokens } from '../observatory/observatoryStats'
import type { GraphNode } from '../../types/project'
import { NODE_H, widthOf } from './canopyLayout'

export type CanopyNodeData = {
  node: GraphNode
  dimmed: boolean
  picked: boolean
  onPick: (id: string) => void
}
export type CanopyFlowNode = Node<CanopyNodeData, 'canopy'>

type Tone = 'mint' | 'peach' | 'lemon' | 'gray' | 'pink'
const STATUS: Record<string, { icon: LucideIcon; word: string; tone: Tone }> = {
  passed: { icon: Check, word: 'Passed', tone: 'mint' },
  failing: { icon: X, word: 'Failing', tone: 'peach' },
  failed: { icon: X, word: 'Failed', tone: 'peach' },
  error: { icon: X, word: 'Error', tone: 'peach' },
  skipped: { icon: MinusCircle, word: 'Skipped', tone: 'gray' },
  untested: { icon: HelpCircle, word: 'Untested', tone: 'lemon' },
  not_run: { icon: Clock, word: 'Not run yet', tone: 'gray' },
  approve: { icon: Check, word: 'Approved', tone: 'mint' },
  changes_requested: { icon: AlertCircle, word: 'Changes requested', tone: 'pink' },
  // agent calls (agent flow)
  done: { icon: Check, word: 'Done', tone: 'mint' },
  retried: { icon: RotateCcw, word: 'Retried', tone: 'lemon' },
  running: { icon: Loader2, word: 'Running', tone: 'gray' },
}
const TONE: Record<Tone, string> = {
  mint: 'text-mint-text', peach: 'text-peach-text', lemon: 'text-lemon-text', gray: 'text-ink-muted', pink: 'text-pink-text',
}
const BOX: Record<GraphNode['kind'], string> = {
  request: 'bg-indigo text-white border-2 border-indigo',
  story: 'bg-indigo-tint text-indigo-text border-2 border-indigo-tint',
  file: 'bg-white text-ink border-2 border-mint',
  test: 'bg-lemon-tint text-[#5C4700] border-2 border-lemon',
  run: 'bg-white text-ink border-2 border-peach',
  review: 'bg-pink-tint text-pink-text border-2 border-dashed border-pink',
  agent: 'bg-white text-ink border-2 border-line',
}
// Short agent names for the small agent-flow boxes; the full name is in the tooltip and the inspector.
const AGENT_SHORT: Record<string, string> = { analyst: 'Analyst', architect: 'Architect', developer: 'Developer', qa: 'QA', reviewer: 'Reviewer' }

const KIND_WORD: Record<GraphNode['kind'], string> = {
  request: 'Request', story: 'Story', file: 'File', test: 'Test', run: 'Test run', review: 'Review', agent: 'Agent',
}

/** Short code shown in the small chip: only codes the backend really sends (US-1, R1). */
function codeOf(n: GraphNode): string | null {
  return n.kind === 'story' || n.kind === 'run' ? n.id : null
}

/** Card text: the real name, shortened. */
function textOf(n: GraphNode): string {
  switch (n.kind) {
    case 'story': {
      // "As a user, I want to add a to-do item, so that …" -> "add a to-do item"
      const m = /\bI want(?: to)?\s+(.+?)(?:,?\s+so that\b.*)?$/i.exec(n.label)
      return m ? m[1] : n.label
    }
    case 'test': return n.label.replace(/^test_/, '').replace(/_/g, ' ')
    case 'run': return n.label.split(' · ').slice(1).join(' · ') || n.label // "Run R1 · 4/6 passed" -> "4/6 passed"
    case 'review': return 'Review'
    case 'agent': return String(n.data.task ?? n.label)
    default: return n.label
  }
}

function CanopyNodeView({ data }: NodeProps<CanopyFlowNode>) {
  const { node: n, dimmed, picked, onPick } = data
  const code = codeOf(n)
  const agent = n.kind === 'agent' ? agentLook(String(n.data.agent ?? '')) : null
  const statusKey = n.kind === 'agent' && n.status === 'done' && Number(n.data.attempts ?? 1) > 1 ? 'retried' : n.status
  const status = statusKey ? STATUS[statusKey] : n.kind === 'test' || n.kind === 'story' ? STATUS.not_run : undefined
  const tokens = agent ? Number(n.data.tokens_in ?? 0) + Number(n.data.tokens_out ?? 0) : 0
  const AgentIcon = agent?.icon
  const Icon = status?.icon
  const onKey = (e: KeyboardEvent) => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onPick(n.id) }
  }
  const isRequest = n.kind === 'request'

  return (
    <div
      role="button"
      tabIndex={0}
      aria-pressed={picked}
      aria-label={`${KIND_WORD[n.kind]}: ${n.label}${status ? `, ${status.word}` : ''}`}
      title={n.label}
      onKeyDown={onKey}
      style={{ width: widthOf(n.kind), height: NODE_H }}
      className={`flex flex-col justify-center gap-0.5 rounded-xl px-3 shadow-sm outline-none transition-[opacity,box-shadow] duration-200
        focus-visible:ring-4 focus-visible:ring-indigo/40 ${BOX[n.kind]}
        ${picked ? 'ring-4 ring-indigo/50' : ''} ${dimmed ? 'opacity-25' : 'opacity-100'}`}
    >
      <Handle type="target" position={Position.Top} isConnectable={false} className="!opacity-0" />
      <div className={`flex min-w-0 items-center gap-1.5 text-[12.5px] font-bold ${isRequest ? 'justify-center text-[13.5px] font-extrabold' : ''}`}>
        {code && <span className="shrink-0 rounded-md bg-white/70 px-1.5 py-px font-mono text-[11px]">{code}</span>}
        {agent && AgentIcon && <span className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-md ${agent.tile}`} aria-hidden><AgentIcon size={12} /></span>}
        {agent && <span className="shrink-0">{AGENT_SHORT[String(n.data.agent)] ?? agent.name} ·</span>}
        <span className={`truncate ${n.kind === 'file' ? 'font-mono' : ''}`}>{textOf(n)}</span>
      </div>
      {status && Icon && (
        <div className={`flex items-center gap-1 text-[11.5px] font-bold ${isRequest ? 'justify-center' : ''} ${TONE[status.tone]}`}>
          <Icon size={13} strokeWidth={2.8} aria-hidden />
          {status.word}
          {tokens > 0 && <span className="font-semibold text-ink-muted">· {formatTokens(tokens)} tokens</span>}
        </div>
      )}
      <Handle type="source" position={Position.Bottom} isConnectable={false} className="!opacity-0" />
      {n.kind === 'run' && (
        <>
          <Handle id="fix-out" type="source" position={Position.Right} isConnectable={false} className="!opacity-0" />
          <Handle id="fix-in" type="target" position={Position.Left} isConnectable={false} className="!opacity-0" />
        </>
      )}
      {n.kind === 'agent' && (
        // Agent flow lines go sideways on one line of the snake (canopyLayout.sideHandles).
        <>
          <Handle id="r-out" type="source" position={Position.Right} isConnectable={false} className="!opacity-0" />
          <Handle id="l-in" type="target" position={Position.Left} isConnectable={false} className="!opacity-0" />
          <Handle id="l-out" type="source" position={Position.Left} isConnectable={false} className="!opacity-0" />
          <Handle id="r-in" type="target" position={Position.Right} isConnectable={false} className="!opacity-0" />
        </>
      )}
    </div>
  )
}

export const CanopyNode = memo(CanopyNodeView)
