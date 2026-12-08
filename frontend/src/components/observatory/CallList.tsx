// "Calls in order": every agent call, oldest first. Owner: Nisa (FS-07).
// Tokens and duration are on each row, so a click is only needed for the input / output.
import type { AgentExecution } from '../../types/project'
import { Card } from '../common/Card'
import { AgentIcon } from './AgentIcon'
import { CallStatusTag } from './CallStatusTag'
import { agentLook } from './agentLook'
import { callSeconds, formatSeconds, formatTokens } from './observatoryStats'

interface Props { calls: AgentExecution[]; selectedId: string | undefined; onSelect: (call: AgentExecution) => void }

export function CallList({ calls, selectedId, onSelect }: Props) {
  return (
    <Card className="flex flex-col gap-1 p-4">
      <h2 className="px-2 pb-2 font-extrabold">Calls in order</h2>
      <ol className="flex flex-col gap-1">
        {calls.map((call) => {
          const selected = call.id === selectedId
          const time = call.finished_at ? formatSeconds(callSeconds(call)) : 'running'
          return (
            <li key={call.id}>
              <button
                type="button"
                onClick={() => onSelect(call)}
                aria-current={selected}
                className={`flex w-full cursor-pointer items-center gap-3 rounded-2xl px-3 py-2.5 text-left transition ${selected ? 'bg-indigo-tint' : 'hover:bg-mist'}`}
              >
                <AgentIcon agent={call.agent} />
                <span className="flex min-w-0 flex-1 flex-col">
                  <span className="text-[14.5px] font-bold">{agentLook(call.agent).name}</span>
                  <span className="truncate text-[12.5px] text-ink-muted">{call.task}</span>
                  <span className="text-[12px] text-ink-soft">{formatTokens(call.tokens_in + call.tokens_out)} tokens · {time}</span>
                </span>
                <CallStatusTag call={call} />
              </button>
            </li>
          )
        })}
      </ol>
    </Card>
  )
}
