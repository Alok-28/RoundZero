import { useEffect, useRef, useState } from 'react'
import { Link, Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { apiRequest, BUSY_EVENT, SESSION_EXPIRED_EVENT, SLOW_EVENT } from '../services/api'
import { applyTheme, readTheme, type ThemeChoice } from '../services/theme'
import type { Profile } from '../services/types'
import { usePageTitle } from '../hooks/usePageTitle'
import CoachPage from './CoachPage'
import ContextPage from './ContextPage'
import DashboardPage from './DashboardPage'
import LandingPage from './LandingPage'
import PracticePage from './PracticePage'
import ReportPage from './ReportPage'
import SettingsPage from './SettingsPage'

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL as string | undefined
const supabaseKey = import.meta.env.VITE_SUPABASE_ANON_KEY as string | undefined
const TOKEN_KEY = 'roundzero_token'

const NAV = [
  { to: '/dashboard', label: 'Dashboard' },
  { to: '/interviews/new', label: 'Practice', match: '/interviews' },
  { to: '/resumes', label: 'Resume & job' },
  { to: '/coach', label: 'Progress & coach' },
  { to: '/settings', label: 'Settings' },
]

function prefersDark() {
  return typeof window.matchMedia !== 'function' || window.matchMedia('(prefers-color-scheme: dark)').matches
}

function SignIn({ notice, onToken }: { notice: string; onToken: (token: string) => void }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<{ text: string; error: boolean } | null>(null)

  async function auth(path: string, success: (result: { access_token?: string }) => void) {
    setBusy(true); setMessage(null)
    try {
      if (!supabaseUrl || !supabaseKey) throw new Error('Sign-in is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY.')
      const response = await fetch(`${supabaseUrl}/auth/v1/${path}`, { method: 'POST', headers: { apikey: supabaseKey, 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password }) })
      const result = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(result.error_description ?? result.msg ?? 'The request failed. Check your details and try again.')
      success(result)
    } catch (error) {
      setMessage({ text: error instanceof TypeError ? 'Could not reach the sign-in service. Check your connection.' : error instanceof Error ? error.message : 'Sign in failed', error: true })
    } finally { setBusy(false) }
  }

  usePageTitle('Sign in')
  return <div className="welcome">
    <h1 tabIndex={-1}>Build confidence, one answer at a time.</h1>
    <p className="lead">Sign in to continue your practice, or create a free account.</p>
    {notice && <p role="status" className="notice">{notice}</p>}
    <form className="card form" onSubmit={event => { event.preventDefault(); void auth('token?grant_type=password', result => { if (!result.access_token) throw new Error('Sign in failed'); onToken(result.access_token) }) }}>
      <h2>Sign in</h2>
      <label>Email<input type="email" required autoComplete="email" value={email} onChange={event => setEmail(event.target.value)} /></label>
      <label>Password<input type="password" required autoComplete="current-password" value={password} onChange={event => setPassword(event.target.value)} /></label>
      <button className="primary" disabled={busy}>Sign in</button>
      <button type="button" onClick={() => void auth('signup', () => setMessage({ text: 'Account created. Check your email to confirm it, then sign in.', error: false }))} disabled={busy || !email || password.length < 6}>Create account</button>
      {password.length > 0 && password.length < 6 && <small className="muted">New accounts need a password of at least 6 characters.</small>}
      {message && <p role={message.error ? 'alert' : 'status'} className={`notice${message.error ? ' error' : ''}`}>{message.text}</p>}
    </form>
  </div>
}

function NotFound() {
  return <div className="page-head"><h1 tabIndex={-1}>Page not found</h1><p className="lead"><Link to="/dashboard">Go to the dashboard</Link></p></div>
}

export default function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY) ?? '')
  const [profile, setProfile] = useState<Profile | null>(null)
  const [theme, setTheme] = useState<ThemeChoice>(readTheme)
  const [notice, setNotice] = useState('')
  const [modelsBusy, setModelsBusy] = useState(false)
  const [slow, setSlow] = useState(false)
  const location = useLocation()
  const mainRef = useRef<HTMLElement>(null)
  const firstRender = useRef(true)

  useEffect(() => { applyTheme(theme) }, [theme])

  useEffect(() => {
    if (!token) return
    let active = true
    apiRequest<Profile>('/profile', token).then(value => { if (active) setProfile(value) }).catch(() => { /* Pages report their own load errors. */ })
    return () => { active = false }
  }, [token])

  useEffect(() => {
    const expired = () => signOut('Your sign-in has expired. Please sign in again.')
    const busy = (event: Event) => setModelsBusy(Boolean((event as CustomEvent<{ busy: boolean }>).detail?.busy))
    const slowChange = (event: Event) => setSlow(((event as CustomEvent<{ slow: number }>).detail?.slow ?? 0) > 0)
    window.addEventListener(SESSION_EXPIRED_EVENT, expired)
    window.addEventListener(BUSY_EVENT, busy)
    window.addEventListener(SLOW_EVENT, slowChange)
    return () => { window.removeEventListener(SESSION_EXPIRED_EVENT, expired); window.removeEventListener(BUSY_EVENT, busy); window.removeEventListener(SLOW_EVENT, slowChange) }
  }, [])

  // Move keyboard and screen-reader focus to the new page's heading after client-side navigation.
  useEffect(() => {
    if (firstRender.current) { firstRender.current = false; return }
    const frame = window.requestAnimationFrame(() => {
      const target = mainRef.current?.querySelector<HTMLElement>('h1[tabindex="-1"]') ?? mainRef.current
      target?.focus()
    })
    return () => window.cancelAnimationFrame(frame)
  }, [location.pathname])

  function onToken(value: string) { sessionStorage.setItem(TOKEN_KEY, value); setNotice(''); setToken(value) }
  function signOut(message = '') { sessionStorage.removeItem(TOKEN_KEY); setToken(''); setProfile(null); setNotice(message) }

  const dark = theme === 'dark' || (theme === 'system' && prefersDark())

  const isLanding = !token && location.pathname === '/'
  return <div className={`shell${isLanding ? ' shell-landing' : ''}`}>
    <a className="skip-link" href="#main">Skip to main content</a>
    <header className="topbar">
      <Link className="brand" to={token ? '/dashboard' : '/'}><span className="brand-mark" aria-hidden="true">R</span>RoundZero<span className="brand-ai"> AI</span></Link>
      {!token && <nav aria-label="Primary" className="nav public-nav"><a href="/#how">How it works</a><Link to="/login">Sign in</Link></nav>}
      {token && <nav aria-label="Primary" className="nav">{NAV.map(item => <NavLink key={item.to} to={item.to}
        className={({ isActive }) => (isActive || (item.match && location.pathname.startsWith(item.match)) ? 'active' : undefined)}>{item.label}</NavLink>)}</nav>}
      <div className="topbar-actions">
        <button type="button" className="ghost" onClick={() => setTheme(dark ? 'light' : 'dark')} aria-label={dark ? 'Switch to light theme' : 'Switch to dark theme'}>{dark ? '☀' : '☾'}</button>
        {token && <button type="button" className="ghost" onClick={() => signOut()}>Sign out</button>}
      </div>
    </header>
    {modelsBusy && <p role="status" className="busy-banner">The AI is busy with another request. Waiting for a free slot…</p>}
    {slow && !modelsBusy && <p role="status" className="busy-banner">Still working… If the server was asleep, the first request can take up to a minute.</p>}
    <main id="main" ref={mainRef} tabIndex={-1}>
      {!token ? <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<SignIn notice={notice} onToken={onToken} />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes> : <Routes>
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="/login" element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<DashboardPage token={token} profile={profile} />} />
        <Route path="/resumes" element={<ContextPage token={token} />} />
        <Route path="/interviews" element={<Navigate to="/interviews/new" replace />} />
        <Route path="/interviews/:id" element={<PracticePage token={token} targetRole={profile?.target_role} />} />
        <Route path="/reports/:id" element={<ReportPage token={token} />} />
        <Route path="/coach" element={<CoachPage token={token} />} />
        <Route path="/settings" element={<SettingsPage token={token} profile={profile} onProfile={setProfile} theme={theme} onTheme={setTheme} />} />
        <Route path="*" element={<NotFound />} />
      </Routes>}
    </main>
    <footer>RoundZero AI <span aria-hidden="true">·</span> Practice is for learning, not hiring decisions.</footer>
  </div>
}
