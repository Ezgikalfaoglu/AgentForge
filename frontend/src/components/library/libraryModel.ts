import type { ProjectSession, SessionStatus } from '../../types/project'
import type { api } from '../../services/api'

export type LibraryProject = Awaited<ReturnType<typeof api.history>>[number]
export type LibraryFilters = { query: string; status: SessionStatus | ''; favorites: boolean }

export const statusLooks: Record<SessionStatus, { label: string; tone: 'mint' | 'indigo' | 'lemon' | 'peach' | 'gray' }> = {
  queued: { label: 'Queued', tone: 'lemon' },
  running: { label: 'Running', tone: 'indigo' },
  completed: { label: 'Completed', tone: 'mint' },
  failed: { label: 'Failed', tone: 'peach' },
  cancelled: { label: 'Cancelled', tone: 'gray' },
}

export function historyArgs(filters: LibraryFilters): [string, SessionStatus | undefined, boolean | undefined] {
  return [filters.query.trim(), filters.status || undefined, filters.favorites ? true : undefined]
}

export function projectPath(project: Pick<ProjectSession, 'id' | 'status'>): string {
  return `${project.status === 'completed' ? '/delivery' : '/workspace'}/${encodeURIComponent(project.id)}`
}

export function projectDate(value: string): string {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? 'Unknown date' : date.toLocaleDateString(undefined, {
    day: 'numeric', month: 'short', year: 'numeric',
  })
}

export function libraryView(loading: boolean, error: string | null, count: number, filtered: boolean) {
  if (loading) return 'loading'
  if (error) return 'error'
  if (count === 0) return filtered ? 'noResults' : 'empty'
  return 'projects'
}

export function scheduleSearch(query: string, publish: (query: string) => void): () => void {
  const timer = setTimeout(() => publish(query.trim()), 300)
  return () => clearTimeout(timer)
}
