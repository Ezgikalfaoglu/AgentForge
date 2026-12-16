// Owner: Melike. Project downloads (AF-06, AF-07).
import { useState } from 'react'
import { Download } from 'lucide-react'
import { ApiError, BACKEND_DOWN, BACKEND_SLOW } from '../services/api'

export type ExportFormat = 'markdown' | 'json' | 'package'

const formats = {
  markdown: { label: 'Markdown', extension: 'md', mime: 'text/markdown' },
  json: { label: 'JSON', extension: 'json', mime: 'application/json' },
  package: { label: 'Project ZIP', extension: 'zip', mime: 'application/zip' },
} as const

export async function downloadProjectExport(id: string, format: ExportFormat): Promise<void> {
  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), 20000)
  let response: Response
  try {
    response = await fetch(`/api/projects/${encodeURIComponent(id)}/export?format=${format}`, { signal: controller.signal })
    if (response.status === 501) throw new ApiError(501, 'Not built yet')
    if (!response.ok) {
      const body = await response.json().catch(() => null) as { detail?: unknown } | null
      if (body === null && response.status >= 500) throw new ApiError(0, BACKEND_DOWN)
      throw new ApiError(response.status, typeof body?.detail === 'string' ? body.detail : response.statusText || 'Could not download the export.')
    }
    if (!response.headers.get('Content-Type')?.toLowerCase().startsWith(formats[format].mime)) {
      throw new ApiError(response.status, 'The backend returned an unexpected export format.')
    }
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    try {
      link.href = url
      link.download = `${id.replace(/[^A-Za-z0-9_-]/g, '_') || 'project'}.${formats[format].extension}`
      document.body.appendChild(link)
      link.click()
    } finally {
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    }
  } catch (error) {
    if (error instanceof ApiError) throw error
    throw new ApiError(0, error instanceof DOMException && error.name === 'AbortError' ? BACKEND_SLOW : BACKEND_DOWN)
  } finally {
    window.clearTimeout(timer)
  }
}

export function ExportMenu({ sessionId, compact = false }: { sessionId: string; compact?: boolean }) {
  const [busy, setBusy] = useState<ExportFormat | null>(null)
  const [message, setMessage] = useState<{ text: string; error: boolean } | null>(null)

  async function download(format: ExportFormat) {
    setBusy(format)
    setMessage(null)
    try {
      await downloadProjectExport(sessionId, format)
      setMessage({ text: 'Download started', error: false })
    } catch (error) {
      setMessage({ text: error instanceof Error ? error.message : 'Could not download the export.', error: true })
    } finally {
      setBusy(null)
    }
  }

  const options = <div className="flex flex-wrap items-center gap-2">
    {(Object.keys(formats) as ExportFormat[]).map((format) => <button key={format} type="button" className="btn-secondary"
      disabled={busy !== null} aria-busy={busy === format} onClick={() => void download(format)}>
      {busy === format ? 'Downloading…' : formats[format].label}
    </button>)}
    {message && <p role={message.error ? 'alert' : 'status'} className={`w-full text-sm font-semibold ${message.error ? 'text-pink-text' : 'text-mint-text'}`}>{message.text}</p>}
  </div>

  return compact ? <details className="w-full">
    <summary className="btn-secondary cursor-pointer"><Download size={16} aria-hidden />Export</summary>
    <div className="mt-2">{options}</div>
  </details> : options
}
