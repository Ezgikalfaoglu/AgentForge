// Live project events over Server-Sent Events. Owner: Nisa.
// TODO(nisa, FS-05): reconnect with backoff, expose connection state in the UI.
import { useEffect, useState } from 'react'
import { api } from '../services/api'
import type { ProjectEvent } from '../types/project'

export const EVENT_TYPES = ['project_started', 'agent_started', 'agent_finished', 'requirements_created', 'story_created',
  'design_created', 'file_planned', 'code_generated', 'tests_written', 'test_run_completed', 'fix_round_started',
  'review_completed', 'traceability_updated', 'package_ready', 'project_completed', 'project_failed', 'project_cancelled']
const FINAL = ['project_completed', 'project_failed', 'project_cancelled']

export function useProjectEvents(sessionId: string | undefined) {
  const [events, setEvents] = useState<ProjectEvent[]>([])
  const [done, setDone] = useState(false)
  useEffect(() => {
    if (!sessionId) return
    setEvents([]); setDone(false)
    const es = new EventSource(api.eventsUrl(sessionId))
    const onEvent = (msg: MessageEvent) => {
      const ev = JSON.parse(msg.data) as ProjectEvent
      setEvents((prev) => (prev.some((p) => p.id === ev.id) ? prev : [...prev, ev]))
      if (FINAL.includes(ev.type)) { setDone(true); es.close() }
    }
    EVENT_TYPES.forEach((t) => es.addEventListener(t, onEvent))
    es.onerror = () => es.close()
    return () => es.close()
  }, [sessionId])
  return { events, done }
}
