import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import PracticePanel from '../components/PracticePanel'
import { apiRequest, SLOW_EVENT } from '../services/api'
import { resetServerConfigForTests } from '../services/serverConfig'

const findCurrentQuestion = async (text: string) => within(await screen.findByRole('region', { name: 'Current question' })).getByText(text)

vi.mock('../components/VoiceRecorder', () => ({ default: ({ cloud }: { cloud?: boolean }) => <p>Recorder ({cloud ? 'cloud' : 'local'})</p> }))
vi.mock('../components/QuestionAudioPlayer', () => ({ default: ({ serverVoice }: { serverVoice?: boolean }) => <p>Player ({serverVoice ? 'server' : 'browser'} voice)</p> }))

afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.useRealTimers(); resetServerConfigForTests() })

const active = { id: 's-1', role: 'Data analyst', mode: 'technical', difficulty: 'adaptive', status: 'active', version: 1, turns: [{ id: 'q1', sequence: 1, question: 'Explain SQL joins', answer: null, topic: 'SQL', difficulty: 'medium' }] }

function serve(config: object, onCreate?: (body: Record<string, unknown>) => void) {
  vi.stubGlobal('fetch', vi.fn(async (input: string, init?: RequestInit) => {
    const path = new URL(input).pathname
    let body: object = { items: [], total: 0 }
    if (path.endsWith('/config')) body = config
    if (path.endsWith('/interviews') && init?.method === 'POST') { onCreate?.(JSON.parse(init.body as string)); body = { ...active, status: 'created', version: 0, turns: [] } }
    if (path.endsWith('/start')) body = active
    return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } })
  }))
}

describe('cloud deployment mode', () => {
  it('requires and sends explicit consent before a cloud interview starts', async () => {
    let created: Record<string, unknown> | null = null
    serve({ cloud_model: true, model_provider: 'groq', speech_to_text: 'cloud', server_voice: false, retrieval: 'keyword' }, body => { created = body })
    render(<PracticePanel token="t" targetRole="Data analyst" />)

    const consent = await screen.findByRole('checkbox', { name: /sent to Groq/i })
    const start = screen.getByRole('button', { name: 'Start interview' })
    expect(start).toBeDisabled()
    fireEvent.click(consent)
    expect(start).toBeEnabled()
    fireEvent.click(start)

    await waitFor(() => expect(created).toMatchObject({ allow_cloud_processing: true }))
    expect(await screen.findByText('Recorder (cloud)')).toBeInTheDocument()
    expect(screen.getByText('Player (browser voice)')).toBeInTheDocument()
  })

  it('shows no consent box and keeps local voice on a local server', async () => {
    serve({ cloud_model: false, model_provider: 'local', speech_to_text: 'local', server_voice: true, retrieval: 'embeddings' })
    render(<PracticePanel token="t" targetRole="Data analyst" />)
    await screen.findByRole('button', { name: 'Start interview' })
    await waitFor(() => expect(screen.queryByRole('checkbox')).not.toBeInTheDocument())
    expect(screen.getByRole('button', { name: 'Start interview' })).toBeEnabled()
  })

  it('hides recording when the server has no speech-to-text', async () => {
    serve({ cloud_model: true, model_provider: 'groq', speech_to_text: 'off', server_voice: false, retrieval: 'off' })
    render(<PracticePanel token="t" targetRole="Data analyst" />)
    fireEvent.click(await screen.findByRole('checkbox', { name: /sent to Groq/i }))
    fireEvent.click(screen.getByRole('button', { name: 'Start interview' }))
    expect(await findCurrentQuestion('Explain SQL joins')).toBeInTheDocument()
    expect(screen.queryByText(/Recorder/)).not.toBeInTheDocument()
  })
})

describe('slow first request', () => {
  it('announces a request that waits longer than 8 seconds and clears it after', async () => {
    vi.useFakeTimers()
    const counts: number[] = []
    const listener = (event: Event) => counts.push((event as CustomEvent<{ slow: number }>).detail.slow)
    window.addEventListener(SLOW_EVENT, listener)
    let release: (value: Response) => void = () => {}
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(resolve => { release = resolve })))
    const pending = apiRequest<{ ok: boolean }>('/profile', 't')
    await vi.advanceTimersByTimeAsync(8_100)
    release(new Response(JSON.stringify({ ok: true }), { status: 200 }))
    await expect(pending).resolves.toEqual({ ok: true })
    expect(counts).toEqual([1, 0])
    window.removeEventListener(SLOW_EVENT, listener)
  })
})
