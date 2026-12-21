// Pure logic of the live event stream, used by useProjectEvents. Owner: Nisa (FS-05).
// No React and no EventSource here, so every rule can be tested with vitest (projectEvents.test.ts).
import type { ProjectEvent, RunLabel } from '../types/project'

/** Every event type of docs/api-contracts/events.md (schema v1.0). */
export const EVENT_TYPES = ['project_started', 'agent_started', 'agent_finished', 'requirements_created', 'story_created',
  'design_created', 'file_planned', 'code_generated', 'tests_written', 'test_run_completed', 'fix_round_started',
  'review_completed', 'traceability_updated', 'package_ready', 'project_completed', 'project_failed', 'project_cancelled', 'budget_warning',
  'app_ui_created', 'app_ui_skipped']

/** After one of these the project is over, so the stream is closed. */
export const FINAL_TYPES = ['project_completed', 'project_failed', 'project_cancelled']

/** Longest wait before trying to reconnect. */
export const MAX_RETRY_MS = 10_000

/** Adds an event unless one with the same id is already there: on every (re)connect the backend replays past events. */
export function addEvent(prev: ProjectEvent[], ev: ProjectEvent): ProjectEvent[] {
  return prev.some((p) => p.id === ev.id) ? prev : [...prev, ev]
}

export function isFinal(type: string): boolean {
  return FINAL_TYPES.includes(type)
}

/** Wait before reconnect attempt n (0 = first): 1 s, 2 s, 4 s, 8 s, then 10 s at most. */
export function retryDelay(attempt: number): number {
  return Math.min(1000 * 2 ** attempt, MAX_RETRY_MS)
}

/** "live" or "offline" from the project_started event; null until it has arrived. */
export function runLabelOf(events: ProjectEvent[]): RunLabel | null {
  const started = events.find((e) => e.type === 'project_started')
  return (started?.payload.run_label as RunLabel | undefined) ?? null
}
