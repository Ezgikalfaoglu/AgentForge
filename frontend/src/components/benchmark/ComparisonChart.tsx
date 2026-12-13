// Comparison chart of the rate metrics, drawn only from the summary table (FS-08 acceptance). Owner: Nisa.
import { BarChart3 } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { ChartPoint } from './benchModel'

/** Splits a label into lines of at most `max` characters, at spaces: "Reference tests passed" -> ["Reference", "tests passed"]. */
export function wrapLabel(text: string, max = 13): string[] {
  const lines: string[] = []
  for (const word of text.split(' ')) {
    const last = lines[lines.length - 1]
    if (last !== undefined && `${last} ${word}`.length <= max) lines[lines.length - 1] = `${last} ${word}`
    else lines.push(word)
  }
  return lines
}

/** X-axis label on two lines, so long metric names never run into each other. */
function WrappedTick({ x = 0, y = 0, payload }: { x?: number; y?: number; payload?: { value: string } }) {
  return (
    <text x={x} y={y + 12} textAnchor="middle" fontSize={11.5} fill="#5B6180">
      {wrapLabel(payload?.value ?? '').map((line, i) => <tspan key={i} x={x} dy={i === 0 ? 0 : 14}>{line}</tspan>)}
    </text>
  )
}

export function ComparisonChart({ data }: { data: ChartPoint[] }) {
  return (
    <section className="card flex flex-col gap-3 p-5">
      <h3 className="text-[16px] font-extrabold">Comparison chart</h3>
      {data.length === 0 ? (
        <div className="flex h-[220px] flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-line text-ink-muted">
          <BarChart3 size={40} strokeWidth={1.4} aria-hidden />
          <p className="help">Bars appear after the first full run.</p>
        </div>
      ) : (
        <div className="h-[260px]" role="img" aria-label={`Bar chart: ${data.map((d) => `${d.metric}: single ${d.single ?? 'not measured'}%, team ${d.team ?? 'not measured'}%`).join('; ')}`}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -16 }} barGap={4}>
              <CartesianGrid vertical={false} stroke="#E6E9F5" />
              <XAxis dataKey="metric" tick={<WrappedTick />} interval={0} height={44} tickLine={false} axisLine={false} />
              <YAxis domain={[0, 100]} tickFormatter={(v: number) => `${v}%`} tick={{ fontSize: 11.5, fill: '#5B6180' }} tickLine={false} axisLine={false} />
              <Tooltip formatter={(v: number) => `${v}%`} cursor={{ fill: '#F4F6FF' }} />
              <Legend wrapperStyle={{ fontSize: 12.5 }} />
              <Bar dataKey="single" name="Single agent" fill="#B4B9D6" radius={[6, 6, 0, 0]} />
              <Bar dataKey="team" name="AgentForge team" fill="#5B5BFF" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
      {data.some((d) => d.single === null || d.team === null) && (
        <p className="help">A missing bar means the value was not measured (it is not 0%).</p>
      )}
    </section>
  )
}
