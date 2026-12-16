import { useEffect, useState } from 'react'
import { Trash2 } from 'lucide-react'
import { deleteProject, undoProjectDelete, type DeleteReceipt } from './projectDeletes'

// Keep this hook and the undo notice mounted at list level when a row disappears.
export function useProjectDeletion(onChange: () => void) {
  const [receipts, setReceipts] = useState<DeleteReceipt[]>([])
  const [error, setError] = useState<string | null>(null)
  const [message, setMessage] = useState<string | null>(null)

  useEffect(() => {
    if (!message) return
    const timer = window.setTimeout(() => setMessage(null), 4000)
    return () => window.clearTimeout(timer)
  }, [message])

  useEffect(() => {
    const timers = receipts.map((receipt) => setTimeout(() => {
      setReceipts((current) => current.filter((item) => item.token !== receipt.token))
    }, Math.max(0, receipt.expiresAt - Date.now())))
    return () => timers.forEach(clearTimeout)
  }, [receipts])

  async function remove(id: string, title: string) {
    setError(null)
    try {
      const receipt = await deleteProject(id, title)
      setReceipts((current) => [...current, receipt])
      setMessage('Project deleted')
      onChange()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not delete project')
    }
  }

  async function undo(receipt: DeleteReceipt) {
    setError(null)
    try {
      await undoProjectDelete(receipt)
      setReceipts((current) => current.filter((item) => item.token !== receipt.token))
      setMessage('Project restored')
      onChange()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not restore project')
    }
  }

  return { receipts, error, message, remove, undo }
}

export function ProjectDeleteButton({ id, title, remove }: {
  id: string; title: string; remove: (id: string, title: string) => Promise<void>
}) {
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  if (!confirming) return <button type="button" className="btn-secondary px-3 text-pink-text" aria-label={`Delete ${title}`} title="Delete project" onClick={() => setConfirming(true)}><Trash2 size={16} aria-hidden /></button>
  return <span className="flex flex-wrap items-center gap-2">
    <span className="text-sm font-bold">Delete {title}?</span>{' '}
    <button type="button" className="btn-secondary text-pink-text" disabled={busy} onClick={async () => {
      setBusy(true)
      await remove(id, title)
      setBusy(false)
      setConfirming(false)
    }}>Confirm delete</button>{' '}
    <button type="button" className="btn-secondary" disabled={busy} onClick={() => setConfirming(false)}>Cancel</button>
  </span>
}

export function ProjectDeleteNotices({ receipts, error, undo }: {
  receipts: DeleteReceipt[]; error: string | null; undo: (receipt: DeleteReceipt) => Promise<void>
}) {
  return <div aria-live="polite">
    {error && <p role="alert" className="rounded-btn bg-pink-tint p-3 font-semibold text-pink-text">{error}</p>}
    {receipts.map((receipt) => <p key={receipt.token} className="mt-2 flex items-center justify-between gap-3 rounded-btn bg-ink px-4 py-2 text-white">
      Deleted {receipt.title}.{' '}
      <button type="button" className="rounded-btn bg-white px-3 py-2 font-bold text-ink" onClick={() => void undo(receipt)}>Undo</button>
    </p>)}
  </div>
}
