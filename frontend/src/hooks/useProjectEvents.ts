// Live project events over Server-Sent Events. Owner: Nisa.
// The rules (no duplicates, when to stop, how long to wait) live in projectEvents.ts and are tested there;
// this hook only opens, reconnects and closes the connection.
import { useEffect, useState } from 'react'
import { api } from '../services/api'
import type { ProjectEvent } from '../types/project'
import { EVENT_TYPES, addEvent, isFinal, retryDelay, runLabelOf } from './projectEvents'

export { EVENT_TYPES }
export type ConnectionState = 'connecting' | 'open' | 'reconnecting' | 'closed'

export function useProjectEvents(sessionId: string | undefined) {
  const [events, setEvents] = useState<ProjectEvent[]>([])
  const [done, setDone] = useState(false)
  const [connection, setConnection] = useState<ConnectionState>('connecting')
  useEffect(() => {
    if (!sessionId) return
    const id = sessionId
    setEvents([]); setDone(false); setConnection('connecting')

    let es: EventSource | null = null
    let retryTimer: number | undefined
    let attempt = 0
    let stopped = false

    function onEvent(msg: MessageEvent) {
      const ev = JSON.parse(msg.data) as ProjectEvent
      setEvents((prev) => addEvent(prev, ev))
      if (isFinal(ev.type)) {
        stopped = true
        setDone(true); setConnection('closed'); es?.close()
      }
    }

    function connect() {
      es = new EventSource(api.eventsUrl(id))
      es.onopen = () => { attempt = 0; setConnection('open') }
      EVENT_TYPES.forEach((t) => es?.addEventListener(t, onEvent))
      es.onerror = () => {
        es?.close()
        if (stopped) return
        setConnection('reconnecting')
        const delay = retryDelay(attempt)
        attempt += 1
        retryTimer = window.setTimeout(connect, delay)
      }
    }

    connect()
    return () => { stopped = true; window.clearTimeout(retryTimer); es?.close() }
  }, [sessionId])
  return { events, done, connection, runLabel: runLabelOf(events) }
}
