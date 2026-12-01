// Owner: Melike (AF-06, AF-07). Copy, Markdown, JSON and research package downloads.
// TODO(melike): use GET /api/research/{id}/export?format=markdown|json|package and show errors.
export function ExportMenu({ sessionId }: { sessionId: string }) {
  return (
    <div className="flex gap-2">
      <a className="btn-secondary" href={`/api/research/${sessionId}/export?format=markdown`}>Markdown</a>
      <a className="btn-secondary" href={`/api/research/${sessionId}/export?format=json`}>JSON</a>
    </div>
  )
}
