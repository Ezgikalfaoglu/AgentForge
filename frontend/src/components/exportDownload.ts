export type ExportFormat = 'markdown' | 'json'

export async function downloadProjectExport(id: string, format: ExportFormat): Promise<void> {
  let response: Response
  try {
    response = await fetch(`/api/projects/${encodeURIComponent(id)}/export?format=${format}`)
  } catch {
    throw new Error('Could not reach the backend. Try again.')
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: unknown } | null
    throw new Error(typeof body?.detail === 'string' ? body.detail : 'Could not download the export.')
  }
  const expected = format === 'json' ? 'application/json' : 'text/markdown'
  if (!response.headers.get('Content-Type')?.toLowerCase().startsWith(expected)) {
    throw new Error('The backend returned an unexpected export format.')
  }
  const blob = await response.blob()
  const extension = format === 'json' ? 'json' : 'md'
  const filename = response.headers.get('Content-Disposition')?.match(/filename="([A-Za-z0-9_-]+\.(?:md|json))"/i)?.[1]
    ?? `${id.replace(/[^A-Za-z0-9_-]/g, '_') || 'project'}.${extension}`
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  try {
    link.href = url
    link.download = filename
    document.body.appendChild(link)
    link.click()
  } finally {
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
}
