// Turns a graph node into the text of the inspector panel. Owner: Nisa (FS-03).
import type { GraphNode } from '../../types/project'

export interface NodeExplanation { kind: string; title: string; rows: { k: string; v: string }[]; means: string }

const KIND: Record<GraphNode['kind'], string> = {
  request: 'Your request', agent: 'Agent', story: 'User story', file: 'Code file',
  test: 'Test', run: 'Test run', review: 'Review',
}

export function explainNode(n: GraphNode): NodeExplanation {
  const base = { kind: KIND[n.kind], title: n.label }

  switch (n.kind) {
    case 'request':
      return { ...base, rows: [], means: 'What you asked for. Every story, file and test in the graph comes from this request.' }

    case 'story': {
      const criteria = (n.data.criteria as unknown[] | undefined) ?? []
      const means =
        n.status === 'passed' ? 'Every acceptance criterion of this story is checked by a test that passed in the last real run.'
        : n.status === 'failing' ? 'At least one test for this story failed in the last real run.'
        : n.status === 'untested' ? 'At least one criterion of this story has no test yet.'
        : 'The tests for this story have not run yet.'
      return { ...base, rows: [{ k: 'Id', v: n.id }, { k: 'Criteria', v: String(criteria.length) }, { k: 'Status', v: n.status ?? 'not run' }], means }
    }

    case 'file':
      return { ...base, rows: [{ k: 'Purpose', v: String(n.data.purpose ?? '–') }],
        means: 'A file the Architect planned and the Developer wrote. The lines show which stories it builds.' }

    case 'test': {
      const criteria = (n.data.criteria as string[] | undefined) ?? []
      const means =
        n.status === 'passed' ? 'pytest ran this test in the sandbox and it passed.'
        : n.status === 'failed' || n.status === 'error' ? 'pytest ran this test and it did not pass. Its output goes back to the Developer in the next fix round.'
        : 'This test has not run yet.'
      return { ...base, rows: [{ k: 'Checks', v: criteria.join(', ') || '–' }, { k: 'Last result', v: n.status ?? 'not run' }], means }
    }

    case 'run': {
      const round = Number(n.data.round ?? 0)
      return { ...base, rows: [{ k: 'When', v: round === 0 ? 'First run' : `After fix round ${round}` }, { k: 'Result', v: n.status ?? '–' }],
        means: n.status === 'passed' ? 'Every test passed in this real pytest run.' : 'Some tests failed in this run, so the failing ones went back to the Developer if a fix round was left.' }
    }

    case 'review':
      return { ...base, rows: [{ k: 'Verdict', v: n.status ?? '–' }],
        means: n.status === 'approve' ? 'The Reviewer approved the final code. It can only approve when all tests pass.' : 'The Reviewer asked for changes to the code.' }

    default:
      return { ...base, rows: [], means: '' }
  }
}