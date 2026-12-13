import { describe, expect, it } from 'vitest'
import { observatoryHref } from './Inspector'

describe('observatoryHref', () => {
  it('opens the project observatory with the call picked', () => {
    expect(observatoryHref('demo-1', 'exec-7')).toBe('/observatory/demo-1?call=exec-7')
  })
  it('escapes ids so the address stays valid', () => {
    expect(observatoryHref('a b', 'x&y=1')).toBe('/observatory/a%20b?call=x%26y%3D1')
  })
})
