// Live research events over Server-Sent Events. Owner: Nisa.
// TODO(nisa, FS-05): reconnect with backoff, expose connection state in the UI.
import { useEffect, useState } from 'react'
import { api } from '../services/api'
import type { ResearchEvent } from '../types/research'

const TYPES = ['research_started', 'plan_created', 'subquestion_created', 'agent_started', 'agent_finished', 'source_discovered',
  'evidence_extracted', 'claim_created', 'verification_completed', 'contradiction_detected', 'research_gap_detected',
  'additional_search_started', 'insight_created', 'report_generated', 'research_completed', 'research_failed', 'research_cancelled']

export function useResearchEvents(sessionId: string | undefined) {
  const [events, setEvents] = useState<ResearchEvent[]>([])
  const [done, setDone] = useState(false)
  useEffect(() => {
    if (!sessionId) return
    setEvents([]); setDone(false)
    const es = new EventSource(api.eventsUrl(sessionId))
    const onEvent = (msg: MessageEvent) => {
      const ev = JSON.parse(msg.data) as ResearchEvent
      setEvents((prev) => (prev.some((p) => p.id === ev.id) ? prev : [...prev, ev]))
      if (['research_completed', 'research_failed', 'research_cancelled'].includes(ev.type)) { setDone(true); es.close() }
    }
    TYPES.forEach((t) => es.addEventListener(t, onEvent))
    es.onerror = () => es.close()
    return () => es.close()
  }, [sessionId])
  return { events, done }
}
