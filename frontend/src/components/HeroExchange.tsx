import { useEffect, useState } from 'react'

const QUESTION = 'Your resume says you cut API latency by 40%. What did you measure, and how did you know the fix worked?'
const ANSWER = 'We tracked p95 per endpoint, found an N+1 query in the orders API, batched it, and compared a week of p95 before and after.'
const RUBRIC = [
  { name: 'Accuracy', score: 4 }, { name: 'Relevance', score: 5 },
  { name: 'Completeness', score: 3 }, { name: 'Clarity', score: 4 },
]
const BARS = [6, 14, 9, 18, 12, 22, 16, 10, 20, 13, 8, 17, 11, 19, 7, 15]

type Phase = 'asking' | 'listening' | 'scoring' | 'done'

function reducedMotion() {
  return typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

/** Illustrative example of one interview turn in DryRun's call layout. Not live data. */
export default function HeroExchange() {
  const [run, setRun] = useState(0)
  const [typed, setTyped] = useState(() => (reducedMotion() ? QUESTION.length : 0))
  const [phase, setPhase] = useState<Phase>(() => (reducedMotion() ? 'done' : 'asking'))

  useEffect(() => {
    if (reducedMotion()) { setTyped(QUESTION.length); setPhase('done'); return }
    setTyped(0); setPhase('asking')
    const timers: number[] = []
    for (let i = 1; i <= QUESTION.length; i += 1) timers.push(window.setTimeout(() => setTyped(i), 500 + i * 26))
    const typedAt = 500 + QUESTION.length * 26
    timers.push(window.setTimeout(() => setPhase('listening'), typedAt + 400))
    timers.push(window.setTimeout(() => setPhase('scoring'), typedAt + 3000))
    timers.push(window.setTimeout(() => setPhase('done'), typedAt + 4200))
    return () => timers.forEach(window.clearTimeout)
  }, [run])

  const answered = phase === 'scoring' || phase === 'done'
  const status = phase === 'asking' ? 'Asking' : phase === 'listening' ? 'Listening' : phase === 'scoring' ? 'Scoring' : 'Debrief ready'
  return <figure className="exchange" aria-label="Example of one interview turn">
    <div className="exchange-bar"><span className="live">Live</span><span>Technical round · Q3</span><span className="timer">12:47</span></div>
    <div className="exchange-body">
      <div className="exchange-stage">
        <span className={`orb${phase === 'asking' ? ' speaking' : ''}`} aria-hidden="true">DR</span>
        <div><div className="orb-name">DryRun interviewer</div><div className="orb-role">Backend · adaptive</div></div>
        <span className="stage-status">{status}</span>
        {phase === 'listening' && <div className="wave" aria-hidden="true">{BARS.map((h, i) => <i key={i} style={{ height: h * 1.3, animationDelay: `${i * 60}ms` }} />)}</div>}
      </div>
      <div className="exchange-chat">
        <div className="bubble ai"><span className="who">Interviewer</span>
          <span aria-hidden="true">{QUESTION.slice(0, typed)}<span className={typed < QUESTION.length ? 'caret' : 'caret done'} /></span>
          <span className="sr-only">{QUESTION}</span></div>
        {answered && <div className="bubble you"><span className="who">You</span>{ANSWER}</div>}
        <div className={`exchange-rubric${answered ? ' shown' : ''}`} aria-hidden={!answered}>
          {RUBRIC.map(item => <div className="rubric-row" key={item.name}><span>{item.name}</span>
            <span className="rubric-track"><span className="rubric-fill" style={{ width: answered ? `${item.score * 20}%` : 0 }} /></span><b>{item.score}/5</b></div>)}
          <p className="exchange-gap">Missing: the baseline you compared against.</p>
        </div>
      </div>
    </div>
    <figcaption className="exchange-foot"><span>Example turn, not live data</span><button type="button" className="link-button" onClick={() => setRun(value => value + 1)}>Replay</button></figcaption>
  </figure>
}
