// Status of one agent call: icon + word, never colour alone (NFR-08). Owner: Nisa (FS-07).
// A call that finished on its second attempt shows "Retried" instead of "Done".
import { Check, Loader, RotateCw, X } from 'lucide-react'
import type { AgentExecution } from '../../types/project'
import { Tag } from '../common/Tag'

const looks = {
  running: { tone: 'indigo', icon: Loader,   label: 'Running' },
  done:    { tone: 'mint',   icon: Check,    label: 'Done' },
  retried: { tone: 'lemon',  icon: RotateCw, label: 'Retried' },
  failed:  { tone: 'peach',  icon: X,        label: 'Failed' },
} as const

export function CallStatusTag({ call }: { call: AgentExecution }) {
  const key = call.status === 'done' && call.attempts > 1 ? 'retried' : call.status
  const { tone, icon: Icon, label } = looks[key]
  return (
    <Tag tone={tone} className="shrink-0">
      <Icon size={14} strokeWidth={2.8} aria-hidden />
      {label}
    </Tag>
  )
}
