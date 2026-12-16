import { useCallback, useEffect, useState } from 'react'
import { apiFetch, apiRequest } from '../services/api'

type Source = { id: string; title: string; url: string }
type QuestionReport = {
  turn_id: string; sequence: number; question: string; topic: string; score: number | null
  scores: Record<string, number | null>; evidence_quotes: string[]; strengths: string[]
  missing_concepts: string[]; feedback: string; suggested_answer: string
  sources: Source[]; uncertainty: string | null
  coding?: CodingSummary | null
}
type CodingSummary = {
  problem_title: string; language: string; code: string; passed: number; total: number
  hints_used: number; optimal_time: string | null; optimal_space: string | null
}
const SCORE_LABELS: Record<string, string> = { code_quality: 'code quality', star: 'STAR structure' }
const scoreLabel = (name: string) => SCORE_LABELS[name] ?? name
const PENDING_CHECK_MS = 2_000
const MAX_PENDING_CHECKS = 90

type Report = { session_id: string; status: 'pending' | 'ready' | 'failed'; overall_score: number | null; sample_count: number; summary: string; questions: QuestionReport[] }

export default function ReportPanel({ sessionId, token }: { sessionId: string; token: string }) {
  const [report, setReport] = useState<Report | null>(null)
  const [busy, setBusy] = useState(true)
  const [message, setMessage] = useState('')

  const publish = useCallback((value: Report) => {
    setReport(value)
    if (value.status === 'ready') window.dispatchEvent(new Event('roundzero:progress-changed'))
  }, [])

  useEffect(() => {
    let active = true
    void apiRequest<Report>(`/interviews/${sessionId}/report`, token)
      .then(value => { if (active) publish(value) })
      .catch(error => { if (active) setMessage(error instanceof Error ? error.message : 'Report could not load') })
      .finally(() => { if (active) setBusy(false) })
    return () => { active = false }
  }, [sessionId, token, publish])

  // A report may be generating in another request (a second tab, a reload, or React's dev
  // double effect). Re-check quietly while it is pending instead of leaving the user waiting.
  const [checks, setChecks] = useState(0)
  useEffect(() => {
    if (report?.status !== 'pending' || checks >= MAX_PENDING_CHECKS) return
    const timer = window.setTimeout(() => {
      apiRequest<Report>(`/interviews/${sessionId}/report`, token)
        .then(publish)
        .catch(() => { /* Keep the manual Check report button as the fallback. */ })
        .finally(() => setChecks(value => value + 1))
    }, PENDING_CHECK_MS)
    return () => window.clearTimeout(timer)
  }, [report?.status, checks, sessionId, token, publish])

  async function retry() {
    setBusy(true); setMessage('')
    try { publish(await apiRequest<Report>(`/interviews/${sessionId}/report/retry`, token, { method: 'POST' })) }
    catch (error) { setMessage(error instanceof Error ? error.message : 'Report retry failed') }
    finally { setBusy(false) }
  }

  async function refresh() {
    setBusy(true); setMessage('')
    try { publish(await apiRequest<Report>(`/interviews/${sessionId}/report`, token)) }
    catch (error) { setMessage(error instanceof Error ? error.message : 'Report could not load') }
    finally { setBusy(false) }
  }

  async function downloadPdf() {
    setBusy(true); setMessage('')
    try {
      const response = await apiFetch(`/interviews/${sessionId}/report.pdf`, token)
      if (!response.ok) throw new Error(`PDF download failed (${response.status})`)
      const url = URL.createObjectURL(await response.blob())
      const link = document.createElement('a')
      link.href = url; link.download = 'dryrun-report.pdf'; link.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 60_000)
    } catch (error) { setMessage(error instanceof Error ? error.message : 'PDF download failed') }
    finally { setBusy(false) }
  }

  return <section className="report-panel" aria-labelledby="report-heading">
    <h2 id="report-heading">Coaching report</h2>
    {busy && <p role="status">Preparing report…</p>}
    {message && <p role="alert">{message}</p>}
    {report?.status === 'pending' && <><p role="status">Report is being prepared.</p><button type="button" onClick={() => void refresh()} disabled={busy}>Check report</button></>}
    {report?.status === 'failed' && <><p role="status">{report.summary || 'Report generation failed.'}</p><button type="button" onClick={() => void retry()} disabled={busy}>Retry report</button></>}
    {report?.status === 'ready' && <>
      <p className="report-score">{report.overall_score === null ? 'Insufficient evidence for an overall score' : `${report.overall_score.toFixed(1)} / 100`}</p>
      <p>{report.summary}</p>
      <small>Coaching estimates only. This is not a hiring decision.</small>
      <button type="button" onClick={() => void downloadPdf()} disabled={busy}>Download PDF</button>
      {report.questions.map(item => <article className="report-question" key={item.turn_id}>
        <h3>{item.coding ? `Problem ${item.sequence}: ${item.coding.problem_title}` : `Question ${item.sequence}: ${item.question}`}</h3>
        <p>{item.score === null ? 'Insufficient evidence' : `Score: ${item.score.toFixed(1)} / 100`}</p>
        <div className="rubric-grid">{Object.entries(item.scores).map(([name, score]) => <span key={name}>{scoreLabel(name)}: {score === null ? 'unassessed' : `${score}/5`}</span>)}</div>
        {item.coding && <div className="report-code">
          <p><strong>Tests:</strong> {item.coding.passed} of {item.coding.total} passed (run in your browser) · {item.coding.language === 'python' ? 'Python' : 'JavaScript'}
            {item.coding.hints_used > 0 && ` · ${item.coding.hints_used} hint${item.coding.hints_used > 1 ? 's' : ''} used`}
            {item.coding.optimal_time && ` · optimal: ${item.coding.optimal_time} time, ${item.coding.optimal_space} space`}</p>
          <details><summary>Your code</summary><pre><code>{item.coding.code}</code></pre></details>
        </div>}
        <p>{item.feedback}</p>
        {item.evidence_quotes.length > 0 && <p><strong>Evidence from your answer:</strong> {item.evidence_quotes.join('; ')}</p>}
        {item.strengths.length > 0 && <p><strong>Strengths:</strong> {item.strengths.join('; ')}</p>}
        {item.missing_concepts.length > 0 && <p><strong>Study next:</strong> {item.missing_concepts.join('; ')}</p>}
        <p><strong>{item.coding ? 'Optimal approach:' : 'Suggested answer:'}</strong> {item.suggested_answer}</p>
        {item.uncertainty && <p><strong>Evidence limit:</strong> {item.uncertainty}</p>}
        {item.sources.length > 0 && <div><strong>Sources:</strong> {item.sources.map(source => <a key={source.id} href={source.url} target="_blank" rel="noopener noreferrer">{source.title}</a>)}</div>}
      </article>)}
    </>}
  </section>
}
