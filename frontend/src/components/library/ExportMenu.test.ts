import { afterEach, describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { createElement } from 'react'
import { downloadProjectExport, ExportMenu } from '../ExportMenu'
import { ApiError, BACKEND_DOWN } from '../../services/api'

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('project exports', () => {
  it('shows all export options', () => {
    const html = renderToStaticMarkup(createElement(ExportMenu, { sessionId: 'pj_1' }))
    for (const label of ['Markdown', 'JSON', 'Project ZIP']) expect(html).toContain(label)
  })

  it.each([
    ['markdown', 'text/markdown; charset=utf-8', 'md'],
    ['json', 'application/json; charset=utf-8', 'json'],
    ['package', 'application/zip', 'zip'],
  ] as const)('downloads %s using the session filename', async (format, mime, ext) => {
    const link = { href: '', download: '', click: vi.fn(), remove: vi.fn() }
    const appendChild = vi.fn()
    vi.stubGlobal('document', { createElement: () => link, body: { appendChild } })
    vi.stubGlobal('window', { setTimeout: vi.fn((callback: () => void, ms: number) => {
      if (ms === 1000) callback()
      return 1
    }), clearTimeout: vi.fn() })
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:export')
    const revoke = vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {})
    const fetchMock = vi.fn().mockResolvedValue(new Response('Çalışma', { headers: {
      'Content-Type': mime,
    } }))
    vi.stubGlobal('fetch', fetchMock)
    await downloadProjectExport('pj_1', format)
    expect(fetchMock).toHaveBeenCalledWith(`/api/projects/pj_1/export?format=${format}`, expect.objectContaining({ signal: expect.any(AbortSignal) }))
    expect(link.download).toBe(`pj_1.${ext}`)
    expect(link.click).toHaveBeenCalledOnce()
    expect(link.remove).toHaveBeenCalledOnce()
    expect(revoke).toHaveBeenCalledWith('blob:export')
  })

  it('reports missing projects and rejects unexpected content', async () => {
    vi.stubGlobal('window', { setTimeout: vi.fn(), clearTimeout: vi.fn() })
    vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(new Response('{"detail":"Project session not found"}', { status: 404 }))
      .mockResolvedValueOnce(new Response('<html></html>', { headers: { 'Content-Type': 'text/html' } })))
    await expect(downloadProjectExport('missing', 'json')).rejects.toThrow('Project session not found')
    await expect(downloadProjectExport('missing', 'markdown')).rejects.toThrow('unexpected export format')
  })

  it('reports unimplemented ZIP and backend connection errors', async () => {
    vi.stubGlobal('window', { setTimeout: vi.fn(), clearTimeout: vi.fn() })
    vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(new Response(null, { status: 501 })).mockRejectedValueOnce(new TypeError('offline')))
    await expect(downloadProjectExport('pj_1', 'package')).rejects.toMatchObject({ status: 501, message: 'Not built yet' })
    await expect(downloadProjectExport('pj_1', 'json')).rejects.toEqual(new ApiError(0, BACKEND_DOWN))
  })
})
