import { Check, Clock, HelpCircle, X } from 'lucide-react'
import type { TraceStatus } from '../../types/project'
import { Tag } from './Tag'

const looks = {
  passed:   { tone: 'mint',  icon: Check,      label: 'Passed' },
  failing:  { tone: 'peach', icon: X,          label: 'Failing' },
  untested: { tone: 'lemon', icon: HelpCircle, label: 'Untested' },
  not_run:  { tone: 'gray',  icon: Clock,      label: 'Not run yet' },
} as const

export function StatusChip({ status }: { status: TraceStatus }) {
  const { tone, icon: Icon, label } = looks[status]
  return (
    <Tag tone={tone}>
      <Icon size={14} strokeWidth={2.8} aria-hidden />
      {label}
    </Tag>
  )
}
