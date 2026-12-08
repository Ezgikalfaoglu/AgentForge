// How each agent looks in the observatory: name, role, icon and colour. Owner: Nisa (FS-07).
// One place, so the timeline, the call list and the details panel always agree.
// Class names are written out in full because Tailwind only keeps classes it can find in the code.
import { Code, Crosshair, Eye, FileText, Landmark, ShieldCheck, type LucideIcon } from 'lucide-react'

export interface AgentLook { name: string; role: string; icon: LucideIcon; tile: string; bar: string }

const LOOKS: Record<string, AgentLook> = {
  orchestrator: { name: 'Orchestrator', role: 'Runs the team and keeps the budget', icon: Crosshair, tile: 'bg-ink text-white', bar: 'bg-ink' },
  analyst: { name: 'Requirements Analyst', role: 'Writes user stories and acceptance criteria', icon: FileText, tile: 'bg-indigo text-white', bar: 'bg-indigo' },
  architect: { name: 'Architect', role: 'Plans the files and interfaces', icon: Landmark, tile: 'bg-mint text-white', bar: 'bg-mint' },
  developer: { name: 'Developer', role: 'Writes the code and fixes it when tests fail', icon: Code, tile: 'bg-lemon text-ink', bar: 'bg-lemon' },
  qa: { name: 'QA Engineer', role: 'Writes the tests and runs them', icon: ShieldCheck, tile: 'bg-peach text-white', bar: 'bg-peach' },
  reviewer: { name: 'Reviewer', role: 'Reviews the final code', icon: Eye, tile: 'bg-pink text-white', bar: 'bg-pink' },
}

export function agentLook(agent: string): AgentLook {
  return LOOKS[agent] ?? { name: agent, role: '', icon: Crosshair, tile: 'bg-ink-soft text-white', bar: 'bg-ink-soft' }
}
