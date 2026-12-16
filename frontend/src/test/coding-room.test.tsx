import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import bank from '../../../backend/app/coding/problems.json'
import PracticePanel from '../components/PracticePanel'
import type { Problem } from '../coding/types'

const problem = (bank as unknown as Problem[]).find(item => item.id === 'pair-to-target') as Problem
const runs: { language: string; indices: number[] }[] = []

// jsdom has no Web Workers or WebAssembly; the real runner is covered by the harness and e2e tests.
vi.mock('../coding/runner', async importOriginal => {
  const actual = await importOriginal<typeof import('../coding/runner')>()
  class FakeRunner {
    isPythonReady = true
    async loadPython() { return null }
    async run(language: string, _code: string, item: Problem, indices: number[]) {
      runs.push({ language, indices })
      return actual.grade(item, indices.map(index => ({ index, actual: index === 3 ? [9, 9] : item.tests[index].expected })), 'debug line')
    }
    dispose() {}
  }
  return { ...actual, CodeRunner: FakeRunner }
})

const session = {
  id: 'code-1', role: 'Backend developer', mode: 'coding', difficulty: 'easy', status: 'active', version: 1,
  started_at: new Date().toISOString(), duration_seconds: 1800, question_budget: 2,
  turns: [{ id: 't-1', sequence: 1, question: problem.title, answer: null, topic: problem.topic, difficulty: 'easy', problem }],
}

beforeEach(() => { runs.length = 0; localStorage.clear() })
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

describe('coding round', () => {
  it('shows the problem, runs examples, reveals hints and submits results with the follow-up answer', async () => {
    let sent: Record<string, unknown> | null = null
    vi.stubGlobal('fetch', vi.fn(async (input: string, init?: RequestInit) => {
      const path = new URL(input).pathname
      let body: object = { items: [], total: 0 }
      if (path.endsWith('/interviews/code-1')) body = session
      if (path.endsWith('/interviews/code-1/coding-submissions')) {
        sent = JSON.parse(init?.body as string)
        body = { ...session, version: 2, status: 'completed' }
      }
      return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } })
    }))
    render(<PracticePanel token="t" initialSessionId="code-1" />)

    expect(await screen.findByRole('heading', { name: 'Pair to target' })).toBeInTheDocument()
    expect(screen.getByText('Problem 1 of 2')).toBeInTheDocument()
    expect(screen.getByText('nums = [2,7,11,15], target = 9')).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Python solution' })).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Run examples/ }))
    expect(await screen.findByText('2/2 examples passed')).toBeInTheDocument()
    expect(runs[0]).toEqual({ language: 'python', indices: [0, 1] })

    fireEvent.click(screen.getByRole('button', { name: /Show hint 1 of 3/ }))
    expect(screen.getByText(problem.hints[0])).toBeInTheDocument()
    fireEvent.change(screen.getByRole('textbox', { name: 'Your approach' }), { target: { value: 'Hash map of seen values' } })

    fireEvent.click(screen.getByRole('button', { name: 'Submit' }))
    expect(await screen.findByText(`${problem.tests.length - 1}/${problem.tests.length} tests passed`)).toBeInTheDocument()
    expect(screen.getByText('Hidden test 4: failed')).toBeInTheDocument()
    const followUp = screen.getByRole('textbox', { name: 'Your answer about complexity' })
    await waitFor(() => expect(followUp).toHaveFocus())
    fireEvent.change(followUp, { target: { value: 'O(n) time, O(n) space' } })
    fireEvent.click(screen.getByRole('button', { name: /Submit and go to next problem/ }))

    await waitFor(() => expect(sent).not.toBeNull())
    expect(sent).toMatchObject({
      expected_version: 1, language: 'python', approach: 'Hash map of seen values', complexity_answer: 'O(n) time, O(n) space', hints_used: 1,
      results: { passed: problem.tests.length - 1, total: problem.tests.length },
    })
    expect((sent as unknown as { results: { cases: unknown[] } }).results.cases).toHaveLength(problem.tests.length)
  })

  it('switches language with matching starter code and remembers the choice', async () => {
    vi.stubGlobal('fetch', vi.fn(async (input: string) => {
      const path = new URL(input).pathname
      const body = path.endsWith('/interviews/code-1') ? session : { items: [], total: 0 }
      return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } })
    }))
    render(<PracticePanel token="t" initialSessionId="code-1" />)
    await screen.findByRole('heading', { name: 'Pair to target' })
    fireEvent.change(screen.getByRole('combobox', { name: 'Language' }), { target: { value: 'javascript' } })
    expect(screen.getByRole('textbox', { name: 'JavaScript solution' })).toHaveTextContent('function pairToTarget(nums, target) {')
    expect(localStorage.getItem('dryrun:coding-language')).toBe('javascript')
    expect(screen.getByText('nums = [2,7,11,15], target = 9')).toBeInTheDocument()
  })
})
