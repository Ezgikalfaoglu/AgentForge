// Details of the selected call: who, cost, attempts, note, then input and output side by side. Owner: Nisa (FS-07).
import type { AgentExecution } from '../../types/project'
import { Card } from '../common/Card'
import { AgentIcon } from './AgentIcon'
import { CallStatusTag } from './CallStatusTag'
import { JsonViewer } from './JsonViewer'
import { agentLook } from './agentLook'
import { callSeconds, formatSeconds, formatTokens } from './observatoryStats'

export function CallDetail({ call }: { call: AgentExecution | undefined }) {
  if (!call) {
    return (
      <Card className="p-5">
        <h2 className="font-extrabold">Details</h2>
        <p className="help mt-2">Pick a call in the list or the timeline.</p>
      </Card>
    )
  }
  const look = agentLook(call.agent)
  const boxes = [
    { k: 'Tokens in / out', v: `${formatTokens(call.tokens_in)} / ${formatTokens(call.tokens_out)}` },
    { k: 'Duration', v: call.finished_at ? formatSeconds(callSeconds(call)) : 'Still running' },
    { k: 'Attempts', v: String(call.attempts) },
  ]
  return (
    <div className="flex min-w-0 flex-col gap-4">
      <Card className="flex flex-col gap-4 p-5">
        <div className="flex items-start gap-4">
          <AgentIcon agent={call.agent} size="lg" />
          <div className="min-w-0 flex-1">
            <h2 className="text-[20px] font-extrabold leading-tight">{look.name}</h2>
            <p className="text-[13.5px] text-ink-muted">{look.role}</p>
            <p className="mt-1 text-[14px] font-semibold">{call.task}</p>
          </div>
          <CallStatusTag call={call} />
        </div>
        <div className="grid grid-cols-3 gap-3">
          {boxes.map((b) => (
            <div key={b.k} className="rounded-xl bg-mist px-3 py-2.5">
              <div className="help">{b.k}</div>
              <div className="text-[15px] font-bold">{b.v}</div>
            </div>
          ))}
        </div>
        {call.note && <p className="rounded-xl bg-lemon-tint px-4 py-3 text-[13.5px]"><b>Note:</b> {call.note}</p>}
        {call.error && <p className="rounded-xl bg-peach-tint px-4 py-3 text-[13.5px] text-peach-text"><b>Error:</b> {call.error}</p>}
      </Card>
      <div className="grid grid-cols-2 gap-4">
        <JsonViewer title="Input" value={call.input} />
        <JsonViewer title="Output" value={call.output} />
      </div>
    </div>
  )
}
