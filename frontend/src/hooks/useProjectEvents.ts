// Live project events over Server-Sent Events. Owner: Nisa.
import { useEffect, useState } from 'react'
import { api } from '../services/api'
import type { ProjectEvent, RunLabel } from '../types/project'

export const EVENT_TYPES = ['project_started', 'agent_started', 'agent_finished', 'requirements_created', 'story_created',
  'design_created', 'file_planned', 'code_generated', 'tests_written', 'test_run_completed', 'fix_round_started',
  'review_completed', 'traceability_updated', 'package_ready', 'project_completed', 'project_failed', 'project_cancelled', 'budget_warning']
const FINAL = ['project_completed', 'project_failed', 'project_cancelled']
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
      setEvents((prev) => (prev.some((p) => p.id === ev.id) ? prev : [...prev, ev]))
      if (FINAL.includes(ev.type)) {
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
        const delay = Math.min(1000 * 2 ** attempt, 10000)
        attempt += 1
        retryTimer = window.setTimeout(connect, delay)
      }
    }

    connect()
    return () => { stopped = true; window.clearTimeout(retryTimer); es?.close() }
  }, [sessionId])
  const started = events.find((e) => e.type === 'project_started')
  const runLabel = (started?.payload.run_label as RunLabel | undefined) ?? null
  return { events, done, connection, runLabel }
}
