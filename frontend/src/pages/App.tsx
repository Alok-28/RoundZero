import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link, Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { AudioLines, FileText, LayoutDashboard, LogOut, Menu, Mic, Moon, Plus, Settings, Sun, TrendingUp, X } from 'lucide-react'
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
export const REPO_URL = 'https://github.com/Alok-28/RoundZero'

const NAV = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/interviews/new', label: 'Practice', icon: Mic, match: '/interviews' },
  { to: '/resumes', label: 'Resume & job', icon: FileText },
  { to: '/coach', label: 'Progress & coach', icon: TrendingUp },
  { to: '/settings', label: 'Settings', icon: Settings },
]

function prefersDark() {
  return typeof window.matchMedia !== 'function' || window.matchMedia('(prefers-color-scheme: dark)').matches
}

export function Brand({ to }: { to: string }) {
  return <Link className="brand" to={to}><span className="brand-mark" aria-hidden="true"><AudioLines /></span>DryRun</Link>
}

function ThemeButton({ dark, onToggle, className = 'ghost' }: { dark: boolean; onToggle: () => void; className?: string }) {
  return <button type="button" className={className} onClick={onToggle} aria-label={dark ? 'Switch to light theme' : 'Switch to dark theme'}>
    {dark ? <Sun /> : <Moon />}
  </button>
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
    <h1 tabIndex={-1}>Welcome to DryRun</h1>
    <p className="lead">Sign in to continue practising, or create a free account.</p>
    {notice && <p role="status" className="notice">{notice}</p>}
    <form className="card form" onSubmit={event => { event.preventDefault(); void auth('token?grant_type=password', result => { if (!result.access_token) throw new Error('Sign in failed'); onToken(result.access_token) }) }}>
      <label>Email<input type="email" required autoComplete="email" value={email} onChange={event => setEmail(event.target.value)} /></label>
      <label>Password<input type="password" required autoComplete="current-password" value={password} onChange={event => setPassword(event.target.value)} /></label>
      <button className="primary" disabled={busy}>Sign in</button>
      <button type="button" className="ghost" onClick={() => void auth('signup', () => setMessage({ text: 'Account created. Check your email to confirm it, then sign in.', error: false }))} disabled={busy || !email || password.length < 6}>Create account</button>
      {password.length > 0 && password.length < 6 && <small className="muted">New accounts need a password of at least 6 characters.</small>}
      {message && <p role={message.error ? 'alert' : 'status'} className={`notice${message.error ? ' error' : ''}`}>{message.text}</p>}
    </form>
  </div>
}

function NotFound() {
  return <div className="page-head"><div><h1 tabIndex={-1}>Page not found</h1><p className="lead"><Link to="/dashboard">Go to the dashboard</Link></p></div></div>
}

function Banners({ busy, slow }: { busy: boolean; slow: boolean }) {
  return <>
    {busy && <p role="status" className="busy-banner">The AI is busy with another request. Waiting for a free slot…</p>}
    {slow && !busy && <p role="status" className="busy-banner">Still working… If the server was asleep, the first request can take up to a minute.</p>}
  </>
}

function PublicLayout({ children, dark, onTheme, mainRef }: { children: ReactNode; dark: boolean; onTheme: () => void; mainRef: React.RefObject<HTMLElement> }) {
  return <div className="site">
    <a className="skip-link" href="#main">Skip to main content</a>
    <header className="site-nav"><div className="site-nav-inner">
      <Brand to="/" />
      <nav aria-label="Primary" className="site-links"><a href="/#how">How it works</a><a href="/#features">Features</a><a href="/#faq">FAQ</a></nav>
      <div className="site-actions">
        <ThemeButton dark={dark} onToggle={onTheme} />
        <Link className="button ghost" to="/login">Sign in</Link>
        <Link className="button primary" to="/login">Get started</Link>
      </div>
    </div></header>
    <main id="main" ref={mainRef} tabIndex={-1} className="site-main">{children}</main>
    <footer className="site-footer"><div className="site-footer-inner">
      <span>DryRun · Practice is for learning, not hiring decisions.</span>
      <span><a href={REPO_URL} target="_blank" rel="noopener noreferrer">Source on GitHub</a></span>
    </div></footer>
  </div>
}

export default function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY) ?? '')
  const [profile, setProfile] = useState<Profile | null>(null)
  const [theme, setTheme] = useState<ThemeChoice>(readTheme)
  const [notice, setNotice] = useState('')
  const [modelsBusy, setModelsBusy] = useState(false)
  const [slow, setSlow] = useState(false)
  const [navOpen, setNavOpen] = useState(false)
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
    setNavOpen(false)
    if (firstRender.current) { firstRender.current = false; return }
    if (location.hash) return
    const frame = window.requestAnimationFrame(() => {
      const target = mainRef.current?.querySelector<HTMLElement>('h1[tabindex="-1"]') ?? mainRef.current
      target?.focus()
    })
    return () => window.cancelAnimationFrame(frame)
  }, [location.pathname, location.hash])

  function onToken(value: string) { sessionStorage.setItem(TOKEN_KEY, value); setNotice(''); setToken(value) }
  function signOut(message = '') { sessionStorage.removeItem(TOKEN_KEY); setToken(''); setProfile(null); setNotice(message) }

  const dark = theme === 'dark' || (theme === 'system' && prefersDark())
  const toggleTheme = () => setTheme(dark ? 'light' : 'dark')

  if (!token) {
    return <PublicLayout dark={dark} onTheme={toggleTheme} mainRef={mainRef}>
      <Banners busy={modelsBusy} slow={slow} />
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<SignIn notice={notice} onToken={onToken} />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    </PublicLayout>
  }

  const name = profile?.display_name?.trim() || 'You'
  return <div className={`app${navOpen ? ' nav-open' : ''}`}>
    <a className="skip-link" href="#main">Skip to main content</a>
    <div className="mobile-bar">
      <Brand to="/dashboard" />
      <button type="button" className="ghost" aria-label={navOpen ? 'Close menu' : 'Open menu'} aria-expanded={navOpen} onClick={() => setNavOpen(open => !open)}>{navOpen ? <X /> : <Menu />}</button>
    </div>
    {navOpen && <div className="scrim" onClick={() => setNavOpen(false)} aria-hidden="true" />}
    <aside className="sidebar">
      <Brand to="/dashboard" />
      <nav aria-label="Primary" className="side-nav">{NAV.map(item => <NavLink key={item.to} to={item.to}
        className={({ isActive }) => (isActive || (item.match && location.pathname.startsWith(item.match)) ? 'active' : undefined)}>
        <item.icon aria-hidden="true" />{item.label}</NavLink>)}</nav>
      <div className="side-cta"><Link className="button primary" to="/interviews/new"><Plus aria-hidden="true" />New interview</Link></div>
      <div className="side-foot">
        <div className="side-user"><span className="avatar" aria-hidden="true">{name[0].toUpperCase()}</span>
          <div><strong>{name}</strong><small>{profile?.target_role || 'Set your target role'}</small></div></div>
        <div className="side-actions">
          <ThemeButton dark={dark} onToggle={toggleTheme} />
          <button type="button" className="ghost" onClick={() => signOut()}><LogOut aria-hidden="true" />Sign out</button>
        </div>
      </div>
    </aside>
    <main id="main" ref={mainRef} tabIndex={-1} className="main"><div className="main-inner">
      <Banners busy={modelsBusy} slow={slow} />
      <Routes>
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
      </Routes>
      <p className="app-footer">Scores are coaching estimates, not hiring decisions.</p>
    </div></main>
  </div>
}
