import { useEffect, useMemo, useRef, useState } from 'react'
import { CheckCircle2, CircleAlert, Lightbulb, Loader2, PhoneOff, Play, RotateCcw, Send, XCircle } from 'lucide-react'
import CodeEditor from './CodeEditor'
import { describeArgs, describeValue, starterCode } from './harness'
import { CodeRunner } from './runner'
import type { Language, Problem, RunOutcome } from './types'

export type CodingPayload = {
  language: Language
  code: string
  approach: string
  complexity_answer: string
  hints_used: number
  results: { passed: number; total: number; cases: { index: number; passed: boolean; error: string | null }[] }
}

type Props = {
  turnId: string
  sequence: number
  budget: number
  problem: Problem
  busy: boolean
  online: boolean
  timeLabel: string | null
  timeUp: boolean
  onSubmit: (payload: CodingPayload) => Promise<void>
  onFinish: () => void
}

const HINT_COST = 4
let sharedRunner: CodeRunner | null = null
const runner = () => (sharedRunner ??= new CodeRunner())

function readStore(key: string): string | null {
  try { return localStorage.getItem(key) } catch { return null }
}
function writeStore(key: string, value: string) {
  try { localStorage.setItem(key, value) } catch { /* Storage can be unavailable; the editor still works. */ }
}

const visibleIndices = (problem: Problem) => problem.tests.flatMap((test, index) => test.hidden ? [] : [index])
const allIndices = (problem: Problem) => problem.tests.map((_test, index) => index)
const difficultyLabel = (value: string) => value[0].toUpperCase() + value.slice(1)

export default function CodingRoom({ turnId, sequence, budget, problem, busy, online, timeLabel, timeUp, onSubmit, onFinish }: Props) {
  const [language, setLanguage] = useState<Language>(() => readStore('dryrun:coding-language') === 'javascript' ? 'javascript' : 'python')
  const codeKey = (lang: Language) => `dryrun:code:${turnId}:${lang}`
  const [code, setCode] = useState(() => readStore(codeKey(language)) ?? starterCode(problem, language))
  const [approach, setApproach] = useState('')
  const [complexity, setComplexity] = useState('')
  const [hints, setHints] = useState(0)
  const [running, setRunning] = useState<'run' | 'submit' | null>(null)
  const [pythonState, setPythonState] = useState<'idle' | 'loading' | 'ready' | 'failed'>(() => runner().isPythonReady ? 'ready' : 'idle')
  const [outcome, setOutcome] = useState<(RunOutcome & { scope: 'run' | 'submit'; code: string }) | null>(null)
  const [tab, setTab] = useState<'results' | 'console'>('results')
  const [stage, setStage] = useState<'coding' | 'follow-up'>('coding')
  const followUpRef = useRef<HTMLTextAreaElement | null>(null)

  useEffect(() => { writeStore(codeKey(language), code) }, [code, language]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (language !== 'python' || runner().isPythonReady) return
    let active = true
    setPythonState('loading')
    void runner().loadPython().then(error => { if (active) setPythonState(error ? 'failed' : 'ready') })
    return () => { active = false }
  }, [language])

  useEffect(() => { if (stage === 'follow-up') followUpRef.current?.focus() }, [stage])

  function switchLanguage(next: Language) {
    writeStore(codeKey(language), code)
    writeStore('dryrun:coding-language', next)
    setLanguage(next)
    setCode(readStore(codeKey(next)) ?? starterCode(problem, next))
    setOutcome(null)
    setStage('coding')
  }

  async function execute(scope: 'run' | 'submit') {
    if (running) return
    setRunning(scope); setTab('results')
    const result = await runner().run(language, code, problem, scope === 'run' ? visibleIndices(problem) : allIndices(problem))
    setOutcome({ ...result, scope, code })
    setRunning(null)
    if (language === 'python') setPythonState(runner().isPythonReady ? 'ready' : 'idle')
    if (result.stdout) setTab(result.cases.every(item => item.passed) ? 'console' : 'results')
    if (scope === 'submit') setStage('follow-up')
  }

  async function send() {
    if (!outcome || outcome.scope !== 'submit') return
    await onSubmit({
      language, code: outcome.code, approach: approach.trim(), complexity_answer: complexity.trim(), hints_used: hints,
      results: { passed: outcome.passed, total: outcome.total, cases: outcome.cases.map(item => ({ index: item.index, passed: item.passed, error: item.error ? item.error.slice(0, 500) : null })) },
    })
  }

  const examples = useMemo(() => visibleIndices(problem).map(index => problem.tests[index]), [problem])
  const stale = outcome !== null && outcome.code !== code
  const submitted = outcome?.scope === 'submit' && !stale
  const runLabel = running === 'run' ? 'Running…' : 'Run examples'
  const pythonNote = language === 'python' && pythonState === 'loading' ? 'Loading Python in your browser (first time only, about 10 MB)…'
    : language === 'python' && pythonState === 'failed' ? 'Python could not load. Check your connection, or switch to JavaScript.' : ''

  return <div className="coding-room">
    <div className="coding-top">
      <span className="live">Live</span>
      <span>Problem {sequence} of {budget}</span>
      <span className={`chip chip-${problem.difficulty}`}>{difficultyLabel(problem.difficulty)}</span>
      <span className="chip">{problem.topic}</span>
      <span className="coding-top-spacer" />
      {timeLabel && <span className="timer"><span className="sr-only">Time remaining: </span>{timeLabel}{timeUp && ' · time is up'}</span>}
      <button type="button" onClick={onFinish} disabled={busy || !online}><PhoneOff aria-hidden="true" />End round</button>
    </div>

    <div className="coding-grid">
      <section className="coding-problem card" aria-labelledby="problem-title">
        <h2 id="problem-title">{problem.title}</h2>
        <p className="problem-statement">{problem.statement}</p>
        <h3>Examples</h3>
        {examples.map((test, index) => <div className="example" key={index}>
          <div><span className="muted">Input</span><code>{describeArgs(problem, test.args, language)}</code></div>
          <div><span className="muted">Output</span><code>{describeValue(test.expected)}</code></div>
        </div>)}
        <h3>Constraints</h3>
        <ul className="constraints">{problem.constraints.map(item => <li key={item}>{item}</li>)}</ul>

        <div className="interviewer-note">
          <span className="who">Interviewer</span>
          <p>Before you code, talk me through your approach. What would you try first, and what is its cost?</p>
          <label className="sr-only" htmlFor="approach">Your approach</label>
          <textarea id="approach" value={approach} onChange={event => setApproach(event.target.value)} rows={3} maxLength={2000}
            placeholder="e.g. One pass with a hash map from value to index, so O(n) time." />
        </div>

        <div className="hints">
          {problem.hints.slice(0, hints).map((hint, index) => <p key={index} className="hint"><Lightbulb aria-hidden="true" /><span><strong>Hint {index + 1}.</strong> {hint}</span></p>)}
          {hints < problem.hints.length && <button type="button" className="ghost" onClick={() => setHints(value => value + 1)}>
            <Lightbulb aria-hidden="true" />Show hint {hints + 1} of {problem.hints.length}<span className="muted"> (−{HINT_COST} points)</span>
          </button>}
        </div>
      </section>

      <section className="coding-workspace" aria-label="Code editor and results">
        <div className="editor-card card">
          <div className="editor-bar">
            <label className="sr-only" htmlFor="language">Language</label>
            <select id="language" value={language} onChange={event => switchLanguage(event.target.value as Language)} disabled={!!running}>
              <option value="python">Python 3</option>
              <option value="javascript">JavaScript</option>
            </select>
            <button type="button" className="ghost" onClick={() => { setCode(starterCode(problem, language)); setOutcome(null); setStage('coding') }} disabled={!!running}>
              <RotateCcw aria-hidden="true" />Reset
            </button>
            <span className="editor-bar-spacer" />
            <button type="button" onClick={() => void execute('run')} disabled={!!running || pythonState === 'loading'}>
              {running === 'run' ? <Loader2 className="spin" aria-hidden="true" /> : <Play aria-hidden="true" />}{runLabel}
            </button>
            <button type="button" className="primary" onClick={() => void execute('submit')} disabled={!!running || pythonState === 'loading'}>
              {running === 'submit' ? <Loader2 className="spin" aria-hidden="true" /> : <Send aria-hidden="true" />}{running === 'submit' ? 'Testing…' : 'Submit'}
            </button>
          </div>
          <CodeEditor value={code} language={language} onChange={setCode} onRun={() => void execute('run')} label={`${language === 'python' ? 'Python' : 'JavaScript'} solution`} describedBy="editor-help" />
          <p className="editor-note" id="editor-help" aria-live="polite">{pythonNote || 'Ctrl/⌘ + Enter runs the examples. Press Esc, then Tab, to leave the editor.'}</p>
        </div>

        <div className="results-card card">
          <div className="results-tabs">
            <div role="tablist" aria-label="Output" className="results-tablist">
              <button type="button" role="tab" id="tab-results" aria-controls="panel-results" aria-selected={tab === 'results'} onClick={() => setTab('results')}>Test results</button>
              <button type="button" role="tab" id="tab-console" aria-controls="panel-console" aria-selected={tab === 'console'} onClick={() => setTab('console')}>Console</button>
            </div>
            {outcome && <span className={`results-summary ${outcome.passed === outcome.total ? 'good' : 'bad'}`} role="status">
              {outcome.passed}/{outcome.total} {outcome.scope === 'run' ? 'examples' : 'tests'} passed{stale ? ' · code changed since' : ''}
            </span>}
          </div>
          {tab === 'results' && <div role="tabpanel" id="panel-results" aria-labelledby="tab-results" tabIndex={0} className="results-body">
            {!outcome && <p className="muted">Run the examples to check your code, then Submit to run every test, including hidden ones.</p>}
            {outcome?.fatal && <p className="result-fatal"><CircleAlert aria-hidden="true" />{outcome.fatal}</p>}
            {outcome && !outcome.fatal && <ul className="case-list">{outcome.cases.map(item => {
              const test = problem.tests[item.index]
              return <li key={item.index} className={item.passed ? 'pass' : 'fail'}>
                <span className="case-head">{item.passed ? <CheckCircle2 aria-hidden="true" /> : <XCircle aria-hidden="true" />}
                  {item.hidden ? `Hidden test ${item.index + 1}` : `Test ${item.index + 1}`}: {item.passed ? 'passed' : 'failed'}</span>
                {!item.hidden && !item.passed && <dl className="case-detail">
                  <dt>Input</dt><dd><code>{describeArgs(problem, test.args, language)}</code></dd>
                  <dt>Expected</dt><dd><code>{describeValue(test.expected)}</code></dd>
                  {item.error ? <><dt>Error</dt><dd><pre>{item.error}</pre></dd></> : <><dt>Your output</dt><dd><code>{describeValue(item.actual)}</code></dd></>}
                </dl>}
                {item.hidden && !item.passed && item.error && <pre className="case-error">{item.error}</pre>}
              </li>
            })}</ul>}
          </div>}
          {tab === 'console' && <div role="tabpanel" id="panel-console" aria-labelledby="tab-console" tabIndex={0} className="results-body"><pre className="console">{outcome?.stdout || 'Nothing printed yet. Output from print() or console.log() appears here.'}</pre></div>}
        </div>

        {stage === 'follow-up' && submitted && <div className="follow-up card" aria-labelledby="follow-up-heading">
          <span className="who" id="follow-up-heading">Interviewer</span>
          <p>{outcome.passed === outcome.total ? 'All tests pass. ' : `${outcome.passed} of ${outcome.total} tests pass. `}
            What are the time and space complexity of your solution, and why? Is there anything you would improve with more time?</p>
          <label className="sr-only" htmlFor="complexity">Your answer about complexity</label>
          <textarea id="complexity" ref={followUpRef} value={complexity} onChange={event => setComplexity(event.target.value)} rows={3} maxLength={1000}
            placeholder="e.g. O(n) time because each element is visited once; O(n) space for the map." />
          <div className="follow-up-actions">
            <button type="button" className="ghost" onClick={() => setStage('coding')} disabled={busy}>Keep coding</button>
            <button type="button" className="primary" onClick={() => void send()} disabled={busy || !online}>
              <Send aria-hidden="true" />{sequence < budget && !timeUp ? 'Submit and go to next problem' : 'Submit and finish'}
            </button>
          </div>
        </div>}
      </section>
    </div>
  </div>
}
