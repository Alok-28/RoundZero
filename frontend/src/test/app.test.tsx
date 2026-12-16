import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '../pages/App'
import { SESSION_EXPIRED_EVENT } from '../services/api'

afterEach(() => { cleanup(); vi.unstubAllGlobals(); sessionStorage.clear() })

function json(body: object, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

describe('public pages', () => {
  it('shows the landing page with a way to start', () => {
    render(<MemoryRouter initialEntries={['/']}><App /></MemoryRouter>)
    expect(screen.getByRole('heading', { level: 1, name: /practise the interview before the interview/i })).toBeInTheDocument()
    expect(screen.getAllByRole('link', { name: /start practising/i })[0]).toHaveAttribute('href', '/login')
    expect(screen.getByRole('heading', { name: /how a session works/i })).toBeInTheDocument()
  })

  it('sends a signed-out visitor from a private page to sign in', () => {
    render(<MemoryRouter initialEntries={['/dashboard']}><App /></MemoryRouter>)
    expect(screen.getByRole('button', { name: /sign in/i })).toBeInTheDocument()
  })

  it('shows the sign in form', () => {
    render(<MemoryRouter initialEntries={['/login']}><App /></MemoryRouter>)

    expect(screen.getByRole('heading', { name: /build confidence/i })).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: /email/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /sign in/i })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Dashboard' })).not.toBeInTheDocument()
  })
})

describe('signed-in workspace', () => {
  it('shows navigation and a dashboard built only from real, empty data', async () => {
    sessionStorage.setItem('roundzero_token', 'token-1')
    vi.stubGlobal('fetch', vi.fn(async (input: string) => {
      const path = new URL(input).pathname
      if (path.endsWith('/profile')) return json({ id: 'u', display_name: 'Asha', target_role: 'Data analyst' })
      if (path.endsWith('/progress')) return json({ overall_average: null, assessed_answers: 0, skills: [], recurring_gaps: [] })
      if (path.endsWith('/coach/plan')) return json({ status: 'empty', assessed_answers: 0, recommendation: 'Finish an interview first.', tasks: [] })
      return json({ items: [], total: 0 })
    }))
    render(<MemoryRouter initialEntries={['/dashboard']}><App /></MemoryRouter>)

    expect(screen.getByRole('navigation', { name: 'Primary' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Dashboard' })).toHaveAttribute('aria-current', 'page')
    expect(await screen.findByRole('heading', { name: 'Welcome back, Asha.' })).toBeInTheDocument()
    expect(screen.getByText('No scored answers yet')).toBeInTheDocument()
    expect(screen.getByText(/No interviews yet/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Add your resume' })).toHaveAttribute('href', '/resumes')
    expect(screen.getByText('1 of 4 done')).toBeInTheDocument()
    expect(screen.getByText(/score line starts after the first report/i)).toBeInTheDocument()
  })

  it('returns to sign in with an explanation when the session expires', async () => {
    sessionStorage.setItem('roundzero_token', 'token-1')
    vi.stubGlobal('fetch', vi.fn(async () => json({ items: [], total: 0 })))
    render(<MemoryRouter initialEntries={['/settings']}><App /></MemoryRouter>)
    window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))

    expect(await screen.findByText(/sign-in has expired/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /sign in/i })).toBeInTheDocument()
    expect(sessionStorage.getItem('roundzero_token')).toBeNull()
  })

  it('lets the user switch theme from the header', async () => {
    sessionStorage.setItem('roundzero_token', 'token-1')
    vi.stubGlobal('fetch', vi.fn(async () => json({ items: [], total: 0 })))
    render(<MemoryRouter initialEntries={['/settings']}><App /></MemoryRouter>)
    const toggle = screen.getByRole('button', { name: /switch to (light|dark) theme/i })
    const target = toggle.getAttribute('aria-label')?.includes('light') ? 'light' : 'dark'
    fireEvent.click(toggle)
    await waitFor(() => expect(document.documentElement.getAttribute('data-theme')).toBe(target))
  })
})
