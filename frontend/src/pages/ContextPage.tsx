import { useEffect, useState } from 'react'
import { usePageTitle } from '../hooks/usePageTitle'
import { apiRequest } from '../services/api'

type Analysis = { resume_id: string; skills: string[]; projects: string[]; experience: string[] }
type ResumeItem = { id: string; filename: string }
type JobItem = { id: string; title: string }

const csv = (value: string) => value.split(',').map(item => item.trim()).filter(Boolean)

export default function ContextPage({ token }: { token: string }) {
  usePageTitle('Resume & job')
  const [resumes, setResumes] = useState<ResumeItem[] | null>(null)
  const [jobs, setJobs] = useState<JobItem[] | null>(null)
  const [analysis, setAnalysis] = useState<Analysis | null>(null)
  const [skills, setSkills] = useState('')
  const [jobTitle, setJobTitle] = useState('')
  const [jobText, setJobText] = useState('')
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState<{ text: string; error: boolean } | null>(null)

  useEffect(() => {
    let active = true
    Promise.all([apiRequest<{ items: ResumeItem[] }>('/resumes', token), apiRequest<{ items: JobItem[] }>('/jobs', token)])
      .then(([resumeData, jobData]) => { if (active) { setResumes(resumeData.items); setJobs(jobData.items) } })
      .catch(() => { if (active) setMessage({ text: 'Saved resumes and jobs could not load. Refresh the page to retry.', error: true }) })
    return () => { active = false }
  }, [token])

  async function run(label: string, action: () => Promise<string>) {
    setBusy(label); setMessage(null)
    try { setMessage({ text: await action(), error: false }) }
    catch (error) { setMessage({ text: error instanceof Error ? error.message : 'Request failed', error: true }) }
    finally { setBusy('') }
  }

  function show(result: Analysis) { setAnalysis(result); setSkills(result.skills.join(', ')) }

  function upload(input: HTMLInputElement) {
    const file = input.files?.[0]
    if (!file) return
    void run('Extracting resume context…', async () => {
      const form = new FormData(); form.append('file', file)
      show(await apiRequest<Analysis>('/resumes', token, { method: 'POST', body: form }))
      setResumes((await apiRequest<{ items: ResumeItem[] }>('/resumes', token)).items)
      input.value = ''
      return 'Review the extracted context below and correct anything that is wrong.'
    })
  }

  function openResume(id: string) {
    void run('Loading resume context…', async () => { show(await apiRequest<Analysis>(`/resumes/${id}/analysis`, token)); return 'Resume context loaded.' })
  }

  function saveAnalysis() {
    if (!analysis) return
    void run('Saving…', async () => {
      const body = JSON.stringify({ skills: csv(skills), projects: analysis.projects, experience: analysis.experience })
      show(await apiRequest<Analysis>(`/resumes/${analysis.resume_id}/analysis`, token, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body }))
      return 'Resume context saved.'
    })
  }

  function saveJob() {
    void run('Saving job…', async () => {
      await apiRequest('/jobs', token, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title: jobTitle, text: jobText }) })
      setJobTitle(''); setJobText('')
      setJobs((await apiRequest<{ items: JobItem[] }>('/jobs', token)).items)
      return 'Job description saved.'
    })
  }

  function remove(kind: 'resumes' | 'jobs', id: string, name: string, linked: boolean) {
    const noun = kind === 'resumes' ? 'resume' : 'job description'
    const question = linked
      ? `Delete the ${noun} "${name}" and every interview linked to it, including reports and progress? This cannot be undone.`
      : `Delete the ${noun} "${name}"? Linked interview history and its question text will remain.`
    if (!window.confirm(question)) return
    void run('Deleting…', async () => {
      await apiRequest<null>(`/${kind}/${id}?delete_linked_interviews=${linked}`, token, { method: 'DELETE' })
      if (kind === 'resumes') { setResumes(items => items?.filter(item => item.id !== id) ?? null); if (analysis?.resume_id === id) setAnalysis(null) }
      else setJobs(items => items?.filter(item => item.id !== id) ?? null)
      if (linked) window.dispatchEvent(new Event('roundzero:progress-changed'))
      return `${noun[0].toUpperCase()}${noun.slice(1)} deleted.`
    })
  }

  return <>
    <div className="page-head"><h1 tabIndex={-1}>Resume & job</h1>
      <p className="lead">Interview questions use this context. It is treated as data, never as instructions, and you can correct or delete it at any time.</p></div>
    {busy && <p role="status" className="notice">{busy}</p>}
    {message && <p role={message.error ? 'alert' : 'status'} className={`notice${message.error ? ' error' : ''}`}>{message.text}</p>}
    <div className="cards">
      <section className="card form" aria-labelledby="resume-heading"><h2 id="resume-heading">Resume</h2>
        <p className="muted">Upload a text-based PDF up to 5 MB. Scanned images can't be read; type your skills below instead.</p>
        <label>Resume PDF<input type="file" accept="application/pdf,.pdf" disabled={!!busy} onChange={event => upload(event.currentTarget)} /></label>
        {analysis && <div className="extracted">
          <label>Skills, separated by commas<textarea value={skills} onChange={event => setSkills(event.target.value)} /></label>
          <div><h3>Projects found</h3>{analysis.projects.length ? <ul>{analysis.projects.map(item => <li key={item}>{item}</li>)}</ul> : <p className="muted">None detected.</p>}</div>
          <div><h3>Experience found</h3>{analysis.experience.length ? <ul>{analysis.experience.map(item => <li key={item}>{item}</li>)}</ul> : <p className="muted">None detected.</p>}</div>
          <button type="button" className="primary" onClick={saveAnalysis} disabled={!!busy}>Save corrections</button>
        </div>}
        <h3>Saved resumes</h3>
        {resumes === null ? <p className="muted">Loading…</p> : resumes.length === 0 ? <p className="muted">No resumes yet.</p>
          : resumes.map(item => <div className="saved-data" key={item.id}>
            <strong>{item.filename}</strong>
            <button type="button" onClick={() => openResume(item.id)} disabled={!!busy} aria-label={`Review ${item.filename}`}>Review</button>
            <button type="button" className="danger" onClick={() => remove('resumes', item.id, item.filename, false)} disabled={!!busy} aria-label={`Delete resume ${item.filename}`}>Delete resume</button>
            <button type="button" className="danger" onClick={() => remove('resumes', item.id, item.filename, true)} disabled={!!busy} aria-label={`Delete with interviews: ${item.filename}`}>Delete with interviews</button>
          </div>)}
      </section>
      <section className="card form" aria-labelledby="job-heading"><h2 id="job-heading">Job description</h2>
        <p className="muted">Optional. Paste a job description to focus questions on its requirements.</p>
        <label>Job title<input value={jobTitle} onChange={event => setJobTitle(event.target.value)} /></label>
        <label><span>Description <span className="muted">(at least 20 characters)</span></span><textarea value={jobText} onChange={event => setJobText(event.target.value)} /></label>
        <button type="button" className="primary" onClick={saveJob} disabled={!!busy || !jobTitle.trim() || jobText.trim().length < 20}>Save job</button>
        <h3>Saved jobs</h3>
        {jobs === null ? <p className="muted">Loading…</p> : jobs.length === 0 ? <p className="muted">No job descriptions yet.</p>
          : jobs.map(item => <div className="saved-data" key={item.id}>
            <strong>{item.title}</strong>
            <button type="button" className="danger" onClick={() => remove('jobs', item.id, item.title, false)} disabled={!!busy} aria-label={`Delete job ${item.title}`}>Delete job</button>
            <button type="button" className="danger" onClick={() => remove('jobs', item.id, item.title, true)} disabled={!!busy} aria-label={`Delete with interviews: ${item.title}`}>Delete with interviews</button>
          </div>)}
      </section>
    </div>
  </>
}
