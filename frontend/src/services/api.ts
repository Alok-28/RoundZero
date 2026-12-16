export const apiBase = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? 'http://localhost:8000'

/** Fired when the API rejects the sign-in token, so the shell can ask the user to sign in again. */
export const SESSION_EXPIRED_EVENT = 'roundzero:session-expired'
/** Fired with `{ detail: { busy: boolean } }` while a request waits on busy local models. */
export const BUSY_EVENT = 'roundzero:busy'

/** Fired with `{ detail: { slow: number } }`: how many requests have been waiting longer than SLOW_AFTER_MS. */
export const SLOW_EVENT = 'roundzero:slow'
const SLOW_AFTER_MS = 8_000
let slowRequests = 0

function announceSlow(change: 1 | -1) {
  slowRequests = Math.max(0, slowRequests + change)
  window.dispatchEvent(new CustomEvent(SLOW_EVENT, { detail: { slow: slowRequests } }))
}

const MAX_BUSY_WAIT_MS = 60_000
const MAX_RETRY_DELAY_MS = 8_000

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message)
  }
}

function sleep(ms: number, signal?: AbortSignal | null): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) { reject(signal.reason); return }
    const timer = window.setTimeout(resolve, ms)
    signal?.addEventListener('abort', () => { window.clearTimeout(timer); reject(signal.reason) }, { once: true })
  })
}

function announceBusy(busy: boolean) {
  window.dispatchEvent(new CustomEvent(BUSY_EVENT, { detail: { busy } }))
}

/**
 * Authenticated fetch. A 503 carrying Retry-After is the server's capacity backpressure (models
 * busy), so it is retried with backoff for up to a minute. Interview turns stay safe to retry
 * because they carry a client_turn_id and expected_version. Other errors are returned unchanged.
 */
export async function apiFetch(path: string, token: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers)
  headers.set('Authorization', `Bearer ${token}`)
  const started = Date.now()
  let attempt = 0
  let markedSlow = false
  // A free-tier server that went to sleep can take about a minute to answer its first request.
  const slowTimer = window.setTimeout(() => { markedSlow = true; announceSlow(1) }, SLOW_AFTER_MS)
  try {
    for (;;) {
      const response = await fetch(`${apiBase}/api/v1${path}`, { ...init, headers })
      const retryAfter = response.status === 503 ? response.headers.get('Retry-After') : null
      if (retryAfter === null) {
        if (response.status === 401) window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
        return response
      }
      const delay = Math.min(MAX_RETRY_DELAY_MS, Math.max(500, Number(retryAfter) * 1000 || 2000) * 2 ** Math.min(attempt, 2))
      if (Date.now() - started + delay > MAX_BUSY_WAIT_MS) return response
      if (attempt === 0) announceBusy(true)
      attempt += 1
      await sleep(delay, init.signal)
    }
  } finally {
    window.clearTimeout(slowTimer)
    if (markedSlow) announceSlow(-1)
    if (attempt > 0) announceBusy(false)
  }
}

export async function apiRequest<T>(path: string, token: string, init: RequestInit = {}): Promise<T> {
  const response = await apiFetch(path, token, init)
  if (!response.ok) {
    let detail = `Request failed (${response.status})`
    try {
      const body = await response.json()
      if (typeof body.detail === 'string') detail = body.detail
    } catch { /* Keep the status message for non-JSON responses. */ }
    if (response.status === 401) detail = 'Your sign-in has expired. Please sign in again.'
    throw new ApiError(response.status, detail)
  }
  return response.status === 204 ? null as T : response.json() as Promise<T>
}
