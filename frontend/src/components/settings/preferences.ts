import type { BuildMode } from '../../types/project'

export interface Preferences {
  mode: BuildMode
  reduceMotion: boolean
}

export const PREFERENCES_KEY = 'agentforge.preferences'
const defaults: Preferences = { mode: 'quick', reduceMotion: false }

export function readPreferences(): Preferences {
  try {
    const raw = window.localStorage.getItem(PREFERENCES_KEY)
    if (!raw) return { ...defaults }
    const value: unknown = JSON.parse(raw)
    if (!value || typeof value !== 'object') return { ...defaults }
    const prefs = value as Record<string, unknown>
    return { mode: prefs.mode === 'deep' ? 'deep' : 'quick', reduceMotion: prefs.reduceMotion === true }
  } catch {
    return { ...defaults }
  }
}

export function applyReducedMotion(reduce: boolean): void {
  if (typeof document === 'undefined') return
  const root = document.documentElement
  if (!reduce) {
    root.removeAttribute('data-af-reduce-motion')
    return
  }
  root.setAttribute('data-af-reduce-motion', 'true')
  if (!document.getElementById('af-reduced-motion')) {
    const style = document.createElement('style')
    style.id = 'af-reduced-motion'
    style.textContent = 'html[data-af-reduce-motion="true"] *, html[data-af-reduce-motion="true"] *::before, html[data-af-reduce-motion="true"] *::after { animation-duration: 0.01ms !important; animation-iteration-count: 1 !important; transition-duration: 0.01ms !important; scroll-behavior: auto !important; }'
    document.head.appendChild(style)
  }
}

export function savePreferences(prefs: Preferences): boolean {
  try {
    window.localStorage.setItem(PREFERENCES_KEY, JSON.stringify({ mode: prefs.mode, reduceMotion: prefs.reduceMotion }))
  } catch {
    return false
  }
  applyReducedMotion(prefs.reduceMotion)
  return true
}

// Settings is imported by the application at startup, including on a direct page load.
if (typeof window !== 'undefined' && typeof document !== 'undefined') {
  applyReducedMotion(readPreferences().reduceMotion)
  window.addEventListener('storage', (event) => {
    if (event.key === PREFERENCES_KEY || event.key === null) applyReducedMotion(readPreferences().reduceMotion)
  })
}
