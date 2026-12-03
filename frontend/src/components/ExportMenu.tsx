// Owner: Melike (AF-06, AF-07). Markdown, JSON and project ZIP downloads.
// TODO(melike): use GET /api/projects/{id}/export?format=markdown|json|package and show errors.
export function ExportMenu({ sessionId }: { sessionId: string }) {
  return (
    <div className="flex gap-2">
      <a className="btn-secondary" href={`/api/projects/${sessionId}/export?format=markdown`}>Markdown</a>
      <a className="btn-secondary" href={`/api/projects/${sessionId}/export?format=json`}>JSON</a>
    </div>
  )
}
