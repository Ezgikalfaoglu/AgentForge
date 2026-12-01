// Always tells the user whether results are live or from the offline demo (Responsible AI rule).
import { useEffect, useState } from 'react'
import { api } from '../../services/api'

export function ModeBadge() {
  const [mode, setMode] = useState<'live' | 'offline' | 'down' | null>(null)
  useEffect(() => { api.health().then((h) => setMode(h.mode)).catch(() => setMode('down')) }, [])
  if (!mode) return null
  const look = { live: 'bg-mint-tint text-mint-text', offline: 'bg-lemon-tint text-lemon-text', down: 'bg-pink-tint text-pink-text' }[mode]
  const text = { live: 'Live research', offline: 'Offline demo · fixed data', down: 'Backend not reachable' }[mode]
  return <span className={`tag ${look}`}>● {text}</span>
}
