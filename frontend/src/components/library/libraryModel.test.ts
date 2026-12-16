import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { ProjectCard } from './ProjectCard'
import { historyArgs, libraryView, projectDate, projectPath, scheduleSearch, statusLooks, type LibraryProject } from './libraryModel'

const project: LibraryProject = {
  id: 'pj_1', title: 'Library API', status: 'completed', favorite: true,
  run_label: 'offline_demo', created_at: '2026-01-01T10:00:00Z', updated_at: '2026-01-02T10:00:00Z',
}

describe('project library', () => {
  it('combines text, status and favorite filters for history', () => {
    expect(historyArgs({ query: '  library  ', status: 'running', favorites: true })).toEqual(['library', 'running', true])
    expect(historyArgs({ query: '', status: '', favorites: false })).toEqual(['', undefined, undefined])
  })

  it('supports each filter independently', () => {
    expect(historyArgs({ query: 'book', status: '', favorites: false })).toEqual(['book', undefined, undefined])
    expect(historyArgs({ query: '', status: 'failed', favorites: false })).toEqual(['', 'failed', undefined])
    expect(historyArgs({ query: '', status: '', favorites: true })).toEqual(['', undefined, true])
  })

  it('routes completed projects to delivery and other projects to workspace', () => {
    expect(projectPath(project)).toBe('/delivery/pj_1')
    expect(projectPath({ id: 'a b', status: 'running' })).toBe('/workspace/a%20b')
  })

  it('renders actual metadata, favorite state and actions', () => {
    const html = renderToStaticMarkup(createElement(MemoryRouter, null,
      createElement(ProjectCard, { project, update: vi.fn(), remove: vi.fn() })))
    expect(html).toContain('Library API')
    expect(html).toContain(statusLooks.completed.label)
    expect(html).toContain('Offline demo')
    expect(html).toContain('aria-pressed="true"')
    expect(html).toContain('/delivery/pj_1')
    expect(html).toContain('Rename Library API')
    expect(html).toContain('Delete Library API')
  })

  it('handles invalid dates', () => {
    expect(projectDate('invalid')).toBe('Unknown date')
  })

  it('distinguishes loading, error, empty and no matching projects', () => {
    expect(libraryView(true, null, 0, false)).toBe('loading')
    expect(libraryView(false, 'Offline', 0, false)).toBe('error')
    expect(libraryView(false, null, 0, false)).toBe('empty')
    expect(libraryView(false, null, 0, true)).toBe('noResults')
    expect(libraryView(false, null, 2, true)).toBe('projects')
  })

  it('publishes only the latest search after typing stops', () => {
    vi.useFakeTimers()
    try {
      const publish = vi.fn()
      const cancel = scheduleSearch('lib', publish)
      vi.advanceTimersByTime(150)
      cancel()
      scheduleSearch(' library ', publish)
      vi.advanceTimersByTime(299)
      expect(publish).not.toHaveBeenCalled()
      vi.advanceTimersByTime(1)
      expect(publish).toHaveBeenCalledOnce()
      expect(publish).toHaveBeenCalledWith('library')
    } finally {
      vi.useRealTimers()
    }
  })
})
