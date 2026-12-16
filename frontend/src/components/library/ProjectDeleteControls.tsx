import { useEffect, useState } from 'react'
import { deleteProject, undoProjectDelete, type DeleteReceipt } from './projectDeletes'

// Keep this hook and the undo notice mounted at list level when a row disappears.
export function useProjectDeletion(onChange: () => void) {
  const [receipts, setReceipts] = useState<DeleteReceipt[]>([])
  const [error, setError] = useState<string | null>(null)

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
      onChange()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not restore project')
    }
  }

  return { receipts, error, remove, undo }
}

export function ProjectDeleteButton({ id, title, remove }: {
  id: string; title: string; remove: (id: string, title: string) => Promise<void>
}) {
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  if (!confirming) return <button type="button" onClick={() => setConfirming(true)}>Delete</button>
  return <span>
    <span>Delete {title}?</span>{' '}
    <button type="button" disabled={busy} onClick={async () => {
      setBusy(true)
      await remove(id, title)
      setBusy(false)
      setConfirming(false)
    }}>Confirm delete</button>{' '}
    <button type="button" disabled={busy} onClick={() => setConfirming(false)}>Cancel</button>
  </span>
}

export function ProjectDeleteNotices({ receipts, error, undo }: {
  receipts: DeleteReceipt[]; error: string | null; undo: (receipt: DeleteReceipt) => Promise<void>
}) {
  return <div aria-live="polite">
    {error && <p role="alert">{error}</p>}
    {receipts.map((receipt) => <p key={receipt.token}>
      Deleted {receipt.title}.{' '}
      <button type="button" onClick={() => void undo(receipt)}>Undo</button>
    </p>)}
  </div>
}
