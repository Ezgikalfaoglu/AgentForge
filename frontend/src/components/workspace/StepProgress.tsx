// The 5 steps at the top of the workspace. Owner: Nisa (FS-03). Logic lives in buildSteps.ts.
import { Check, Clock, Loader2, X } from 'lucide-react'
import type { Step, StepState } from './buildSteps'

const looks: Record<StepState, { icon: typeof Check; circle: string; word: string }> = {
  waiting: { icon: Clock,   circle: 'bg-mist text-ink-soft',           word: 'Waiting' },
  running: { icon: Loader2, circle: 'bg-indigo-tint text-indigo-text', word: 'Running' },
  done:    { icon: Check,   circle: 'bg-mint-tint text-mint-text',     word: 'Done' },
  failing: { icon: X,       circle: 'bg-peach-tint text-peach-text',   word: 'Failing' },
}

export function StepProgress({ steps }: { steps: Step[] }) {
  return (
    <ol className="card flex gap-2 p-3">
      {steps.map((s, i) => {
        const { icon: Icon, circle, word } = looks[s.state]
        return (
          <li key={s.label} className="flex flex-1 items-center gap-3 px-3 py-2">
            <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-full ${circle}`}>
              <Icon size={18} strokeWidth={2.4} aria-hidden className={s.state === 'running' ? 'animate-spin' : ''} />
            </span>
            <div className="min-w-0">
              <div className="text-sm font-extrabold">{i + 1}. {s.label}</div>
              <div className="help truncate">{word} · {s.detail}</div>
            </div>
          </li>
        )
      })}
    </ol>
  )
}