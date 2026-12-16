import { ApiError, BACKEND_DOWN } from '../../services/api'

export interface DeleteReceipt {
  id: string
  title: string
  token: string
  expiresAt: number
}

async function request<T>(path: string, init: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, init)
  } catch {
    throw new ApiError(0, BACKEND_DOWN)
  }
  const body = await response.json().catch(() => null) as { detail?: unknown } | null
  if (!response.ok) {
    throw new ApiError(response.status, typeof body?.detail === 'string' ? body.detail : response.statusText)
  }
  return body as T
}

export async function deleteProject(id: string, title: string): Promise<DeleteReceipt> {
  const result = await request<{ undo_token: string; undo_expires_at: number }>(
    `/projects/${encodeURIComponent(id)}`, { method: 'DELETE' },
  )
  return { id, title, token: result.undo_token, expiresAt: result.undo_expires_at * 1000 }
}

export async function undoProjectDelete(receipt: DeleteReceipt): Promise<void> {
  await request(`/projects/${encodeURIComponent(receipt.id)}/undo-delete`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ undo_token: receipt.token }),
  })
}
