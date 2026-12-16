import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../../services/api'
import { updateProject } from './projectUpdates'

afterEach(() => vi.unstubAllGlobals())

describe('project updates', () => {
  it('sends title and favorite, including false, to PATCH', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response('{"ok":true}'))
    vi.stubGlobal('fetch', fetchMock)
    await updateProject('pj_1', { title: 'New title', favorite: false })
    expect(fetchMock).toHaveBeenCalledWith('/api/projects/pj_1', {
      method: 'PATCH', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title: 'New title', favorite: false }),
    })
  })

  it('preserves backend errors', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{"detail":"Project session not found"}', { status: 404 })))
    await expect(updateProject('missing', { favorite: true })).rejects.toMatchObject({
      status: 404, message: 'Project session not found',
    } satisfies Partial<ApiError>)
  })

  it.each([{ title: 'Renamed' }, { favorite: true }, { favorite: false }])('sends the requested change %j', async (changes) => {
    const fetchMock = vi.fn().mockResolvedValue(new Response('{"ok":true}'))
    vi.stubGlobal('fetch', fetchMock)
    await updateProject('pj_1', changes)
    expect(fetchMock.mock.calls[0][1].body).toBe(JSON.stringify(changes))
  })
})
