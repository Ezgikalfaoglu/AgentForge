import { describe, expect, it } from 'vitest'
import type { StoryTrace, TestRun } from '../../types/project'
import {
  bareName, combine, criteriaOf, fileRows, litBy, litFor, mapData, matches, outcomesOf, sortForReading,
  statusInRun, testResult, traceInRun, visibleCriteria, whyFailing,
} from './traceModel'

// Real backend output of the offline demo (to-do API): GET /traceability, GET /tests, and the statuses the
// backend's own build_traceability() gives for each run (R1 before the fix round, R2 after it).
const DEMO = {"trace":[{"story_id":"US-1","story":"As a user, I want to add a to-do item with a title, so that I can remember a task.","status":"passed","criteria":[{"criterion_id":"US-1.1","story_id":"US-1","text":"POST /todos with a title returns 201 and the new item","tests":["test_add_returns_201_and_item"],"files":["models.py","storage.py","todo_api.py"],"status":"passed"},{"criterion_id":"US-1.2","story_id":"US-1","text":"A new item is not done","tests":["test_add_returns_201_and_item"],"files":["models.py","storage.py","todo_api.py"],"status":"passed"}]},{"story_id":"US-2","story":"As a user, I want to see all my to-do items, so that I know what is left.","status":"passed","criteria":[{"criterion_id":"US-2.1","story_id":"US-2","text":"GET /todos returns all items","tests":["test_list_returns_added_items"],"files":["storage.py","todo_api.py"],"status":"passed"},{"criterion_id":"US-2.2","story_id":"US-2","text":"The list is empty at the start","tests":["test_list_is_empty_at_start"],"files":["storage.py","todo_api.py"],"status":"passed"}]},{"story_id":"US-3","story":"As a user, I want to delete an item, so that my list stays clean.","status":"passed","criteria":[{"criterion_id":"US-3.1","story_id":"US-3","text":"DELETE /todos/{id} returns 204 and removes the item","tests":["test_delete_removes_item"],"files":["storage.py","todo_api.py"],"status":"passed"}]},{"story_id":"US-4","story":"As a user, I want a clear error when I delete an item that does not exist.","status":"passed","criteria":[{"criterion_id":"US-4.1","story_id":"US-4","text":"DELETE /todos/{id} for an unknown id returns 404","tests":["test_delete_unknown_id_returns_404"],"files":["todo_api.py"],"status":"passed"}]},{"story_id":"US-5","story":"As a user, I want empty titles to be rejected, so that the list has no blank items.","status":"passed","criteria":[{"criterion_id":"US-5.1","story_id":"US-5","text":"POST /todos with an empty title returns 422","tests":["test_empty_title_is_rejected"],"files":["models.py","todo_api.py"],"status":"passed"}]}],"runs":[{"id":"R1","round":0,"passed":4,"failed":2,"errors":0,"ok":false,"results":[{"name":"test_add_returns_201_and_item","outcome":"passed","message":null},{"name":"test_list_is_empty_at_start","outcome":"passed","message":null},{"name":"test_list_returns_added_items","outcome":"passed","message":null},{"name":"test_delete_removes_item","outcome":"passed","message":null},{"name":"test_delete_unknown_id_returns_404","outcome":"failed","message":"AssertionError: assert 204 == 404\n +  where 204 = <Response [204 No Content]>.status_code\n +    where <Response [204 No Content]> = delete('/todos/999')\n +      where delete = <starlette.testclient.TestClient object at 0x7f1b812ee3c0>.delete"},{"name":"test_empty_title_is_rejected","outcome":"failed","message":"AssertionError: assert 201 == 422\n +  where 201 = <Response [201 Created]>.status_code\n +    where <Response [201 Created]> = post('/todos', json={'title': ''})\n +      where post = <starlette.testclient.TestClient object at 0x7f1b812ee3c0>.post"}]},{"id":"R2","round":1,"passed":6,"failed":0,"errors":0,"ok":true,"results":[{"name":"test_add_returns_201_and_item","outcome":"passed","message":null},{"name":"test_list_is_empty_at_start","outcome":"passed","message":null},{"name":"test_list_returns_added_items","outcome":"passed","message":null},{"name":"test_delete_removes_item","outcome":"passed","message":null},{"name":"test_delete_unknown_id_returns_404","outcome":"passed","message":null},{"name":"test_empty_title_is_rejected","outcome":"passed","message":null}]}],"expected":{"R1":{"US-1.1":"passed","US-1.2":"passed","US-2.1":"passed","US-2.2":"passed","US-3.1":"passed","US-4.1":"failing","US-5.1":"failing"},"R2":{"US-1.1":"passed","US-1.2":"passed","US-2.1":"passed","US-2.2":"passed","US-3.1":"passed","US-4.1":"passed","US-5.1":"passed"}}} as unknown as { trace: StoryTrace[]; runs: TestRun[]; expected: Record<string, Record<string, string>> }

const [R1, R2] = DEMO.runs
const status = (trace: StoryTrace[]) => Object.fromEntries(criteriaOf(trace).map((c) => [c.criterion_id, c.status]))

describe('FS-06 statuses per test run', () => {
  it('gives the same criterion statuses as the backend, for every run', () => {
    for (const run of DEMO.runs) expect(status(traceInRun(DEMO.trace, run))).toEqual(DEMO.expected[run.id])
  })

  it('R1 shows the two bugs the agents fixed; R2 shows them passed', () => {
    const r1 = status(traceInRun(DEMO.trace, R1))
    expect(r1['US-4.1']).toBe('failing')
    expect(r1['US-5.1']).toBe('failing')
    expect(Object.values(status(traceInRun(DEMO.trace, R2))).every((s) => s === 'passed')).toBe(true)
  })

  it('a story is failing when one of its criteria fails', () => {
    const story = traceInRun(DEMO.trace, R1).find((s) => s.story_id === 'US-4')!
    expect(story.status).toBe('failing')
  })

  it('keeps the backend statuses when there is no run', () => {
    expect(traceInRun(DEMO.trace, undefined)).toBe(DEMO.trace)
  })

  it('follows the backend rules for each case', () => {
    const outcomes = new Map([['a', 'passed'], ['b', 'failed'], ['c', 'error'], ['d', 'skipped']] as const)
    expect(statusInRun([], outcomes)).toBe('untested')
    expect(statusInRun(['a'], null)).toBe('not_run')
    expect(statusInRun(['a', 'd'], outcomes)).toBe('passed')
    expect(statusInRun(['a', 'b'], outcomes)).toBe('failing')
    expect(statusInRun(['c'], outcomes)).toBe('failing')
    expect(statusInRun(['missing'], outcomes)).toBe('failing') // did not run at all
    expect(combine(['passed', 'untested', 'failing'])).toBe('failing')
    expect(combine(['passed', 'not_run'])).toBe('not_run')
    expect(combine([])).toBe('not_run')
  })

  it('counts a parametrized test by its worst case', () => {
    const run = { ...R2, results: [
      { name: 'tests/test_x.py::test_p[1]', outcome: 'passed' },
      { name: 'tests/test_x.py::test_p[2]', outcome: 'failed', message: 'boom' },
    ] } as TestRun
    expect(bareName('tests/test_x.py::test_p[2]')).toBe('test_p')
    expect(outcomesOf(run)!.get('test_p')).toBe('failed')
  })
})

describe('FS-06 why failing', () => {
  it('gives the failing test and pytest\'s real message', () => {
    const c = criteriaOf(traceInRun(DEMO.trace, R1)).find((x) => x.criterion_id === 'US-4.1')!
    const why = whyFailing(c, R1)
    expect(why).toHaveLength(1)
    expect(why[0].test).toBe('test_delete_unknown_id_returns_404')
    expect(why[0].outcome).toBe('failed')
    expect(why[0].message).toContain('204 == 404')
  })

  it('is empty for a passing criterion and says "missing" for a test that did not run', () => {
    const c = criteriaOf(DEMO.trace).find((x) => x.criterion_id === 'US-1.1')!
    expect(whyFailing(c, R2)).toEqual([])
    expect(whyFailing({ ...c, tests: ['test_never_ran'] }, R2)).toEqual([{ test: 'test_never_ran', outcome: 'missing', message: null }])
  })

  it('reads one test result, or null when the test did not run', () => {
    expect(testResult('test_empty_title_is_rejected', R1)?.outcome).toBe('failed')
    expect(testResult('test_empty_title_is_rejected', R2)?.outcome).toBe('passed')
    expect(testResult('test_never_ran', R2)).toBeNull()
    expect(testResult('test_empty_title_is_rejected', undefined)).toBeNull()
  })
})

describe('FS-06 map, highlight, search and filters', () => {
  const all = criteriaOf(traceInRun(DEMO.trace, R1))

  it('picking a criterion lights exactly its tests and its files', () => {
    const c = all.find((x) => x.criterion_id === 'US-4.1')!
    expect([...litBy(c)].sort()).toEqual(['US-4.1', ...c.tests, ...c.files].sort())
    expect(litBy(undefined).size).toBe(0)
  })

  it('picking a test or a file lights what is linked to it', () => {
    const t = litFor({ kind: 'test', id: 'test_delete_unknown_id_returns_404' }, all)
    expect(t.has('US-4.1') && t.has('todo_api.py')).toBe(true)
    expect(t.has('US-1.1')).toBe(false)
    const f = litFor({ kind: 'file', id: 'models.py' }, all)
    const builtByModels = all.filter((c) => c.files.includes('models.py'))
    for (const c of builtByModels) { expect(f.has(c.criterion_id)).toBe(true); c.tests.forEach((x) => expect(f.has(x)).toBe(true)) }
    expect(litFor(null, all).size).toBe(0)
    expect(litFor({ kind: 'criterion', id: 'US-4.1' }, all)).toEqual(litBy(all.find((c) => c.criterion_id === 'US-4.1')))
  })

  it('builds the three columns and their lines without duplicates', () => {
    const m = mapData(all)
    expect(new Set(m.files).size).toBe(m.files.length)
    expect(new Set(m.tests).size).toBe(m.tests.length)
    for (const c of all) for (const t of c.tests) {
      expect(m.testCriterion.has(`${t}|${c.criterion_id}`)).toBe(true)
      for (const f of c.files) expect(m.fileTest.has(`${f}|${t}`)).toBe(true)
    }
  })

  it('searches criterion text, tests and files', () => {
    const c = all.find((x) => x.criterion_id === 'US-4.1')!
    expect(matches(c, '404')).toBe(true)
    expect(matches(c, 'TODO_API')).toBe(true)
    expect(matches(c, 'nothing like this')).toBe(false)
    expect(matches(c, '  ')).toBe(true)
  })

  it('filters by status and puts failing criteria first', () => {
    expect(visibleCriteria(all, '', new Set(['passed'])).map((c) => c.criterion_id)).toEqual(['US-4.1', 'US-5.1'])
    expect(sortForReading(all).slice(0, 2).map((c) => c.status)).toEqual(['failing', 'failing'])
    expect(sortForReading(all).map((c) => c.criterion_id).slice(2)).toEqual(['US-1.1', 'US-1.2', 'US-2.1', 'US-2.2', 'US-3.1'])
  })

  it('file list: every file with its criteria, tests and combined status', () => {
    const rows = fileRows(all)
    const api = rows.find((r) => r.file === 'todo_api.py')!
    expect(api.criteria.length).toBe(all.length) // the API file builds every story
    expect(api.status).toBe('failing')
    expect(rows.every((r) => new Set(r.tests).size === r.tests.length)).toBe(true)
  })
})
