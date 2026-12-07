import type { RunLabel } from '../../types/project'
import type { ConnectionState } from '../../hooks/useProjectEvents'
import { Tag } from '../common/Tag'

const looks = {
  connecting:   { tone: 'gray',  text: 'Connecting…' },
  open:         { tone: 'mint',  text: 'Connected' },
  reconnecting: { tone: 'lemon', text: 'Reconnecting…' },
  closed:       { tone: 'gray',  text: 'Finished' },
} as const

export function ConnectionBadge({ connection, runLabel }: { connection: ConnectionState; runLabel: RunLabel | null }) {
  const look = looks[connection]
  return (
    <div className="flex items-center gap-2">
      {runLabel && (
        <Tag tone={runLabel === 'live' ? 'mint' : 'lemon'}>
          {runLabel === 'live' ? 'Live run' : 'Offline demo'}
        </Tag>
      )}
      <Tag tone={look.tone}>● {look.text}</Tag>
    </div>
  )
}