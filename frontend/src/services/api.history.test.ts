import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from './api'

afterEach(() => { vi.unstubAllGlobals() })

describe('AF-02 history filters', () => {
  it('preserves the existing query and encodes combined filters', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response('[]', { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)
    await api.history('a & b', 'completed', false)
    const url = new URL(fetchMock.mock.calls[0][0], 'http://localhost')
    expect(url.pathname).toBe('/api/projects/history')
    expect(Object.fromEntries(url.searchParams)).toEqual({ q: 'a & b', status: 'completed', favorite: 'false' })
  })

  it('omits unset filters for existing callers', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response('[]', { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)
    await api.history('library')
    const url = new URL(fetchMock.mock.calls[0][0], 'http://localhost')
    expect(Object.fromEntries(url.searchParams)).toEqual({ q: 'library' })
  })
})
