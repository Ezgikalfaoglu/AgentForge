import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, BACKEND_DOWN, BACKEND_SLOW, api } from './api'

const answer = (status: number, body: string, type = 'application/json') =>
  vi.fn().mockResolvedValue(new Response(body, { status, headers: { 'Content-Type': type } }))

afterEach(() => { vi.unstubAllGlobals() })

async function failure(): Promise<ApiError> {
  try { await api.health() } catch (e) { return e as ApiError }
  throw new Error('expected the call to fail')
}

describe('FS-10 API errors in words a user understands', () => {
  it('backend not running (no answer at all)', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    const e = await failure()
    expect(e).toBeInstanceOf(ApiError)
    expect([e.status, e.message]).toEqual([0, BACKEND_DOWN])
  })

  it('backend not running behind the dev proxy (a 500 that is not FastAPI JSON)', async () => {
    vi.stubGlobal('fetch', answer(500, 'Internal Server Error', 'text/plain'))
    expect((await failure()).message).toBe(BACKEND_DOWN)
  })

  it('too slow: our own timeout', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new DOMException('aborted', 'AbortError')))
    expect((await failure()).message).toBe(BACKEND_SLOW)
  })

  it('keeps the backend\'s own message and status', async () => {
    vi.stubGlobal('fetch', answer(404, JSON.stringify({ detail: 'Project session not found' })))
    const e = await failure()
    expect([e.status, e.message]).toEqual([404, 'Project session not found'])
  })

  it('a real 500 from FastAPI keeps its message', async () => {
    vi.stubGlobal('fetch', answer(500, JSON.stringify({ detail: 'database is locked' })))
    expect((await failure()).message).toBe('database is locked')
  })

  it('returns the body when all is well', async () => {
    vi.stubGlobal('fetch', answer(200, JSON.stringify({ status: 'ok', mode: 'offline' })))
    expect(await api.health()).toEqual({ status: 'ok', mode: 'offline' })
  })
})
