import { afterEach, describe, expect, it, vi } from 'vitest'
import { PROFILE_KEY, passwordRules, readProfile, saveProfile, validEmail, validateProfile } from './localProfile'

afterEach(() => vi.unstubAllGlobals())

function storage() {
  const values = new Map<string, string>()
  vi.stubGlobal('window', { localStorage: {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value),
  } })
  return values
}

describe('local profiles', () => {
  it('validates fields and password strength', () => {
    expect(validEmail('bad')).toBe(false)
    expect(validEmail('melike@example.org')).toBe(true)
    expect(validateProfile('', 'a@b.org')).toBeTruthy()
    expect(validateProfile('Melike', 'bad')).toBeTruthy()
    expect(passwordRules('Abcdef1!')).toEqual([true, true, true, true])
  })
  it('persists only name and email and reads them back', () => {
    const values = storage()
    expect(saveProfile(' Melike ', ' m@example.org ')).toBe(true)
    expect(JSON.parse(values.get(PROFILE_KEY)!)).toEqual({ name: 'Melike', email: 'm@example.org' })
    expect(readProfile()).toEqual({ name: 'Melike', email: 'm@example.org' })
    values.set(PROFILE_KEY, JSON.stringify({ name: 'M', email: 'm@example.org', password: 'ignored' }))
    expect(readProfile()).toEqual({ name: 'M', email: 'm@example.org' })
  })
  it('handles corrupt and inaccessible storage', () => {
    const values = storage()
    values.set(PROFILE_KEY, '{')
    expect(readProfile()).toBeNull()
    values.set(PROFILE_KEY, JSON.stringify({ name: 7, email: 'bad' }))
    expect(readProfile()).toBeNull()
    vi.stubGlobal('window', { get localStorage() { throw new Error('blocked') } })
    expect(readProfile()).toBeNull()
    expect(saveProfile('M', 'm@example.org')).toBe(false)
  })
})
