export interface LocalProfile {
  name: string
  email: string
}

export const PROFILE_KEY = 'agentforge.localProfile'

export function validEmail(email: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())
}

export function validateProfile(name: string, email: string): string | null {
  if (!name.trim()) return 'Enter your name.'
  if (!validEmail(email)) return 'Enter a valid email address.'
  return null
}

export function readProfile(): LocalProfile | null {
  try {
    const raw = window.localStorage.getItem(PROFILE_KEY)
    if (!raw) return null
    const value: unknown = JSON.parse(raw)
    if (!value || typeof value !== 'object') return null
    const { name, email } = value as Record<string, unknown>
    if (typeof name !== 'string' || typeof email !== 'string' || validateProfile(name, email)) return null
    return { name: name.trim(), email: email.trim() }
  } catch {
    return null
  }
}

export function saveProfile(name: string, email: string): boolean {
  if (validateProfile(name, email)) return false
  try {
    // Only these two fields ever enter storage.
    window.localStorage.setItem(PROFILE_KEY, JSON.stringify({ name: name.trim(), email: email.trim() }))
    return true
  } catch {
    return false
  }
}

export function passwordRules(password: string): boolean[] {
  return [password.length >= 8, /[A-Z]/.test(password), /[0-9]/.test(password), /[^\w\s]/.test(password)]
}
