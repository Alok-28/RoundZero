import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import PracticePanel from '../components/PracticePanel'

vi.mock('../components/VoiceRecorder', () => ({ default: () => null }))
vi.mock('../components/QuestionAudioPlayer', () => ({ default: () => null }))

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

describe('personalised interview setup', () => {
  it('sends the chosen resume and job description when creating a session', async () => {
    let createBody: Record<string, unknown> | null = null
    const onSessionChange = vi.fn()
    vi.stubGlobal('fetch', vi.fn(async (input: string, init?: RequestInit) => {
      const path = new URL(input).pathname
      let body: object = { items: [], total: 0 }
      if (path.endsWith('/resumes')) body = { items: [{ id: 'r-1', filename: 'asha-cv.pdf' }] }
      if (path.endsWith('/jobs')) body = { items: [{ id: 'j-1', title: 'Data analyst at Acme' }] }
      if (path.endsWith('/interviews') && init?.method === 'POST') {
        createBody = JSON.parse(init.body as string)
        body = { id: 's-1', role: 'Data analyst', mode: 'resume', difficulty: 'adaptive', status: 'created', version: 0, turns: [] }
      }
      if (path.endsWith('/start')) body = { id: 's-1', role: 'Data analyst', mode: 'resume', difficulty: 'adaptive', status: 'active', version: 1, turns: [] }
      return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } })
    }))
    render(<PracticePanel token="t" targetRole="Data analyst" onSessionChange={onSessionChange} />)

    await screen.findByRole('option', { name: 'asha-cv.pdf' })
    fireEvent.change(screen.getByRole('combobox', { name: 'Resume context' }), { target: { value: 'r-1' } })
    fireEvent.change(screen.getByRole('combobox', { name: 'Job description' }), { target: { value: 'j-1' } })
    fireEvent.click(screen.getByRole('button', { name: 'Start interview' }))

    await waitFor(() => expect(createBody).toMatchObject({ resume_id: 'r-1', jd_id: 'j-1', role: 'Data analyst' }))
    expect(onSessionChange).toHaveBeenCalledWith('s-1')
  })
})
