// Always tells the user whether results are live or from the offline demo (Responsible AI rule).
// Checked again every 15 s and when the window gets focus, so it follows a backend that is
// started, stopped or switched between live and offline (FS-10, known issue #1).
import { useEffect, useState } from 'react'
import { api } from '../../services/api'

const EVERY_MS = 15_000

export function ModeBadge() {
  const [mode, setMode] = useState<'live' | 'offline' | 'down' | null>(null)
  useEffect(() => {
    let alive = true
    const check = () => {
      if (document.visibilityState === 'hidden') return
      api.health().then((h) => { if (alive) setMode(h.mode) }).catch(() => { if (alive) setMode('down') })
    }
    check()
    const timer = window.setInterval(check, EVERY_MS)
    window.addEventListener('focus', check)
    return () => { alive = false; window.clearInterval(timer); window.removeEventListener('focus', check) }
  }, [])
  if (!mode) return null
  const look = { live: 'bg-mint-tint text-mint-text', offline: 'bg-lemon-tint text-lemon-text', down: 'bg-pink-tint text-pink-text' }[mode]
  const text = { live: 'Live run', offline: 'Offline demo · fixed data', down: 'Backend not reachable' }[mode]
  return <span className={`tag ${look}`} role="status" title={mode === 'down' ? 'Start it from the repo root: uvicorn backend.main:app --reload --port 8000' : undefined}>● {text}</span>
}
