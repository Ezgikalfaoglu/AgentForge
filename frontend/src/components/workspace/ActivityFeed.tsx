// The "What's happening" list on the left of the workspace. Owner: Nisa (FS-03).
// Sentences come from describeEvent.ts; this file only draws them.
import type { ProjectEvent } from '../../types/project'
import { describeEvent, showInFeed } from './describeEvent'

function clock(iso: string) {
  return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

export function ActivityFeed({ events }: { events: ProjectEvent[] }) {
  const shown = events.filter(showInFeed)
  return (
    <aside className="card flex max-h-[600px] flex-col gap-2 overflow-auto p-4">
      <h2 className="font-extrabold">What’s happening</h2>
      {shown.length === 0 && <p className="help">Waiting for the first event…</p>}
      <ol className="flex flex-col gap-2">
        {shown.map((e) => {
          const { who, text, warning } = describeEvent(e)
          return (
            <li key={e.id} className={`rounded-xl px-3 py-2 text-[13px] ${warning ? 'bg-peach-tint' : 'bg-mist'}`}>
              <div className="flex justify-between gap-2">
                <b>{who}</b>
                <span className="help">{clock(e.timestamp)}</span>
              </div>
              <p className={warning ? 'font-semibold text-peach-text' : ''}>{warning && '⚠ '}{text}</p>
            </li>
          )
        })}
      </ol>
    </aside>
  )
}