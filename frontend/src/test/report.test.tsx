import { act, cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import ReportPanel from '../components/ReportPanel'

afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.useRealTimers() })

describe('coaching report', () => {
  it('shows evidence, study actions and validated source links from the API', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({
      session_id: 'session-1', status: 'ready', overall_score: 72.5, sample_count: 1,
      summary: 'One answer assessed.', questions: [{
        turn_id: 'turn-1', sequence: 1, question: 'How would you inspect SQL?', topic: 'SQL', score: 72.5,
        scores: { accuracy: 4, relevance: 3, completeness: 4, clarity: 3 },
        evidence_quotes: ['inspect the query plan'], strengths: ['Uses evidence'],
        missing_concepts: ['Compare timing'], feedback: 'Add a baseline comparison.',
        suggested_answer: 'Inspect EXPLAIN ANALYZE and compare timings.', uncertainty: null,
        sources: [{ id: 'source-1', title: 'PostgreSQL indexes', url: 'https://www.postgresql.org/docs/current/indexes.html' }],
      }],
    }), { status: 200, headers: { 'Content-Type': 'application/json' } })))
    render(<ReportPanel sessionId="session-1" token="test-token" />)
    expect(await screen.findByText('72.5 / 100')).toBeInTheDocument()
    expect(screen.getByText(/inspect the query plan/)).toBeInTheDocument()
    expect(screen.getByText(/Compare timing/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'PostgreSQL indexes' })).toHaveAttribute('href', 'https://www.postgresql.org/docs/current/indexes.html')
  })

  it('re-checks a pending report automatically until it is ready', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const ready = { session_id: 's', status: 'ready', overall_score: 80, sample_count: 1, summary: 'Done.', questions: [] }
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ ...ready, status: 'pending', overall_score: null }), { status: 200 }))
      .mockResolvedValue(new Response(JSON.stringify(ready), { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)
    render(<ReportPanel sessionId="s" token="t" />)
    expect(await screen.findByText('Report is being prepared.')).toBeInTheDocument()
    await act(async () => { await vi.advanceTimersByTimeAsync(2_100) })
    expect(await screen.findByText('80.0 / 100')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })
})
