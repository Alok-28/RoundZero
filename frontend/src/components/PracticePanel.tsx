import { useEffect, useRef, useState } from 'react'
import VoiceRecorder from './VoiceRecorder'
import QuestionAudioPlayer from './QuestionAudioPlayer'
import ReportPanel from './ReportPanel'
import { ApiError, apiRequest } from '../services/api'
import { LOCAL_CONFIG, useServerConfig } from '../services/serverConfig'

type Turn = {
  id: string
  sequence: number
  question: string
  answer: string | null
  topic: string
  difficulty: string
}

type Interview = {
  id: string
  role: string
  mode: string
  difficulty: string
  status: string
  version: number
  started_at: string | null
  duration_seconds: number
  turns: Turn[]
}

type InterviewList = { items: Interview[]; total: number }
type ContextOption = { id: string; label: string }
type Props = {
  token: string
  targetRole?: string | null
  /** Session to open, e.g. from the /interviews/:id route. */
  initialSessionId?: string
  /** Called when the open session changes so a router can mirror it in the URL. */
  onSessionChange?: (sessionId: string | null) => void
}
type Transcript = { text: string; session_version: number; question_id: string; duration_seconds: number }

export default function PracticePanel({ token, targetRole, initialSessionId, onSessionChange }: Props) {
  const [role, setRole] = useState(targetRole ?? '')
  const [mode, setMode] = useState('technical')
  const [difficulty, setDifficulty] = useState('adaptive')
  const [duration, setDuration] = useState(300)
  const [history, setHistory] = useState<Interview[]>([])
  const [session, setSession] = useState<Interview | null>(null)
  const [answer, setAnswer] = useState('')
  const [busy, setBusy] = useState(false)
  const [busyLabel, setBusyLabel] = useState('')
  const [info, setInfo] = useState('')
  const [cloudConsent, setCloudConsent] = useState(false)
  const server = useServerConfig() ?? LOCAL_CONFIG
  const [resumeId, setResumeId] = useState('')
  const [jobId, setJobId] = useState('')
  const [resumes, setResumes] = useState<ContextOption[]>([])
  const [jobs, setJobs] = useState<ContextOption[]>([])
  const [message, setMessage] = useState('')
  const [now, setNow] = useState(Date.now())
  const [online, setOnline] = useState(navigator.onLine)
  const [playing, setPlaying] = useState(false)
  const pendingTurnId = useRef<string | null>(null)

  useEffect(() => { if (targetRole && !role) setRole(targetRole) }, [targetRole, role])
  useEffect(() => {
    const tick = window.setInterval(() => setNow(Date.now()), 1000)
    const updateNetwork = () => setOnline(navigator.onLine)
    window.addEventListener('online', updateNetwork)
    window.addEventListener('offline', updateNetwork)
    return () => { window.clearInterval(tick); window.removeEventListener('online', updateNetwork); window.removeEventListener('offline', updateNetwork) }
  }, [])
  useEffect(() => {
    let active = true
    void apiRequest<InterviewList>('/interviews?limit=10', token)
      .then(data => { if (active) setHistory(data.items) })
      .catch(() => { if (active) setMessage('Interview history could not load. You can still start a session.') })
    return () => { active = false }
  }, [token])

  useEffect(() => {
    let active = true
    Promise.all([
      apiRequest<{ items: { id: string; filename: string }[] }>('/resumes', token),
      apiRequest<{ items: { id: string; title: string }[] }>('/jobs', token),
    ]).then(([resumeData, jobData]) => {
      if (!active) return
      setResumes(resumeData.items.map(item => ({ id: item.id, label: item.filename })))
      setJobs(jobData.items.map(item => ({ id: item.id, label: item.title })))
    }).catch(() => { /* Context is optional; a general interview still works without it. */ })
    return () => { active = false }
  }, [token])

  async function refreshHistory() {
    const data = await apiRequest<InterviewList>('/interviews?limit=10', token)
    setHistory(data.items)
  }

  async function perform(action: () => Promise<void>, label = 'Working…') {
    setBusy(true); setBusyLabel(label); setMessage(''); setInfo('')
    try { await action() }
    catch (error) { setMessage(error instanceof Error ? error.message : 'Interview request failed') }
    finally { setBusy(false); setBusyLabel('') }
  }

  function create() { void perform(async () => {
    const created = await apiRequest<Interview>('/interviews', token, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ role: role.trim(), mode, difficulty, duration_seconds: duration, resume_id: resumeId || null, jd_id: jobId || null, allow_cloud_processing: server.cloud_model && cloudConsent }),
    })
    setSession(created)
    onSessionChange?.(created.id)
    await refreshHistory()
    const started = await apiRequest<Interview>(`/interviews/${created.id}/start`, token, { method: 'POST' })
    setSession(started)
    await refreshHistory()
  }, 'Preparing your first question with the local model. This can take a minute on the first run…') }

  function open(id: string) { void perform(async () => {
    const loaded = await apiRequest<Interview>(`/interviews/${id}`, token)
    setSession(loaded); setAnswer(''); pendingTurnId.current = null
  }, 'Loading interview…') }

  function select(id: string) { open(id); onSessionChange?.(id) }

  function close() { setSession(null); setAnswer(''); setPlaying(false); onSessionChange?.(null) }

  useEffect(() => {
    if (initialSessionId && initialSessionId !== session?.id) open(initialSessionId)
    if (!initialSessionId && session) { setSession(null); setAnswer('') }
    // Only react to route changes; open() and session are intentionally not dependencies.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialSessionId])

  function startCreated() { if (!session) return; void perform(async () => {
    setSession(await apiRequest<Interview>(`/interviews/${session.id}/start`, token, { method: 'POST' }))
    await refreshHistory()
  }, 'Generating the first question…') }

  function submit() { if (!session || !answer.trim()) return; void perform(async () => {
    pendingTurnId.current ??= crypto.randomUUID()
    try {
      const updated = await apiRequest<Interview>(`/interviews/${session.id}/turns`, token, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ client_turn_id: pendingTurnId.current, expected_version: session.version, answer: answer.trim() }),
      })
      setSession(updated); setAnswer(''); pendingTurnId.current = null
      await refreshHistory()
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        setSession(await apiRequest<Interview>(`/interviews/${session.id}`, token))
        setMessage('Session changed. Your answer is still in the editor; review it before retrying.')
      } else throw error
    }
  }, 'Saving your answer and preparing the next question…') }

  function finish() { if (!session) return; void perform(async () => {
    setSession(await apiRequest<Interview>(`/interviews/${session.id}/finish`, token, { method: 'POST' }))
    await refreshHistory()
  }) }

  function remove() { if (!session || !window.confirm('Delete this interview, all answers, its report and derived progress? This cannot be undone.')) return; void perform(async () => {
    await apiRequest<null>(`/interviews/${session.id}`, token, { method: 'DELETE' })
    setSession(null); setAnswer(''); pendingTurnId.current = null
    onSessionChange?.(null)
    await refreshHistory()
    window.dispatchEvent(new Event('roundzero:progress-changed'))
  }, 'Deleting…') }

  function onTranscript(result: Transcript) {
    const current = session?.turns.at(-1)
    if (!session || session.version !== result.session_version || current?.id !== result.question_id) {
      setMessage('The question changed while audio was processed. Reload the session before answering.')
      if (session) void open(session.id)
      return
    }
    setAnswer(result.text)
    pendingTurnId.current = null
    setMessage('')
    setInfo(`Transcript ready (${result.duration_seconds}s). Correct it below before submitting.`)
  }

  const current = session?.turns.at(-1)
  const canAnswer = session?.status === 'active' && current?.answer === null
  const remaining = session?.started_at ? Math.max(0, session.duration_seconds - Math.floor((now - Date.parse(session.started_at)) / 1000)) : null
  const timeLabel = remaining === null ? null : `${Math.floor(remaining / 60).toString().padStart(2, '0')}:${(remaining % 60).toString().padStart(2, '0')}`

  return <section className="practice-panel" aria-labelledby="practice-heading">
    <div className="page-head"><h1 id="practice-heading" tabIndex={-1}>Practice session</h1></div>
    {!session && <div className="cards">
      <div className="empty-card form"><h2>New session</h2>
        <label>Target role<input value={role} onChange={event => setRole(event.target.value)} placeholder="Backend developer" /></label>
        <label>Mode<select value={mode} onChange={event => setMode(event.target.value)}><option value="technical">Technical</option><option value="hr">HR</option><option value="resume">Resume</option></select></label>
        <label>Difficulty<select value={difficulty} onChange={event => setDifficulty(event.target.value)}><option value="adaptive">Adaptive</option><option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option></select></label>
        <label>Target length<select value={duration} onChange={event => setDuration(Number(event.target.value))}><option value={300}>5 minutes</option><option value={900}>15 minutes</option><option value={1800}>30 minutes</option></select></label>
        <label>Resume context<select value={resumeId} onChange={event => setResumeId(event.target.value)}><option value="">None — general questions</option>{resumes.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
        <label>Job description<select value={jobId} onChange={event => setJobId(event.target.value)}><option value="">None</option>{jobs.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
        {server.cloud_model && <label className="consent">
          <input type="checkbox" checked={cloudConsent} onChange={event => setCloudConsent(event.target.checked)} />
          <span>I agree that my role, selected resume and job context, answers{server.speech_to_text === 'cloud' ? ' and voice recordings' : ''} are sent to Groq, a cloud AI service, to run this interview. They are not used to make hiring decisions.</span>
        </label>}
        <button type="button" onClick={create} disabled={busy || role.trim().length < 2 || (server.cloud_model && !cloudConsent)}>Start interview</button>
      </div>
      <div className="empty-card form"><h2>Recent sessions</h2>{history.length === 0 ? <p>No interviews yet.</p> : history.map(item => <button type="button" className="history-item" key={item.id} onClick={() => select(item.id)} disabled={busy}>{item.role} · {item.mode} · {item.status}</button>)}</div>
    </div>}
    {session && <div className="empty-card form interview-room">
      <div className="room-header"><div><h2>{session.role}</h2><p>{session.mode} · {session.difficulty} · {session.status} · Question {current?.sequence ?? 0}</p></div><button type="button" onClick={close}>Back to sessions</button></div>
      <div className="room-status" aria-live="polite"><span className={online ? 'connection-good' : 'connection-bad'}>{online ? '● Connected' : '● Offline — reconnect to continue'}</span>{timeLabel && <span>Target time: <strong>{timeLabel}</strong>{remaining === 0 && ' · target reached'}</span>}</div>
      {session.status === 'created' && <button type="button" onClick={startCreated} disabled={busy}>Generate first question</button>}
      {session.turns.some(turn => turn.answer !== null) && <details className="transcript">
        <summary>Transcript so far ({session.turns.filter(turn => turn.answer !== null).length} answered)</summary>
        <ol>{session.turns.filter(turn => turn.answer !== null).map(turn => <li key={turn.id}><p className="transcript-q">{turn.question}</p><p className="transcript-a">{turn.answer}</p></li>)}</ol>
      </details>}
      {current && <div className="question-card"><span className="eyebrow">Current question</span><p>{current.question}</p><QuestionAudioPlayer key={current.id} sessionId={session.id} questionId={current.id} question={current.question} token={token} disabled={busy || !online} onPlayingChange={setPlaying} serverVoice={server.server_voice} /></div>}
      {canAnswer && <>
        {server.speech_to_text !== 'off' && <VoiceRecorder sessionId={session.id} token={token} disabled={busy || playing || !online} onTranscript={onTranscript} onError={setMessage} cloud={server.speech_to_text === 'cloud'} />}
        <label>Your answer or corrected transcript<textarea value={answer} onChange={event => setAnswer(event.target.value)} placeholder="Type your answer, or record and correct the transcript here." /></label>
        <button type="button" onClick={submit} disabled={busy || !online || !answer.trim()}>Submit answer</button>
      </>}
      {session.status === 'processing' && <p role="status">Generating the next question. Use Reload session to check progress.</p>}
      {session.status !== 'completed' && <div className="room-actions"><button type="button" onClick={() => open(session.id)} disabled={busy || !online}>Reload session</button><button type="button" onClick={finish} disabled={busy || !online || session.status === 'processing'}>Finish interview</button></div>}
      {session.status === 'completed' && <p>Session complete. Your answers are saved in interview history.</p>}
      {session.status === 'completed' && <ReportPanel sessionId={session.id} token={token} />}
      <button type="button" className="danger-button" onClick={remove} disabled={busy || !online}>Delete this interview and report</button>
    </div>}
    {busyLabel && <p role="status" className="notice">{busyLabel}</p>}
    {info && <p role="status" className="notice">{info}</p>}
    {message && <p role="alert" className="notice error">{message}</p>}
  </section>
}
