import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiRequest, BUSY_EVENT, SESSION_EXPIRED_EVENT } from '../services/api'

afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals() })

describe('apiRequest resilience', () => {
  it('retries a busy 503 that carries Retry-After, then succeeds', async () => {
    vi.useFakeTimers()
    const busyStates: boolean[] = []
    const onBusy = (event: Event) => busyStates.push((event as CustomEvent<{ busy: boolean }>).detail.busy)
    window.addEventListener(BUSY_EVENT, onBusy)
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ detail: 'Inference is busy' }), { status: 503, headers: { 'Retry-After': '2' } }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ ok: true }), { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)

    const pending = apiRequest<{ ok: boolean }>('/interviews/1/start', 't', { method: 'POST' })
    await vi.advanceTimersByTimeAsync(2_000)
    await expect(pending).resolves.toEqual({ ok: true })
    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(busyStates).toEqual([true, false])
    window.removeEventListener(BUSY_EVENT, onBusy)
  })

  it('does not retry a 503 failure without Retry-After', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'Could not generate a question' }), { status: 503 }))
    vi.stubGlobal('fetch', fetchMock)
    await expect(apiRequest('/interviews/1/start', 't', { method: 'POST' })).rejects.toThrow('Could not generate a question')
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('announces an expired sign-in on 401', async () => {
    const expired = vi.fn()
    window.addEventListener(SESSION_EXPIRED_EVENT, expired)
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'Invalid session' }), { status: 401 })))
    const error = await apiRequest('/profile', 't').catch(value => value)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(401)
    expect(expired).toHaveBeenCalledTimes(1)
    window.removeEventListener(SESSION_EXPIRED_EVENT, expired)
  })
})
