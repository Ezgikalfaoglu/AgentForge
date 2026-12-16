import { afterEach, describe, expect, it, vi } from 'vitest'
import { deleteProject, undoProjectDelete } from './projectDeletes'

afterEach(() => vi.unstubAllGlobals())

describe('project deletion', () => {
  it('uses the server receipt for undo', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ ok: true, undo_token: 'abc', undo_expires_at: 123 })))
      .mockResolvedValueOnce(new Response('{"ok":true}'))
    vi.stubGlobal('fetch', fetchMock)
    const receipt = await deleteProject('pj/1', 'Saved')
    expect(receipt).toEqual({ id: 'pj/1', title: 'Saved', token: 'abc', expiresAt: 123000 })
    await undoProjectDelete(receipt)
    expect(fetchMock.mock.calls[0]).toEqual(['/api/projects/pj%2F1', { method: 'DELETE' }])
    expect(fetchMock.mock.calls[1]).toEqual(['/api/projects/pj%2F1/undo-delete', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{"undo_token":"abc"}',
    }])
  })

  it('reports an expired undo', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{"detail":"The undo period has expired"}', { status: 410 })))
    await expect(undoProjectDelete({ id: 'pj', title: 'Saved', token: 'abc', expiresAt: 0 }))
      .rejects.toMatchObject({ status: 410, message: 'The undo period has expired' })
  })
})
