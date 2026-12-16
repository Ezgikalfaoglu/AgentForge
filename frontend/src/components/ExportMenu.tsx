// Owner: Melike. Markdown and JSON exports (AF-06).
import { useState } from 'react'
import { Download } from 'lucide-react'
import { downloadProjectExport, type ExportFormat } from './exportDownload'

export function ExportMenu({ sessionId, compact = false }: { sessionId: string; compact?: boolean }) {
  const [busy, setBusy] = useState<ExportFormat | null>(null)
  const [message, setMessage] = useState<{ text: string; error: boolean } | null>(null)

  async function download(format: ExportFormat) {
    setBusy(format)
    setMessage(null)
    try {
      await downloadProjectExport(sessionId, format)
      setMessage({ text: 'Download started', error: false })
    } catch (e) {
      setMessage({ text: e instanceof Error ? e.message : 'Could not download the export.', error: true })
    } finally {
      setBusy(null)
    }
  }

  const options = <div className="flex flex-wrap items-center gap-2">
    {(['markdown', 'json'] as const).map((format) => <button key={format} type="button" className="btn-secondary"
      disabled={busy !== null} onClick={() => void download(format)}>
      {busy === format ? 'Downloading…' : format === 'markdown' ? 'Markdown' : 'JSON'}
    </button>)}
    {message && <p role={message.error ? 'alert' : 'status'} className={`w-full text-sm font-semibold ${message.error ? 'text-pink-text' : 'text-mint-text'}`}>{message.text}</p>}
  </div>

  return compact ? <details className="w-full">
    <summary className="btn-secondary cursor-pointer"><Download size={16} aria-hidden />Export</summary>
    <div className="mt-2">{options}</div>
  </details> : options
}
