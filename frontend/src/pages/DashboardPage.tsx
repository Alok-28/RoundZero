import { lazy, Suspense, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { CheckCircle2, ClipboardList, Gauge, Mic, Plus } from 'lucide-react'
import CountUp from '../components/reactbits/CountUp/CountUp'
import Spot from '../components/Spot'
import { usePageTitle } from '../hooks/usePageTitle'
import { apiRequest } from '../services/api'
import { sessionTrend, skillBars, weeklyActivity } from '../services/dashboardData'
import type { InterviewSummary, Plan, Profile, Progress } from '../services/types'

const DashboardCharts = lazy(() => import('../components/DashboardCharts'))

type SkillWithHistory = Progress['skills'][number] & { history?: { session_id: string; score: number; sample_count: number; created_at: string }[] }
type Data = { interviews: InterviewSummary[]; total: number; resumes: number; progress: Progress & { skills: SkillWithHistory[] }; plan: Plan }

const statusLabel: Record<string, string> = { created: 'Not started', active: 'In progress', processing: 'Generating', completed: 'Completed' }

function ChartFallback() { return <p className="muted chart-loading" role="status">Drawing chart…</p> }

export default function DashboardPage({ token, profile }: { token: string; profile: Profile | null }) {
  usePageTitle('Dashboard')
  const [data, setData] = useState<Data | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    Promise.all([
      apiRequest<{ items: InterviewSummary[]; total: number }>('/interviews?limit=100', token),
      apiRequest<{ items: unknown[] }>('/resumes', token),
      apiRequest<Data['progress']>('/progress', token),
      apiRequest<Plan>('/coach/plan', token),
    ]).then(([interviews, resumes, progress, plan]) => {
      if (active) setData({ interviews: interviews.items, total: interviews.total, resumes: resumes.items.length, progress, plan })
    }).catch(err => { if (active) setError(err instanceof Error ? err.message : 'Dashboard could not load') })
    return () => { active = false }
  }, [token])

  const name = profile?.display_name?.trim()
  const completed = data?.interviews.filter(item => item.status === 'completed').length ?? 0
  const trend = data ? sessionTrend(data.progress.skills) : []
  const skills = data ? skillBars(data.progress.skills) : []
  const activity = data ? weeklyActivity(data.interviews.map(item => item.created_at)) : []
  const weeklyTotal = activity.reduce((sum, week) => sum + week.sessions, 0)

  const checklist = data ? [
    { done: Boolean(profile?.target_role), label: 'Set the role you are preparing for', to: '/settings' },
    { done: data.resumes > 0, label: 'Add your resume', to: '/resumes' },
    { done: completed > 0, label: 'Finish a practice interview', to: '/interviews/new' },
    { done: data.progress.assessed_answers > 0, label: 'Open a report to get scores', to: '/interviews/new' },
  ] : []
  const remaining = checklist.filter(item => !item.done)

  let next = { text: 'Start a practice interview to begin tracking progress.', to: '/interviews/new', action: 'Start interview' }
  if (data && data.resumes === 0) next = { text: 'Add your resume so questions reflect your real projects and skills.', to: '/resumes', action: 'Add resume' }
  if (data && data.resumes > 0 && data.total > 0) next = { text: data.plan.recommendation, to: data.plan.status === 'ready' ? '/coach' : '/interviews/new', action: data.plan.status === 'ready' ? 'Open study plan' : 'Practise again' }

  const first = trend[0]; const last = trend[trend.length - 1]

  return <>
    <div className="page-head dashboard-head">
      <div><h1 tabIndex={-1}>{name ? `Welcome back, ${name}.` : 'Welcome back.'}</h1>
        <p className="lead">{profile?.target_role ? `Practising for ${profile.target_role}.` : <>Set a target role in <Link to="/settings">Settings</Link> to personalise new sessions.</>}</p></div>
      <Link className="button primary" to="/interviews/new"><Plus aria-hidden="true" />Start a practice interview</Link>
    </div>
    {error && <p role="alert" className="notice error">{error}</p>}
    {!data && !error && <p role="status" className="muted">Loading your dashboard…</p>}
    {data && <div className="dash">
      <div className="stat-grid">
        <Spot><dl className="stat"><dt><Mic aria-hidden="true" />Interviews</dt><dd><CountUp to={data.total} duration={1} /></dd></dl></Spot>
        <Spot><dl className="stat"><dt><CheckCircle2 aria-hidden="true" />Completed</dt><dd><CountUp to={completed} duration={1} /></dd></dl></Spot>
        <Spot><dl className="stat"><dt><ClipboardList aria-hidden="true" />Assessed answers</dt><dd><CountUp to={data.progress.assessed_answers} duration={1} /></dd></dl></Spot>
        <Spot className="stat-accent"><dl className="stat"><dt><Gauge aria-hidden="true" />Coaching average</dt><dd>{data.progress.overall_average === null ? '—' : <CountUp to={data.progress.overall_average} decimals={1} duration={1.2} />}<small>{data.progress.overall_average === null ? 'No scored answers yet' : 'out of 100'}</small></dd></dl></Spot>
      </div>

      <section className="card dash-trend" aria-labelledby="trend-heading">
        <h2 id="trend-heading">Score by session</h2>
        {trend.length === 0 ? <p className="muted empty-note">Your score line starts after the first report. Finish an interview and open its report.</p> : <>
          <p className="chart-summary">{trend.length === 1 ? `One scored session so far: ${last.score.toFixed(1)} out of 100.` : `From ${first.score.toFixed(1)} to ${last.score.toFixed(1)} across ${trend.length} scored sessions.`}</p>
          <Suspense fallback={<ChartFallback />}><DashboardCharts kind="trend" data={trend} /></Suspense>
          <table className="sr-only"><caption>Score by session</caption><thead><tr><th>Session date</th><th>Score</th><th>Answers</th></tr></thead>
            <tbody>{trend.map((point, index) => <tr key={index}><td>{point.label}</td><td>{point.score}</td><td>{point.answers}</td></tr>)}</tbody></table>
        </>}
      </section>

      <aside className="card dash-side" aria-labelledby={remaining.length ? 'ready-heading' : 'next-heading'}>
        {remaining.length > 0 ? <>
          <h2 id="ready-heading">Get ready</h2>
          <p className="muted">{checklist.length - remaining.length} of {checklist.length} done</p>
          <div className="meter" role="progressbar" aria-label="Setup progress" aria-valuemin={0} aria-valuemax={checklist.length} aria-valuenow={checklist.length - remaining.length}><span style={{ width: `${((checklist.length - remaining.length) / checklist.length) * 100}%` }} /></div>
          <ul className="checklist">{checklist.map(item => <li key={item.label} className={item.done ? 'done' : undefined}>
            <span className="check" aria-hidden="true">{item.done ? '✓' : ''}</span>
            {item.done ? <span>{item.label}<span className="sr-only"> (done)</span></span> : <Link to={item.to}>{item.label}</Link>}
          </li>)}</ul>
        </> : <>
          <h2 id="next-heading">Next step</h2>
          <p>{next.text}</p>
          <Link className="button primary" to={next.to}>{next.action}</Link>
          {data.progress.recurring_gaps.length > 0 && <div className="gaps">
            <h3>Keeps coming up</h3>
            <ul>{data.progress.recurring_gaps.slice(0, 4).map(gap => <li key={gap.concept}><span>{gap.concept}</span><span className="muted">missed in {gap.session_count} sessions</span></li>)}</ul>
          </div>}
        </>}
      </aside>

      <section className="card dash-skills" aria-labelledby="skills-heading">
        <h2 id="skills-heading">Skills</h2>
        {skills.length === 0 ? <p className="muted empty-note">Skill scores appear after a report has scored at least one answer.</p> : <>
          <p className="chart-summary">Strongest: {skills[0].skill} ({skills[0].score.toFixed(0)}). {skills.length > 1 && `Needs most work: ${skills[skills.length - 1].skill} (${skills[skills.length - 1].score.toFixed(0)}).`}</p>
          <Suspense fallback={<ChartFallback />}><DashboardCharts kind="skills" data={skills} /></Suspense>
          <table className="sr-only"><caption>Average score by skill</caption><thead><tr><th>Skill</th><th>Average</th><th>Answers</th></tr></thead>
            <tbody>{skills.map(skill => <tr key={skill.skill}><td>{skill.skill}</td><td>{skill.score}</td><td>{skill.answers}</td></tr>)}</tbody></table>
          <Link to="/coach">Open progress and study plan</Link>
        </>}
      </section>

      <section className="card dash-activity" aria-labelledby="activity-heading">
        <h2 id="activity-heading">Practice in the last 8 weeks</h2>
        {weeklyTotal === 0 ? <p className="muted empty-note">No sessions in the last 8 weeks. A short 5-minute round counts.</p> : <>
          <p className="chart-summary">{weeklyTotal} {weeklyTotal === 1 ? 'session' : 'sessions'} started; {activity[activity.length - 1].sessions} this week.</p>
          <Suspense fallback={<ChartFallback />}><DashboardCharts kind="activity" data={activity} /></Suspense>
          <table className="sr-only"><caption>Sessions per week</caption><thead><tr><th>Week starting</th><th>Sessions</th></tr></thead>
            <tbody>{activity.map(week => <tr key={week.week}><td>{week.week}</td><td>{week.sessions}</td></tr>)}</tbody></table>
        </>}
      </section>

      <section className="card dash-recent" aria-labelledby="recent-heading">
        <div className="card-head"><h2 id="recent-heading">Recent interviews</h2><Link to="/interviews/new">All sessions</Link></div>
        {data.interviews.length === 0 ? <p className="muted empty-note">No interviews yet. Your sessions will appear here.</p>
          : <ul className="session-list">{data.interviews.slice(0, 6).map(item => <li key={item.id}>
            <Link to={item.status === 'completed' ? `/reports/${item.id}` : `/interviews/${item.id}`}>{item.role}</Link>
            <span className="muted">{item.mode === 'hr' ? 'HR' : item.mode[0].toUpperCase() + item.mode.slice(1)} round, {new Date(item.created_at).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })}</span>
            <span className={`chip chip-${item.status}`}>{statusLabel[item.status] ?? item.status}</span>
          </li>)}</ul>}
      </section>
    </div>}
  </>
}
