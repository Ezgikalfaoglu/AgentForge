// Turns the event list into the 5 steps at the top of the workspace. Owner: Nisa (FS-03).
// Pure function: the same events always give the same steps. No timers, only real events.
import type { ProjectEvent } from '../../types/project'

export type StepState = 'waiting' | 'running' | 'done' | 'failing'
export interface Step { label: string; state: StepState; detail: string }

export function buildSteps(events: ProjectEvent[]): Step[] {
  const count = (type: string) => events.filter((e) => e.type === type).length
  const has = (type: string) => count(type) > 0
  const agentStarted = (agent: string) => events.some((e) => e.type === 'agent_started' && e.agent === agent)

  // 1. Analyse
  const analyse: Step = has('requirements_created')
    ? { label: 'Analyse', state: 'done', detail: `${count('story_created')} stories` }
    : { label: 'Analyse', state: agentStarted('analyst') ? 'running' : 'waiting', detail: 'Writing user stories' }

  // 2. Design
  const design: Step = has('design_created')
    ? { label: 'Design', state: 'done', detail: `${count('file_planned')} files planned` }
    : { label: 'Design', state: agentStarted('architect') ? 'running' : 'waiting', detail: 'Planning files' }

  // 3. Code
  const versions = count('code_generated')
  const fixRounds = count('fix_round_started')
  let code: Step
  if (versions === 0) code = { label: 'Code', state: agentStarted('developer') ? 'running' : 'waiting', detail: 'Writing code' }
  else if (fixRounds >= versions) code = { label: 'Code', state: 'running', detail: `Fixing · round ${fixRounds}` }
  else code = { label: 'Code', state: 'done', detail: fixRounds > 0 ? `Fixed in ${fixRounds} round(s)` : 'Code written' }

  // 4. Test: the last real test run decides
  const lastRun = events.filter((e) => e.type === 'test_run_completed' && e.agent === 'qa').pop()
  let test: Step
  if (lastRun) {
    const passed = Number(lastRun.payload.passed ?? 0)
    const total = passed + Number(lastRun.payload.failed ?? 0) + Number(lastRun.payload.errors ?? 0)
    test = { label: 'Test', state: lastRun.payload.ok ? 'done' : 'failing', detail: `${passed} of ${total} passed` }
  } else if (has('tests_written')) test = { label: 'Test', state: 'running', detail: 'Running tests' }
  else test = { label: 'Test', state: agentStarted('qa') ? 'running' : 'waiting', detail: 'Writing tests' }

  // 5. Review
  const verdict = events.find((e) => e.type === 'review_completed')?.payload.verdict
  const review: Step = verdict
    ? { label: 'Review', state: verdict === 'approve' ? 'done' : 'failing', detail: verdict === 'approve' ? 'Approved' : 'Changes requested' }
    : { label: 'Review', state: agentStarted('reviewer') ? 'running' : 'waiting', detail: 'Waiting' }

  return [analyse, design, code, test, review]
}