import { useEffect, useState } from 'react'
import { apiRequest } from '../services/api'

type SkillPoint = { session_id: string; score: number; sample_count: number; created_at: string }
type SkillSummary = { skill: string; average_score: number; sample_count: number; history: SkillPoint[] }
type Progress = { overall_average: number | null; assessed_answers: number; skills: SkillSummary[]; recurring_gaps: { concept: string; session_count: number }[] }
type StudyTask = { skill: string; concept: string; action: string; source_title: string | null; source_url: string | null }
type Plan = { status: 'empty' | 'ready'; assessed_answers: number; recommendation: string; tasks: StudyTask[] }

export default function ProgressPanel({ token }: { token: string }) {
  const [progress, setProgress] = useState<Progress | null>(null)
  const [plan, setPlan] = useState<Plan | null>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')

  useEffect(() => {
    let active = true
    const load = () => {
      Promise.all([apiRequest<Progress>('/progress', token), apiRequest<Plan>('/coach/plan', token)])
        .then(([nextProgress, nextPlan]) => { if (active) { setProgress(nextProgress); setPlan(nextPlan); setMessage('') } })
        .catch(error => { if (active) setMessage(error instanceof Error ? error.message : 'Progress could not load') })
    }
    load()
    window.addEventListener('roundzero:progress-changed', load)
    return () => { active = false; window.removeEventListener('roundzero:progress-changed', load) }
  }, [token])

  async function refresh() {
    setBusy(true); setMessage('')
    try {
      const [nextProgress, nextPlan] = await Promise.all([
        apiRequest<Progress>('/progress', token), apiRequest<Plan>('/coach/plan', token),
      ])
      setProgress(nextProgress); setPlan(nextPlan)
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Progress could not load') }
    finally { setBusy(false) }
  }

  return <section className="progress-panel" aria-labelledby="progress-heading">
    <div className="section-head"><div><h1 id="progress-heading" tabIndex={-1}>Progress & study plan</h1></div><button type="button" onClick={() => void refresh()} disabled={busy}>Refresh progress</button></div>
    {message && <p role="alert" className="notice">{message}</p>}
    {progress && <div className="cards">
      <div className="empty-card progress-card"><h2>Skill history</h2>
        {progress.skills.length === 0 ? <p>No scored answers yet. Finish an interview and open its report to begin tracking progress.</p> : <>
          <p>{progress.assessed_answers} assessed answers · Overall coaching average {progress.overall_average?.toFixed(1) ?? '—'} / 100</p>
          {progress.skills.map(skill => <div className="skill-history" key={skill.skill}>
            <strong>{skill.skill}: {skill.average_score.toFixed(1)} / 100</strong>
            <small>{skill.sample_count} assessed {skill.sample_count === 1 ? 'answer' : 'answers'}</small>
            <div role="group" aria-label={`${skill.skill} session history`}>{skill.history.map(point => <span key={point.session_id}>{new Date(point.created_at).toLocaleDateString()} · {point.score.toFixed(1)} / 100</span>)}</div>
          </div>)}
        </>}
      </div>
      <div className="empty-card progress-card"><h2>Recurring gaps</h2>
        {progress.recurring_gaps.length === 0 ? <p>No gap has repeated across two scored sessions yet.</p> : <ul>{progress.recurring_gaps.map(gap => <li key={gap.concept}>{gap.concept} · {gap.session_count} sessions</li>)}</ul>}
      </div>
      <div className="empty-card progress-card"><h2>Coach plan</h2>
        <p>{plan?.recommendation ?? 'Loading study plan…'}</p>
        {plan?.status === 'ready' && plan.tasks.length > 0 && <ol>{plan.tasks.map(task => <li key={`${task.skill}-${task.concept}`}><strong>{task.skill} · {task.concept}</strong><p>{task.action}</p>{task.source_url && <a href={task.source_url} target="_blank" rel="noopener noreferrer">{task.source_title ?? 'Study source'}</a>}</li>)}</ol>}
      </div>
    </div>}
  </section>
}
