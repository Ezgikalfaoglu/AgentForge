import { afterEach, describe, expect, it, vi } from 'vitest'
import { downloadProjectExport } from './exportDownload'

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('project exports', () => {
  it.each([
    ['markdown', 'text/markdown; charset=utf-8', 'md'],
    ['json', 'application/json; charset=utf-8', 'json'],
  ] as const)('downloads %s using the response filename', async (format, mime, ext) => {
    const link = { href: '', download: '', click: vi.fn(), remove: vi.fn() }
    const appendChild = vi.fn()
    vi.stubGlobal('document', { createElement: () => link, body: { appendChild } })
    vi.stubGlobal('window', { setTimeout: vi.fn((callback: () => void) => callback()) })
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:export')
    const revoke = vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {})
    const fetchMock = vi.fn().mockResolvedValue(new Response('Çalışma', { headers: {
      'Content-Type': mime, 'Content-Disposition': `attachment; filename="pj_1.${ext}"`,
    } }))
    vi.stubGlobal('fetch', fetchMock)
    await downloadProjectExport('pj_1', format)
    expect(fetchMock).toHaveBeenCalledWith(`/api/projects/pj_1/export?format=${format}`)
    expect(link.download).toBe(`pj_1.${ext}`)
    expect(link.click).toHaveBeenCalledOnce()
    expect(link.remove).toHaveBeenCalledOnce()
    expect(revoke).toHaveBeenCalledWith('blob:export')
  })

  it('reports missing projects and rejects unexpected content', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(new Response('{"detail":"Project session not found"}', { status: 404 }))
      .mockResolvedValueOnce(new Response('<html></html>', { headers: { 'Content-Type': 'text/html' } })))
    await expect(downloadProjectExport('missing', 'json')).rejects.toThrow('Project session not found')
    await expect(downloadProjectExport('missing', 'markdown')).rejects.toThrow('unexpected export format')
  })
})
