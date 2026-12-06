
// Owner: Azra
// Task: GA-08
// Line-based diff using Longest Common Subsequence.

export type DiffKind =
  | 'unchanged'
  | 'added'
  | 'removed'

export interface DiffLine {
  kind: DiffKind
  text: string
  oldLine: number | null
  newLine: number | null
}

export function computeDiff(
  previous: string,
  current: string
): DiffLine[] {

  const oldLines = previous === ''
    ? []
    : previous.replace(/\r\n/g, '\n').split('\n')

  const newLines = current === ''
    ? []
    : current.replace(/\r\n/g, '\n').split('\n')

  const m = oldLines.length
  const n = newLines.length

  const dp = Array.from(
    { length: m + 1 },
    () => new Uint32Array(n + 1)
  )

  // Calculate the longest common subsequence.

  for (let i = m - 1; i >= 0; i--) {

    for (let j = n - 1; j >= 0; j--) {

      if (oldLines[i] === newLines[j]) {

        dp[i][j] = dp[i + 1][j + 1] + 1

      } else {

        dp[i][j] = Math.max(
          dp[i + 1][j],
          dp[i][j + 1]
        )

      }
    }
  }

  const result: DiffLine[] = []

  let i = 0
  let j = 0

  // Reconstruct unchanged, added and removed lines.

  while (i < m && j < n) {

    if (oldLines[i] === newLines[j]) {

      result.push({
        kind: 'unchanged',
        text: newLines[j],
        oldLine: i + 1,
        newLine: j + 1,
      })

      i++
      j++

    } else if (dp[i + 1][j] >= dp[i][j + 1]) {

      result.push({
        kind: 'removed',
        text: oldLines[i],
        oldLine: i + 1,
        newLine: null,
      })

      i++

    } else {

      result.push({
        kind: 'added',
        text: newLines[j],
        oldLine: null,
        newLine: j + 1,
      })

      j++

    }
  }

  while (i < m) {

    result.push({
      kind: 'removed',
      text: oldLines[i],
      oldLine: i + 1,
      newLine: null,
    })

    i++
  }

  while (j < n) {

    result.push({
      kind: 'added',
      text: newLines[j],
      oldLine: null,
      newLine: j + 1,
    })

    j++
  }

  return result
}
