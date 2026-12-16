import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import PracticePanel from '../components/PracticePanel'

const findCurrentQuestion = async (text: string) => within(await screen.findByRole('region', { name: 'Current question' })).getByText(text)

vi.mock('../components/VoiceRecorder', () => ({
  default: ({ onTranscript }: { onTranscript: (value: { text: string; session_version: number; question_id: string; duration_seconds: number }) => void }) =>
    <button type="button" onClick={() => onTranscript({ text: 'I use Python', session_version: 1, question_id: 'q-1', duration_seconds: 4 })}>Mock transcript</button>,
}))
vi.mock('../components/QuestionAudioPlayer', () => ({
  default: () => <button type="button">Mock question audio</button>,
}))

const created = { id: 'session-1', role: 'Backend developer', mode: 'technical', difficulty: 'adaptive', status: 'created', version: 0, turns: [] }
const active = { ...created, status: 'active', version: 1, turns: [{ id: 'q-1', sequence: 1, question: 'Explain SQL indexes', answer: null, topic: 'SQL', difficulty: 'medium' }] }

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

describe('practice transcript correction', () => {
  it('keeps transcription editable until the user submits it', async () => {
    let submittedAnswer: string | null = null
    vi.stubGlobal('fetch', vi.fn(async (input: string, init?: RequestInit) => {
      const path = new URL(input).pathname
      let body: object = { items: [], total: 0 }
      if (path.endsWith('/interviews') && init?.method === 'POST') body = created
      if (path.endsWith('/interviews/session-1/start')) body = active
      if (path.endsWith('/interviews/session-1/turns')) {
        submittedAnswer = JSON.parse(init?.body as string).answer
        body = { ...active, version: 2 }
      }
      return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } })
    }))
    render(<PracticePanel token="test-token" targetRole="Backend developer" />)

    fireEvent.click(screen.getByRole('button', { name: 'Start interview' }))
    await findCurrentQuestion('Explain SQL indexes')
    fireEvent.click(screen.getByRole('button', { name: 'Mock transcript' }))
    const editor = screen.getByRole('textbox', { name: /Your answer or corrected transcript/i })
    expect(editor).toHaveValue('I use Python')
    expect(submittedAnswer).toBeNull()

    fireEvent.change(editor, { target: { value: 'I use Python and SQL' } })
    fireEvent.click(screen.getByRole('button', { name: 'Submit answer' }))
    await waitFor(() => expect(submittedAnswer).toBe('I use Python and SQL'))
  })

  it('recovers a saved interview and finishes it from history', async () => {
    const saved = { ...active, started_at: new Date().toISOString(), duration_seconds: 300 }
    let finished = false
    vi.stubGlobal('fetch', vi.fn(async (input: string, init?: RequestInit) => {
      const path = new URL(input).pathname
      let body: object = { items: [saved], total: 1 }
      if (path.endsWith('/interviews/session-1')) body = saved
      if (path.endsWith('/interviews/session-1/finish') && init?.method === 'POST') {
        finished = true
        body = { ...saved, status: 'completed' }
      }
      return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } })
    }))
    render(<PracticePanel token="test-token" />)
    fireEvent.click(await screen.findByRole('button', { name: /Backend developer · technical · active/i }))
    expect(await findCurrentQuestion('Explain SQL indexes')).toBeInTheDocument()
    expect(screen.getByText(/Target time:/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Finish interview' }))
    await waitFor(() => expect(finished).toBe(true))
    expect(await screen.findByText(/Session complete/i)).toBeInTheDocument()
  })

  it('requires confirmation before deleting an interview', async () => {
    let deleted = false
    vi.stubGlobal('confirm', vi.fn(() => false))
    vi.stubGlobal('fetch', vi.fn(async (input: string, init?: RequestInit) => {
      const path = new URL(input).pathname
      if (init?.method === 'DELETE') { deleted = true; return new Response(null, { status: 204 }) }
      const body = path.endsWith('/interviews/session-1') ? active : { items: [active], total: 1 }
      return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } })
    }))
    render(<PracticePanel token="test-token" />)
    fireEvent.click(await screen.findByRole('button', { name: /Backend developer · technical · active/i }))
    await findCurrentQuestion('Explain SQL indexes')
    fireEvent.click(screen.getByRole('button', { name: 'Delete this interview and report' }))
    expect(deleted).toBe(false)
    expect(window.confirm).toHaveBeenCalledOnce()
  })
})
