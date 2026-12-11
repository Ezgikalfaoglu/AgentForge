// Run timeline: one lane per agent, one bar per call, in the agent's colour. Owner: Nisa (FS-07).
// Positions come from timeline(). A retried call is striped, a running one pulses, a failed one has a red edge.
import type { AgentExecution } from '../../types/project'
import { Card } from '../common/Card'
import { agentLook } from './agentLook'
import { formatSeconds, type TimelineLane } from './observatoryStats'

const STRIPES = 'repeating-linear-gradient(135deg, rgba(255,255,255,.55) 0 6px, transparent 6px 12px)'

interface Props { seconds: number; lanes: TimelineLane[]; selectedId: string | undefined; onSelect: (call: AgentExecution) => void }

export function RunTimeline({ seconds, lanes, selectedId, onSelect }: Props) {
  return (
    <Card className="flex flex-col gap-3 p-5">
      <div className="flex items-baseline justify-between">
        <h2 className="font-extrabold">Run timeline</h2>
        <span className="help">0 s → {formatSeconds(seconds)}</span>
      </div>
      <div className="grid grid-cols-[150px_1fr] items-center gap-x-4 gap-y-2.5">
        {lanes.map((lane) => (
          <div key={lane.agent} className="contents">
            <span className="text-[13.5px] font-semibold text-ink-muted">{agentLook(lane.agent).name}</span>
            <div className="relative h-5 rounded-full bg-mist">
              {lane.bars.map(({ call, left, width }) => (
                <button
                  key={call.id}
                  type="button"
                  title={`${call.task} · ${call.status}`}
                  aria-label={`${agentLook(call.agent).name}: ${call.task}, ${call.status}`}
                  onClick={() => onSelect(call)}
                  className={[
                    'absolute top-0 h-5 cursor-pointer rounded-full transition hover:brightness-90',
                    agentLook(call.agent).bar,
                    call.status === 'running' ? 'animate-pulse' : '',
                    call.status === 'failed' ? 'ring-2 ring-peach-text' : '',
                    call.id === selectedId ? 'outline outline-2 outline-offset-2 outline-ink' : '',
                  ].join(' ')}
                  style={{ left: `${left}%`, width: `${width}%`, backgroundImage: call.attempts > 1 ? STRIPES : undefined }}
                />
              ))}
            </div>
          </div>
        ))}
      </div>
      <p className="help">Click a bar or a call below to see its input and output.</p>
    </Card>
  )
}
