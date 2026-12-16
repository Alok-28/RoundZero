import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import ProgressPanel from '../components/ProgressPanel'

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

describe('progress and coach panel', () => {
  it('shows an honest empty state when no answer is scored', async () => {
    vi.stubGlobal('fetch', vi.fn(async (input: string) => new Response(JSON.stringify(
      input.includes('/coach/plan')
        ? { status: 'empty', recommendation: 'Finish an interview and open its report.', tasks: [], assessed_answers: 0 }
        : { overall_average: null, assessed_answers: 0, skills: [], recurring_gaps: [] },
    ), { status: 200, headers: { 'Content-Type': 'application/json' } })))
    render(<ProgressPanel token="test-token" />)
    expect(await screen.findByText(/No scored answers yet/)).toBeInTheDocument()
    expect(screen.getByText(/Finish an interview and open its report\./)).toBeInTheDocument()
    expect(screen.queryByText(/100/)).not.toBeInTheDocument()
  })

  it('shows skill history, repeated gaps and a concrete task', async () => {
    vi.stubGlobal('fetch', vi.fn(async (input: string) => new Response(JSON.stringify(
      input.includes('/coach/plan')
        ? { status: 'ready', assessed_answers: 2, recommendation: 'Next session: focus on SQL.', tasks: [{ skill: 'SQL', concept: 'Query plan', action: 'Review query plans and explain one example.', source_title: 'PostgreSQL indexes', source_url: 'https://www.postgresql.org/docs/current/indexes.html' }] }
        : { overall_average: 70, assessed_answers: 2, skills: [{ skill: 'SQL', average_score: 70, sample_count: 2, history: [{ session_id: 'one', score: 60, sample_count: 1, created_at: '2026-12-14T10:00:00Z' }, { session_id: 'two', score: 80, sample_count: 1, created_at: '2026-12-15T10:00:00Z' }] }], recurring_gaps: [{ concept: 'Query plan', session_count: 2 }] },
    ), { status: 200, headers: { 'Content-Type': 'application/json' } })))
    render(<ProgressPanel token="test-token" />)
    expect(await screen.findByText('SQL: 70.0 / 100')).toBeInTheDocument()
    expect(screen.getByText('Query plan · 2 sessions')).toBeInTheDocument()
    expect(screen.getByText('Review query plans and explain one example.')).toBeInTheDocument()
  })
})
