import { useEffect, useState } from 'react'
import { usePageTitle } from '../hooks/usePageTitle'
import { apiRequest } from '../services/api'
import type { ThemeChoice } from '../services/theme'
import type { Profile } from '../services/types'

type Props = { token: string; profile: Profile | null; onProfile: (profile: Profile) => void; theme: ThemeChoice; onTheme: (theme: ThemeChoice) => void }

export default function SettingsPage({ token, profile, onProfile, theme, onTheme }: Props) {
  usePageTitle('Settings')
  const [name, setName] = useState(profile?.display_name ?? '')
  const [role, setRole] = useState(profile?.target_role ?? '')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<{ text: string; error: boolean } | null>(null)

  useEffect(() => { setName(profile?.display_name ?? ''); setRole(profile?.target_role ?? '') }, [profile])

  async function save() {
    setBusy(true); setMessage(null)
    try {
      const body = JSON.stringify({ display_name: name.trim() || null, target_role: role.trim() || null })
      onProfile(await apiRequest<Profile>('/profile', token, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body }))
      setMessage({ text: 'Profile saved.', error: false })
    } catch (error) { setMessage({ text: error instanceof Error ? error.message : 'Profile could not be saved', error: true }) }
    finally { setBusy(false) }
  }

  return <>
    <div className="page-head"><h1 tabIndex={-1}>Settings</h1></div>
    {message && <p role={message.error ? 'alert' : 'status'} className={`notice${message.error ? ' error' : ''}`}>{message.text}</p>}
    <div className="cards">
      <form className="card form" aria-labelledby="profile-heading" onSubmit={event => { event.preventDefault(); void save() }}>
        <h2 id="profile-heading">Profile</h2>
        <label>Display name<input value={name} onChange={event => setName(event.target.value)} autoComplete="name" /></label>
        <label>Target role<input value={role} onChange={event => setRole(event.target.value)} placeholder="Backend developer" /></label>
        <button className="primary" disabled={busy || profile === null}>Save profile</button>
      </form>
      <section className="card form" aria-labelledby="appearance-heading"><h2 id="appearance-heading">Appearance</h2>
        <fieldset className="radio-group"><legend>Theme</legend>
          {(['system', 'dark', 'light'] as ThemeChoice[]).map(choice => <label key={choice} className="radio">
            <input type="radio" name="theme" value={choice} checked={theme === choice} onChange={() => onTheme(choice)} />
            {choice === 'system' ? 'Match my device' : choice === 'dark' ? 'Dark' : 'Light'}
          </label>)}
        </fieldset>
      </section>
      <section className="card" aria-labelledby="privacy-heading"><h2 id="privacy-heading">Privacy & data</h2>
        <ul className="plain-list bullets">
          <li>Questions, transcription and voice run on this computer by default. Cloud processing needs your explicit consent per session.</li>
          <li>Uploaded PDFs and microphone recordings are not kept; only the extracted, editable context and your typed or corrected answers are saved.</li>
          <li>Delete an interview from its page, or a resume or job from <em>Resume & job</em>; reports and progress derived from them are deleted too.</li>
          <li>Scores are coaching estimates, not hiring decisions. No webcam, emotion, accent or appearance scoring is used.</li>
        </ul>
      </section>
    </div>
  </>
}
