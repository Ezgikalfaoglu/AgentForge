// Run log of the Benchmark lab: the newest projects of the selected run. Owner: Nisa (FS-08).
import { Check, Clock, X } from 'lucide-react'
import type { LogLine } from './benchModel'
import { formatValue } from './benchModel'

const STATUS: Record<LogLine['status'], { icon: typeof Check; word: string; text: string }> = {
  completed: { icon: Check, word: 'delivered', text: 'text-mint-text' },
  failed: { icon: X, word: 'failed', text: 'text-peach-text' },
  cancelled: { icon: Clock, word: 'cancelled', text: 'text-ink-muted' },
  provider_error: { icon: X, word: 'model API error', text: 'text-ink-muted' },
}

export function RunLog({ lines, note }: { lines: LogLine[]; note?: string }) {
  return (
    <section className="card flex flex-col gap-3 p-5">
      <h3 className="text-[16px] font-extrabold">Run log</h3>
      {note && <p className="help">{note}</p>}
      {lines.length === 0 ? (
        <p className="text-[13.5px] text-ink-muted">No benchmark has run yet.</p>
      ) : (
        <ul className="flex flex-col divide-y divide-line text-[13px]">
          {lines.map((l) => {
            const s = STATUS[l.status]
            const Icon = s.icon
            return (
              <li key={l.key} className="flex flex-col gap-0.5 py-2">
                <span className="flex items-center gap-2 whitespace-nowrap">
                  <b className="w-9 font-mono text-indigo-text">{l.request}</b>
                  <span className="font-semibold">{l.system}</span>
                  <span className="text-ink-muted">· run {l.run}</span>
                  <span className={`ml-auto flex items-center gap-1 font-bold ${s.text}`}><Icon size={13} strokeWidth={3} aria-hidden />{s.word}</span>
                </span>
                <span className="help pl-11">
                  {[formatValue(l.tokens, 'tokens') && `${formatValue(l.tokens, 'tokens')} tokens`, formatValue(l.seconds, 'seconds')].filter(Boolean).join(' · ')}
                  {!l.counted && <span title="Left out of every average; run again when the benchmark continues"> · not counted in the averages</span>}
                </span>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
