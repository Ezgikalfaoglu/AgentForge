import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import { ProjectDeleteButton, ProjectDeleteNotices } from './ProjectDeleteControls'

describe('delete controls', () => {
  it('offers a confirmation step before deleting', () => {
    const html = renderToStaticMarkup(createElement(ProjectDeleteButton, {
      id: 'pj_1', title: 'Saved', remove: vi.fn(),
    }))
    expect(html).toContain('Delete')
    expect(html).not.toContain('Confirm delete')
  })

  it('renders undo and accessible errors outside the removed row', () => {
    const html = renderToStaticMarkup(createElement(ProjectDeleteNotices, {
      receipts: [{ id: 'pj_1', title: 'Saved', token: 'abc', expiresAt: 123 }],
      error: 'Restore failed', undo: vi.fn(),
    }))
    expect(html).toContain('Deleted Saved')
    expect(html).toContain('Undo')
    expect(html).toContain('role="alert"')
  })
})
