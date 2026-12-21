// Turns one event into a sentence for the activity feed. Owner: Nisa (FS-03).
import type { ProjectEvent } from '../../types/project'

export interface FeedLine { who: string; text: string; warning: boolean }

const WHO: Record<string, string> = {
  orchestrator: 'Orchestrator', analyst: 'Analyst', architect: 'Architect',
  developer: 'Developer', qa: 'QA Engineer', reviewer: 'Reviewer',
}

// The step bar and the Agent observatory already show every call starting and finishing,
// so the feed keeps only results. A failed call is still shown.
export function showInFeed(e: ProjectEvent): boolean {
  if (e.type === 'agent_started') return false
  if (e.type === 'agent_finished') return e.status === 'error'
  return true
}

export function describeEvent(e: ProjectEvent): FeedLine {
  const p = e.payload
  const ids = e.entity_ids
  const who = WHO[e.agent ?? ''] ?? e.agent ?? 'System'
  const warning = e.status === 'warning' || e.status === 'error'
  const line = (text: string): FeedLine => ({ who, text, warning })

  switch (e.type) {
    case 'project_started':      return line(`Started a ${p.mode} build`)
    case 'agent_finished':       return line(`Failed: ${p.task}`)
    case 'requirements_created': return line(`Wrote ${ids.length} user stories`)
    case 'story_created':        return line(`${ids[0]}: ${p.story}`)
    case 'design_created':       return line(`Planned ${ids.length} files`)
    case 'file_planned':         return line(`${ids[0]}: ${p.purpose}`)
    case 'code_generated':       return line(`Wrote code version ${p.version} (${ids.length} files)`)
    case 'tests_written':        return line(`Wrote tests in ${ids.join(', ')}`)
    case 'test_run_completed':
      if (e.agent === 'orchestrator') return line(String(p.note ?? 'The fix loop stopped'))
      return line(`Test run ${ids[0]}: ${p.passed} passed, ${p.failed} failed, ${p.errors} errors`)
    case 'fix_round_started':    return line(`Fix round ${p.round}: the failing tests go back to the Developer`)
    case 'traceability_updated': return line(`Updated traceability for ${ids.length} stories`)
    case 'review_completed':     return line(p.verdict === 'approve' ? 'Approved the code' : 'Requested changes')
    case 'package_ready':        return line('The delivery package is ready')
    case 'budget_warning':       return { who, warning: true, text: String(p.note ?? `Used ${p.percent}% of the token budget`) }
    case 'project_completed':    return line('Project finished')
    case 'project_failed':       return { who, warning: true, text: `Project failed: ${p.error ?? p.reason ?? 'unknown error'}` }
    case 'project_cancelled':    return line('Project cancelled')
    case 'app_ui_created':       return line('Wrote a web page for the API (open it in Delivery → App)')
    case 'app_ui_skipped':       return { who, warning: e.status === 'warning', text: `No app page: ${p.reason ?? 'not built'}` }
    default:                     return line(e.type.replaceAll('_', ' '))
  }
}