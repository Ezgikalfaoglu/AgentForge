
import { describe, expect, it } from 'vitest'
import { computeDiff } from './codeDiff'

describe('GA-08 code diff', () => {

  it('keeps identical lines unchanged', () => {

    const diff = computeDiff(
      'a\nb\nc',
      'a\nb\nc'
    )

    expect(
      diff.every(line => line.kind === 'unchanged')
    ).toBe(true)

  })


  it('detects an inserted line', () => {

    const diff = computeDiff(
      'a\nc',
      'a\nb\nc'
    )

    expect(
      diff.filter(line => line.kind === 'added')
    ).toEqual([
      {
        kind: 'added',
        text: 'b',
        oldLine: null,
        newLine: 2,
      },
    ])

  })


  it('detects a removed line', () => {

    const diff = computeDiff(
      'a\nb\nc',
      'a\nc'
    )

    expect(
      diff.filter(line => line.kind === 'removed')
    ).toEqual([
      {
        kind: 'removed',
        text: 'b',
        oldLine: 2,
        newLine: null,
      },
    ])

  })


  it('detects a replaced line', () => {

    const diff = computeDiff(
      'title: str',
      'title: str = Field(min_length=1)'
    )

    expect(
      diff.map(line => line.kind)
    ).toEqual([
      'removed',
      'added',
    ])

  })


  it('does not mark shifted lines as changed', () => {

    const diff = computeDiff(
      'a\nb\nc',
      'new line\na\nb\nc'
    )

    expect(
      diff.filter(line => line.kind === 'added')
    ).toHaveLength(1)

    expect(
      diff.filter(line => line.kind === 'unchanged')
    ).toHaveLength(3)

  })


  it('handles a newly added file', () => {

    const diff = computeDiff(
      '',
      'import storage\napp = FastAPI()'
    )

    expect(diff).toHaveLength(2)

    expect(
      diff.every(line => line.kind === 'added')
    ).toBe(true)

  })


  it('handles a removed file', () => {

    const diff = computeDiff(
      'import storage',
      ''
    )

    expect(diff).toHaveLength(1)
    expect(diff[0].kind).toBe('removed')

  })


  it('handles empty source files', () => {

    expect(
      computeDiff('', '')
    ).toEqual([])

  })


  it('normalizes Windows line endings', () => {

    const diff = computeDiff(
      'a\r\nb',
      'a\nb'
    )

    expect(
      diff.every(line => line.kind === 'unchanged')
    ).toBe(true)

  })


  it('preserves previous and current line numbers', () => {

    const diff = computeDiff(
      'a\nb',
      'x\na\nb'
    )

    const line = diff.find(
      item => item.text === 'b'
    )

    expect(line?.oldLine).toBe(2)
    expect(line?.newLine).toBe(3)

  })

})
