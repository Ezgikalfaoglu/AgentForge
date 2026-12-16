import { ApiError, BACKEND_DOWN } from '../../services/api'

export async function updateProject(id: string, changes: { title?: string; favorite?: boolean }): Promise<void> {
  let response: Response
  try {
    response = await fetch(`/api/projects/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(changes),
    })
  } catch {
    throw new ApiError(0, BACKEND_DOWN)
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: unknown } | null
    throw new ApiError(response.status, typeof body?.detail === 'string' ? body.detail : response.statusText)
  }
}
