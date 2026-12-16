// One metric card of the Benchmark lab: the same metric for both systems. Owner: Nisa (FS-08).
// An empty value says why it is empty ("not run", "waiting for summary", "not measured"); never a 0.
import type { BenchmarkRunInfo, SummaryCell } from '../../services/api'
import { SYSTEMS, cardValues, emptyReason, type MetricDef } from './benchModel'

interface Props {
  def: MetricDef
  table: SummaryCell[] | null
  run: BenchmarkRunInfo | null
  source: 'summary' | 'results' | null
}

export function MetricCard({ def, table, run, source }: Props) {
  const values = cardValues(def, table, run)
  return (
    <section className="card flex flex-col gap-2 p-5">
      <h3 className="flex items-center gap-2 text-[16px] font-extrabold"><span className={`h-2.5 w-2.5 rounded-[3px] ${def.dot}`} aria-hidden />{def.title}</h3>
      <p className="help">{def.help}</p>
      <div className="mt-1 flex flex-wrap gap-2">
        {values.map((v) => {
          const label = SYSTEMS.find((s) => s.key === v.system)!.short
          const n = v.n > 0 && def.key !== 'failed_runs' ? `mean of ${v.n} request means, ${v.projects} projects${v.missing ? `, ${v.missing} without a value` : ''}` : undefined
          return v.text ? (
            <span key={v.system} title={n} className={`rounded-full px-3 py-1 text-[13px] font-bold ${v.system === 'multi_agent' ? 'bg-indigo-tint text-indigo-text' : 'bg-[#EEF0F8] text-ink'}`}>
              {label} · {v.text}
            </span>
          ) : (
            <span key={v.system} className="rounded-full border-[1.5px] border-dashed border-line px-3 py-1 text-[12.5px] font-semibold text-ink-muted">
              {label} · {emptyReason(def, run !== null, source)}
            </span>
          )
        })}
      </div>
    </section>
  )
}
