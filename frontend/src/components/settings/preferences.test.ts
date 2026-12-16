import { afterEach, describe, expect, it, vi } from 'vitest'
import { PREFERENCES_KEY, applyReducedMotion, readPreferences, savePreferences } from './preferences'
import { parseHealth } from './SettingsControls'

afterEach(() => vi.unstubAllGlobals())

describe('preferences', () => {
  it('persists mode and motion and handles corrupt storage', () => {
    const values = new Map<string, string>()
    vi.stubGlobal('window', { localStorage: {
      getItem: (key: string) => values.get(key) ?? null,
      setItem: (key: string, value: string) => values.set(key, value),
    } })
    expect(readPreferences()).toEqual({ mode: 'quick', reduceMotion: false })
    expect(savePreferences({ mode: 'deep', reduceMotion: true })).toBe(true)
    expect(readPreferences()).toEqual({ mode: 'deep', reduceMotion: true })
    values.set(PREFERENCES_KEY, '{')
    expect(readPreferences()).toEqual({ mode: 'quick', reduceMotion: false })
    vi.stubGlobal('window', { get localStorage() { throw new Error('blocked') } })
    expect(readPreferences()).toEqual({ mode: 'quick', reduceMotion: false })
    expect(savePreferences({ mode: 'deep', reduceMotion: true })).toBe(false)
  })
  it('applies and removes the global motion flag', () => {
    const attrs = new Map<string, string>()
    const styles: Array<{ id: string; textContent: string }> = []
    vi.stubGlobal('document', {
      documentElement: {
        setAttribute: (key: string, value: string) => attrs.set(key, value),
        removeAttribute: (key: string) => attrs.delete(key),
      },
      getElementById: () => styles[0] ?? null,
      createElement: () => ({ id: '', textContent: '' }),
      head: { appendChild: (style: { id: string; textContent: string }) => styles.push(style) },
    })
    applyReducedMotion(true)
    applyReducedMotion(true)
    expect(attrs.get('data-af-reduce-motion')).toBe('true')
    expect(styles).toHaveLength(1)
    expect(styles[0].textContent).toContain('animation-duration')
    applyReducedMotion(false)
    expect(attrs.has('data-af-reduce-motion')).toBe(false)
  })
})

describe('health response', () => {
  it('uses real values and reports missing or invalid fields as unknown', () => {
    expect(parseHealth({ status: 'ok', mode: 'offline', llm_configured: false })).toEqual({ status: 'ok', mode: 'offline', llmConfigured: false })
    expect(parseHealth({ status: 1, mode: 'other', llm_configured: 'yes' })).toEqual({ status: null, mode: null, llmConfigured: null })
    expect(parseHealth(null)).toEqual({ status: null, mode: null, llmConfigured: null })
  })
})
